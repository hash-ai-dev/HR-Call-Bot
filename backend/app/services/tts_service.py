import os
import re
import uuid
import asyncio
import numpy as np
import scipy.io.wavfile as wavfile
from kokoro import KPipeline

AUDIO_DIR = "backend/static/audio"
os.makedirs(AUDIO_DIR, exist_ok=True)

class TTSService:
    def __init__(self):
        # Kokoro pipeline initialization
        self.pipeline = None
        self.voice = "af_heart" # Default good english voice for Kokoro
        
    def _init_pipeline(self):
        if self.pipeline is None:
            print("[TTS] Initializing Kokoro TTS Pipeline...")
            self.pipeline = KPipeline(lang_code='a')  # 'a' for American English
            print("[TTS] Kokoro initialization complete.")
    
    def preprocess_text(self, text: str) -> str:
        """Cleans text for TTS."""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', text).strip()
        text = text.replace("vs.", "versus")
        text = text.replace("etc.", "etcetera")
        text = text.replace("e.g.", "for example")
        text = text.replace("i.e.", "that is")
        return text
        
    async def generate_audio_stream(self, text_stream):
        """
        Consumes an async text stream from the LLM, chunks it by sentence,
        and yields raw PCM audio bytes to stream back to the client.
        """
        self._init_pipeline()
        
        buffer = ""
        # Match boundaries like punctuation
        sentence_end_pattern = re.compile(r'([.!?]+)\s+')
        
        async for chunk in text_stream:
            buffer += chunk
            # Check for sentence boundaries
            while True:
                match = sentence_end_pattern.search(buffer)
                if not match:
                    break
                end_pos = match.end()
                sentence = buffer[:end_pos].strip()
                buffer = buffer[end_pos:]
                
                if sentence:
                    # Yield audio for this sentence
                    pcm_bytes = await self._synthesize_sentence(sentence)
                    if pcm_bytes:
                        yield pcm_bytes
        
        # Process any remaining text in the buffer
        buffer = buffer.strip()
        if buffer:
            pcm_bytes = await self._synthesize_sentence(buffer)
            if pcm_bytes:
                yield pcm_bytes

    async def _synthesize_sentence(self, sentence: str):
        """Generate audio for a single sentence and return raw PCM float32 bytes."""
        processed = self.preprocess_text(sentence)
        if not processed:
            return None
        
        try:
            # Kokoro is sync, we run it in thread to avoid blocking event loop
            generator = await asyncio.to_thread(self.pipeline, processed, self.voice, 1.0, r'\n+')
            audio_data = []
            
            for index, (graphemes, phonemes, audio) in enumerate(generator):
                if audio is not None and len(audio) > 0:
                    audio_data.append(audio)
            
            if audio_data:
                # Concatenate all generated audio arrays
                full_audio = np.concatenate(audio_data)
                # Convert to Float32 bytes, scaling isn't strictly necessary if it's already float [-1, 1]
                # Default sample rate for Kokoro is 24kHz
                return full_audio.astype(np.float32).tobytes()
        except Exception as e:
            print(f"[TTS] Error synthesizing sentence '{sentence}': {e}")
            return None
            
    async def generate_audio(self, text: str) -> str:
        """
        Fallback for full generation: Generates WAV audio from text using Kokoro TTS.
        Returns the filename (relative path).
        """
        self._init_pipeline()
        processed_text = self.preprocess_text(text)
        
        filename = f"{uuid.uuid4()}.wav"
        filepath = os.path.join(AUDIO_DIR, filename)
        
        try:
            generator = await asyncio.to_thread(self.pipeline, processed_text, self.voice, 1.0, r'\n+')
            audio_data = []
            
            for index, (graphemes, phonemes, audio) in enumerate(generator):
                 if audio is not None and len(audio) > 0:
                     audio_data.append(audio)
            
            if audio_data:
                full_audio = np.concatenate(audio_data)
                # Save as standard WAV (24000 Hz for Kokoro)
                wavfile.write(filepath, 24000, full_audio)
                return filename
            else:
                return "error.wav"
                
        except Exception as e:
            print(f"[TTS] Generation Error: {e}")
            return "error.wav"

tts_service = TTSService()
