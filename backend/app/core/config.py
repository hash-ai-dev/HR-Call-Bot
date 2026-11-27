import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "AI HR Screening Agent"
    API_V1_STR: str = "/api/v1"
    
    # LLM Settings
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    
    # Voice Settings
    TTS_VOICE: str = "en-US-ChristopherNeural" # Example Edge TTS voice

    # Groq Settings
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")

    # Twilio Settings
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_PHONE_NUMBER: str = os.getenv("TWILIO_PHONE_NUMBER", "")
    BASE_URL: str = os.getenv("BASE_URL", "http://localhost:8000") # Need public URL for Twilio
    
    class Config:
        case_sensitive = True

settings = Settings()
