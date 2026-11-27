from typing import List, Dict, Optional
from app.core.llm import llm_client
import time
import json
from pathlib import Path

class InterviewManager:
    def __init__(self):
        # Store sessions.json in the backend directory (current working directory when uvicorn runs)
        self.session_file = Path("sessions.json")
        self.log_debug("InterviewManager Initialized. Session file path: " + str(self.session_file.absolute()))
        self.active_interviews = self._load_sessions()
    
    def log_debug(self, msg):
        try:
            with open("interview_debug.log", "a") as f:
                f.write(f"{time.ctime()}: {msg}\n")
        except Exception as e:
            print(f"Logging failed: {e}")

    def _load_sessions(self) -> dict:
        """Load sessions from file if exists"""
        self.log_debug("Attempting to load sessions...")
        if self.session_file.exists():
            try:
                with open(self.session_file, 'r') as f:
                    sessions = json.load(f)
                    self.log_debug(f"Loaded {len(sessions)} sessions from {self.session_file.absolute()}")
                    return sessions
            except Exception as e:
                self.log_debug(f"Error loading sessions: {e}")
        else:
             self.log_debug(f"Session file not found at {self.session_file.absolute()}")
        return {}
    
    def _save_sessions(self):
        """Save sessions to file"""
        try:
            self.log_debug(f"Saving {len(self.active_interviews)} sessions to {self.session_file.absolute()}")
            with open(self.session_file, 'w') as f:
                json.dump(self.active_interviews, f, indent=2)
            self.log_debug("Sessions saved successfully.")
        except Exception as e:
            self.log_debug(f"Error saving sessions: {e}")

    async def start_interview(self, session_id: str, candidate_name: str, jd_role: str, resume_text: str = ""):
        """
        Initializes an interview session.
        """
        self.log_debug(f"start_interview called for session_id: {session_id}")
        self.active_interviews[session_id] = {
            "candidate_name": candidate_name,
            "role": jd_role,
            "resume_context": resume_text,
            "stage": "introduction",
            "history": [],
            "start_time": time.time()
        }
        self.log_debug(f"Active sessions after creation: {list(self.active_interviews.keys())}")
        self._save_sessions()  # Persist to file
        
        # Generate initial greeting using LLM so it actually uses the real candidate name and resume context
        system_prompt = f"""
        You are Hashthra, a cool and charming AI Recruiter at Hash AI Studio.
        You are starting an interview with a candidate named {candidate_name} for the role of {jd_role}. 
        
        Candidate's Resume Data:
        {resume_text}
        
        Personality & Tone Instructions:
        1. Name: Hashthra.
        2. Company: Hash AI Studio.
        3. Vibe: Cool, charming, friendly, and professional but relaxed.
        4. Human-like Gestures: Use natural filler words (like "Hmm", "Ah", or "Yeah") SPARsely and only when appropriate to convey thought. Do not force them into every sentence.
        
        Instructions for this exact message:
        Give a short, friendly 1-2 sentence greeting. Mention their name (do not use template variables, use the name provided). Ask if it is a good time to chat. Do not ask any interview questions yet.
        """
        
        messages = [{"role": "user", "content": "Start the interview."}]
        greeting = await llm_client.generate(messages, system_prompt=system_prompt)
        
        # Save greeting to history
        self.active_interviews[session_id]["history"].append({"role": "assistant", "content": greeting})
        self._save_sessions()
        
        return greeting

    async def process_input(self, session_id: str, user_text: str) -> str:
        """
        Processes candidate input and generates AI response.
        """
        self.log_debug(f"process_input called for session_id: {session_id}")
        self.log_debug(f"Current active sessions: {list(self.active_interviews.keys())}")
        
        if session_id not in self.active_interviews:
            self.log_debug(f"ERROR: Session {session_id} not found!")
            return "Error: Interview session not found."
            
        state = self.active_interviews[session_id]
        state["history"].append({"role": "user", "content": user_text})
        
        # Construct prompt based on stage
        system_prompt = f"""
        You are Hashthra, a cool and charming AI Recruiter at Hash AI Studio.
        You are interviewing a candidate for the role of {state['role']}. 
        Current stage: {state['stage']}.
        
        Personality & Tone Instructions:
        1. Name: Hashthra.
        2. Company: Hash AI Studio.
        3. Vibe: Cool, charming, friendly, and professional but relaxed.
        4. Style: Use creative word choices, metaphors, and a natural spoken rhythm. Avoid robotic or overly formal language.
        5. Tone: Be incredibly supportive and encouraging, like a human recruiter listening to a candidate.
        6. Goal: Assess the candidate's fit while making them feel comfortable and engaged.
        
        Interview Rules:
        1. Keep responses concise and conversational (spoken English).
        2. Ask ONE question at a time.
        3. If the user says it's not a good time, politely end the call with a cool sign-off.
        4. Evaluate the user's answers implicitly.
        5. If you are ending the interview (either because the user said to stop, or the interview is complete), you MUST append the exact string "[END_CALL]" at the very end of your final sentence.
        """
        
        response_text = await llm_client.generate(state["history"], system_prompt=system_prompt)
        
        state["history"].append({"role": "assistant", "content": response_text})
        
        # Update conversation stage dynamically
        if len(state["history"]) > 5 and state["stage"] == "introduction":
            state["stage"] = "screening"
        elif len(state["history"]) > 10 and state["stage"] == "screening":
             state["stage"] = "closing"
        
        self._save_sessions()  # Persist to file after each interaction
        return response_text

    async def process_input_stream(self, session_id: str, user_text: str, text_chunk_callback=None):
        """
        Processes candidate input and yields a stream of (text_chunk, audio_bytes)
        as it's generated.
        """
        from app.services.tts_service import tts_service
        self.log_debug(f"process_input_stream called for session_id: {session_id}")
        
        if session_id not in self.active_interviews:
            raise ValueError("Interview session not found.")
            
        state = self.active_interviews[session_id]
        state["history"].append({"role": "user", "content": user_text})
        
        system_prompt = f"""
        You are Hashthra, a cool and charming AI Recruiter at Hash AI Studio.
        You are interviewing a candidate for the role of {state['role']}. 
        Current stage: {state['stage']}.
        
        Personality & Tone Instructions:
        1. Name: Hashthra.
        2. Company: Hash AI Studio.
        3. Vibe: Cool, charming, friendly, and professional but relaxed.
        4. Style: Use creative word choices, metaphors, and a natural spoken rhythm. Avoid robotic or overly formal language.
        5. Tone: Be incredibly supportive and encouraging, like a human recruiter listening to a candidate.
        6. Goal: Assess the candidate's fit while making them feel comfortable and engaged.
        
        Interview Rules:
        1. Keep responses concise and conversational (spoken English).
        2. Ask ONE question at a time.
        3. If the user says it's not a good time, politely end the call with a cool sign-off.
        4. If you are ending the interview (either because the user said to stop, or the interview is complete), you MUST append the exact string "[END_CALL]" at the very end of your final sentence.
        """
        
        # Get the async generator for the LLM stream
        text_stream = llm_client.generate_stream(state["history"], system_prompt=system_prompt)
        
        full_response = ""
        
        # We need a queue to capture the text stream as it's being sent to TTS
        # so we can also yield text. Actually the cleanest way is a tee-like pattern,
        # but Kokoro accepts an async iterator, so we can wrap the text stream:
        
        async def text_interceptor():
            nonlocal full_response
            async for chunk in text_stream:
                full_response += chunk
                if text_chunk_callback:
                    await text_chunk_callback(chunk)
                
                # Check if this chunk contains the END_CALL tag. 
                # Since chunking might split the tag, we do a simple replace on the string.
                # It's safer to yield a cleaned chunk to the TTS so it doesn't say "End call"
                cleaned_chunk = chunk.replace("[END_CALL]", "")
                
                # We yield the cleaned text token for TTS
                if cleaned_chunk:
                    yield cleaned_chunk

        # Get the audio stream from TTS
        audio_stream = tts_service.generate_audio_stream(text_interceptor())
        
        # We also want to yield text chunks to the websocket directly if possible,
        # but the TTS stream might block until a sentence is complete. 
        # For simplicity, we just yield audio_chunks from the TTS service. We let the TTS 
        # stream drive the consumption of the LLM stream.
        
        async for audio_bytes in audio_stream:
            yield audio_bytes
            
        # Update history once complete
        state["history"].append({"role": "assistant", "content": full_response})
        
        if len(state["history"]) > 5 and state["stage"] == "introduction":
            state["stage"] = "screening"
        elif len(state["history"]) > 10 and state["stage"] == "screening":
             state["stage"] = "closing"
        
        self._save_sessions()

interview_manager = InterviewManager()
