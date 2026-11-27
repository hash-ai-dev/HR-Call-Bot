from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import asyncio
import json
import base64
import re
from app.services.interview_service import interview_manager
from app.services.groq_service import groq_service

router = APIRouter()

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket
        print(f"[WS] Client connected for session {session_id}")

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]
            print(f"[WS] Client disconnected for session {session_id}")

def is_hallucination(text: str) -> bool:
    """Filters out common Whisper hallucinations on background noise/silence."""
    if not text.strip():
        return True
    
    cleaned = re.sub(r'[^a-zA-Z0-9]', '', text.lower())
    hallucinations = {
        "thankyou", "thanks", "thanksforwatching", "you", 
        "bye", "subscribe", "pleasesubscribe", "amaraorg", "bbc"
    }
    return cleaned in hallucinations

manager = ConnectionManager()

@router.websocket("/interview/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await manager.connect(websocket, session_id)
    
    # Track the active generation task so we can cancel it on barge-in
    active_generation_task = None
    
    try:
        while True:
            # We expect JSON payloads containing base64 audio and metadata
            data = await websocket.receive_text()
            payload = json.loads(data)
            
            if payload.get("type") == "interrupt":
                print(f"[WS] Interrupt signal received for session {session_id}!")
                if active_generation_task and not active_generation_task.done():
                    active_generation_task.cancel()
                    print(f"[WS] Active generation task canceled.")
                continue
            
            if payload.get("type") == "audio_input":
                # Cancel any existing task just in case
                if active_generation_task and not active_generation_task.done():
                    active_generation_task.cancel()
                    
                # Audio received from client
                audio_base64 = payload.get("audio")
                audio_bytes = base64.b64decode(audio_base64)
                
                # Setup transcribing fallback
                if groq_service.client:
                    print("[WS] Transcribing with Groq Whisper...")
                    user_text = await groq_service.transcribe_audio(audio_bytes, filename="ws_audio.webm")
                else:
                    print("[WS] Transcribing with Local Whisper...")
                    from app.services.local_whisper_service import local_whisper_service
                    user_text = local_whisper_service.transcribe(audio_bytes, filename="ws_audio.webm")
                
                print(f"[WS] Transcribed text: '{user_text}'")
                
                # Filter out Whisper AI hallucinations before sending to LLM
                if is_hallucination(user_text):
                    print(f"[WS] Dropping recognized hallucination/silence: '{user_text}'")
                    continue
                
                # Send transcribed text back to client immediately
                await websocket.send_text(json.dumps({
                    "type": "transcript",
                    "role": "user",
                    "text": user_text
                }))
                
                async def on_ai_text_chunk(chunk):
                    try:
                        await websocket.send_text(json.dumps({
                            "type": "ai_transcript_chunk",
                            "text": chunk
                        }))
                    except Exception as e:
                        pass # Ignore write errors if websocket closed during cancel
                    
                async def run_generation_pipeline():
                    try:
                        # Start LLM/TTS Pipeline
                        print(f"[WS] Starting LLM -> TTS stream for user_text...")
                        audio_stream = interview_manager.process_input_stream(session_id, user_text, text_chunk_callback=on_ai_text_chunk)
                        
                        # Get audio chunks
                        async for audio_bytes in audio_stream:
                            # Send audio bytes (Float32 PCM at 24000Hz) to client as base64
                            await websocket.send_text(json.dumps({
                                "type": "audio_chunk",
                                "audio": base64.b64encode(audio_bytes).decode('utf-8')
                            }))
                        
                        # Send finished signal
                        await websocket.send_text(json.dumps({
                            "type": "message_complete"
                        }))
                    except asyncio.CancelledError:
                        print(f"[WS] Pipeline execution cancelled gracefully.")
                        raise
                        
                # Wrap the generation in a Task so we can cancel it independently of the websocket read loop
                active_generation_task = asyncio.create_task(run_generation_pipeline())
                
    except WebSocketDisconnect:
        manager.disconnect(session_id)
        print(f"[WS] Websocket disconnected normally.")
    except Exception as e:
        manager.disconnect(session_id)
        print(f"[WS] Websocket error: {e}")
