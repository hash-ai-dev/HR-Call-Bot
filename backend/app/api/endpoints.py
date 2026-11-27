from fastapi import APIRouter, UploadFile, File, HTTPException
from app.services.jd_service import jd_service, JobDescription
from app.services.resume_service import resume_service, Resume
from app.services.matching_service import matching_service
from app.services.interview_service import interview_manager
from app.services.twilio_service import twilio_service
from app.services.tts_service import tts_service
from app.services.groq_service import groq_service
from app.services.settings_service import settings_service
from app.utils.file_parser import extract_text_from_file
from fastapi import Request, Response, APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import os
from typing import Dict, Any

router = APIRouter()

class MatchRequest(BaseModel):
    jd: Dict[str, Any]  # Pre-parsed JD object
    resume: Dict[str, Any]  # Pre-parsed Resume object

@router.post("/extract-jd", response_model=JobDescription)
async def extract_jd(file: UploadFile = File(...)):
    text = await extract_text_from_file(file)
    return await jd_service.extract_requirements(text)

@router.post("/extract-resume", response_model=Resume)
async def extract_resume(
    file: UploadFile = File(...),
    use_ai: str = Form("false")
):
    text = await extract_text_from_file(file)
    if use_ai.lower() == "true":
        return await resume_service.parse_resume(text)
    else:
        import re
        # Simple heuristic to extract a basic name from filename
        filename_name = file.filename.split('.')[0] if file.filename else "Unknown Candidate"
        # Clean up common resume words from filename
        filename_name = re.sub(r'(?i)(resume|cv|profile|-|_)', ' ', filename_name).strip().title()
        
        return Resume(
            candidate_name=filename_name or "Unknown Candidate",
            phone_number="N/A",
            email="N/A",
            skills=[],
            experience_years=0,
            company_history=[],
            projects=[],
            education=[],
            certifications=[]
        )

@router.options("/match")
async def match_options():
    return {"message": "OK"}

@router.post("/match", response_model=Dict[str, Any])
async def match_candidates(request: MatchRequest):
    # Use pre-parsed objects to ensure consistency
    jd = JobDescription(**request.jd)
    resume = Resume(**request.resume)
    return await matching_service.calculate_score(jd, resume)

@router.post("/interview/start")
async def start_interview(session_id: str, candidate_name: str, role: str, resume_text: str = ""):
    print(f"[DEBUG] Starting interview - session_id: {session_id}, candidate: {candidate_name}, role: {role}")
    greeting = await interview_manager.start_interview(session_id, candidate_name, role, resume_text)
    
    # Generate Audio for greeting to ensure consistent voice
    filename = await tts_service.generate_audio(greeting)
    audio_url = f"/api/v1/audio/{filename}"
    
    return {"text": greeting, "audio_url": audio_url}

@router.post("/interview/chat")
async def chat_interview(session_id: str, user_text: str):
    response = await interview_manager.process_input(session_id, user_text)
    
    # Generate Audio
    filename = await tts_service.generate_audio(response)
    audio_url = f"/api/v1/audio/{filename}"
    
    return {"text": response, "audio_url": audio_url}

@router.post("/interview/audio-chat")
async def audio_chat_interview(session_id: str = Form(...), file: UploadFile = File(...)):
    print(f"[DEBUG] Received audio-chat request for session_id: {session_id}")
    print(f"[DEBUG] Active sessions: {list(interview_manager.active_interviews.keys())}")
    
    # 1. Transcribe Audio (Groq Whisper Priority)
    file_bytes = await file.read()
    
    if groq_service.client:
        print("[BACKEND] Using Groq Whisper for transcription...")
        user_text = await groq_service.transcribe_audio(file_bytes, filename=file.filename)
    else:
        print("[BACKEND] Groq client not available. Fallback to Local Whisper...")
        from app.services.local_whisper_service import local_whisper_service
        user_text = local_whisper_service.transcribe(file_bytes, filename=file.filename)
    
    print(f"[DEBUG] Transcribed text: {user_text}")
    
    # 2. Process with LLM
    response = await interview_manager.process_input(session_id, user_text)
    
    # 3. Generate Audio Response (Edge TTS)
    filename = await tts_service.generate_audio(response)
    audio_url = f"/api/v1/audio/{filename}"
    
    return {"user_text": user_text, "ai_text": response, "audio_url": audio_url}

@router.get("/audio/{filename}")
async def get_audio(filename: str):
    file_path = f"backend/static/audio/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return {"error": "File not found"}

class SettingsUpdate(BaseModel):
    groq_api_key: str
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    ngrok_url: str = ""

@router.get("/settings")
def get_settings():
    return settings_service.settings

@router.post("/settings")
def update_settings(update: SettingsUpdate):
    settings_service.set_setting("GROQ_API_KEY", update.groq_api_key)
    settings_service.set_setting("TWILIO_ACCOUNT_SID", update.twilio_account_sid)
    settings_service.set_setting("TWILIO_AUTH_TOKEN", update.twilio_auth_token)
    settings_service.set_setting("TWILIO_PHONE_NUMBER", update.twilio_phone_number)
    settings_service.set_setting("BASE_URL", update.ngrok_url.rstrip("/"))
    
    # Re-initialize services to use new keys
    groq_service.reinit()
    twilio_service.reinit()
    return {"status": "updated"}

@router.post("/twilio/call")
async def start_twilio_call(to_number: str, session_id: str, candidate_name: str, role: str):
    return await twilio_service.make_call(to_number, session_id, candidate_name, role)

@router.post("/twilio/connect")
async def twilio_connect(request: Request, session_id: str, greeting: str):
    """
    Webhook called by Twilio when call connects.
    """
    # Generate TwiML to say greeting and wait for input
    xml_response = twilio_service.generate_twiml_response(greeting, session_id)
    return Response(content=xml_response, media_type="application/xml")

@router.post("/twilio/gather")
async def twilio_gather(request: Request, session_id: str):
    """
    Webhook called by Twilio when user speaks.
    """
    form_data = await request.form()
    user_speech = form_data.get("SpeechResult")
    
    if not user_speech:
         # Loop if no speech
         xml_response = twilio_service.generate_twiml_response("I didn't catch that. Could you say it again?", session_id)
         return Response(content=xml_response, media_type="application/xml")
         
    # Process with LLM
    ai_response = await interview_manager.process_input(session_id, user_speech)
    
    # Generate TwiML with AI response
    xml_response = twilio_service.generate_twiml_response(ai_response, session_id)
    return Response(content=xml_response, media_type="application/xml")
