from groq import Groq
from app.core.config import settings
from app.services.settings_service import settings_service
import io
import time

class GroqService:
    def __init__(self):
        self.client = None
        self.reinit()

    def reinit(self):
        api_key = settings_service.get_setting("GROQ_API_KEY") or settings.GROQ_API_KEY
        if api_key:
            try:
                self.client = Groq(api_key=api_key)
            except Exception as e:
                print(f"Groq Client Init Error: {e}")
        else:
            self.client = None

    async def transcribe_audio(self, audio_file: bytes, filename: str = "audio.wav") -> str:
        """
        Transcribes audio using Groq Whisper model.
        """
        if not self.client:
            return "Error: Groq API Key not configured."

        try:
            # Groq needs a file-like object with a name
            print(f"[GROQ] Sending audio to Whisper (Model: whisper-large-v3)...")
            start_time = time.time()
            transcription = self.client.audio.transcriptions.create(
                file=(filename, audio_file),
                model="whisper-large-v3",
                response_format="text"
            )
            print(f"[GROQ] Whisper Transcription Success! Time: {time.time() - start_time:.2f}s")
            return transcription
        except Exception as e:
            print(f"[GROQ] Whisper Transcription Error: {e}")
            return f"Error transcribing audio: {e}"

    async def generate_chat_response(self, messages: list, system_prompt: str = "") -> str:
        """
        Generates a chat response using Groq's Llama 3 model.
        """
        if not self.client:
            raise Exception("Groq API Key not configured.")

        try:
            # Prepend system prompt if provided
            if system_prompt:
                messages = [{"role": "system", "content": system_prompt}] + messages

            print(f"[GROQ] Sending chat to Llama 3 (Model: llama-3.3-70b-versatile)...")
            start_time = time.time()
            completion = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile", # High intelligence model
                messages=messages,
                temperature=0.7,
                max_tokens=1024,
                top_p=1,
                stream=False,
                stop=None,
            )
            print(f"[GROQ] Llama 3 Generation Success! Time: {time.time() - start_time:.2f}s")
            return completion.choices[0].message.content
        except Exception as e:
            print(f"Groq Chat Generation Error: {e}")
            raise e

    async def generate_stream(self, messages: list, system_prompt: str = ""):
        """
        Streams chat responses using Groq's Llama 3 model.
        """
        if not self.client:
            raise Exception("Groq API Key not configured.")

        try:
            if system_prompt:
                messages = [{"role": "system", "content": system_prompt}] + messages

            print(f"[GROQ] Streaming chat from Llama 3 (Model: llama-3.3-70b-versatile)...")
            stream = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=messages,
                temperature=0.7,
                max_tokens=1024,
                top_p=1,
                stream=True,
                stop=None,
            )
            
            for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
                    
        except Exception as e:
            print(f"Groq Streaming Error: {e}")
            raise e

groq_service = GroqService()
