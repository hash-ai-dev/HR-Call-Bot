from typing import List, Optional, Dict, Any
import httpx
import json
import logging
from app.core.config import settings
from app.services.groq_service import groq_service

logger = logging.getLogger("uvicorn.error")

class LLMInterface:
    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL

    async def generate(self, messages: list, system_prompt: str = "You are a helpful AI assistant.", model: str = None, force_local: bool = False) -> str:
        """
        Generates a response from the LLM (Groq > Ollama > Mock).
        If force_local is True, Groq is bypassed.
        If model is provided, it attempts to use that model in Ollama instead of the default.
        """
        # 1. Try Groq
        if groq_service.client and not force_local:
             try:
                 return await groq_service.generate_chat_response(messages, system_prompt)
             except Exception as e:
                 logger.warning(f"Groq generation failed: {e}. Falling back to Local LLM.")

        # 2. Try Local Ollama
        target_model = model if model else self.model
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                chat_payload = {
                     "model": target_model,
                     "messages": [{"role": "system", "content": system_prompt}] + messages,
                     "stream": False
                }

                try:
                    response = await client.post(f"{self.base_url}/api/chat", json=chat_payload)
                    response.raise_for_status()
                    result = response.json()
                    return result["message"]["content"]
                except Exception as chat_err:
                     logger.warning(f"Chat endpoint failed: {repr(chat_err)}. Trying /api/generate...")
                     prompt_text = messages[-1]["content"] if messages else ""
                     # Fallback to /api/generate
                     gen_payload = {
                         "model": target_model,
                         "prompt": f"{system_prompt}\n\nUser: {prompt_text}\n\nAssistant:",
                         "stream": False
                     }
                     response = await client.post(f"{self.base_url}/api/generate", json=gen_payload)
                     response.raise_for_status()
                     result = response.json()
                     return result["response"]

        except Exception as e:
            logger.error(f"Error calling LLM: {repr(e)}")
            logger.info("Falling back to Mock LLM...")
            prompt = messages[-1]["content"] if messages else ""
            return await self.mock_generate(prompt)

    async def generate_stream(self, messages: list, system_prompt: str = "You are a helpful AI assistant."):
        """
        Generates a streaming response from the LLM (Groq > Ollama).
        """
        # 1. Try Groq Streaming
        if groq_service.client:
            try:
                async for chunk in groq_service.generate_stream(messages, system_prompt):
                    yield chunk
                return # Successfully streamed from Groq
            except Exception as e:
                logger.warning(f"Groq streaming failed: {e}. Falling back to Local LLM stream.")

        # 2. Try Local Ollama Streaming
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                chat_payload = {
                     "model": self.model,
                     "messages": [{"role": "system", "content": system_prompt}] + messages,
                     "stream": True # Enable streaming
                }
                
                async with client.stream("POST", f"{self.base_url}/api/chat", json=chat_payload) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                yield data["message"]["content"]
                                
        except Exception as e:
            logger.error(f"Error streaming LLM: {e}")
            yield "Sorry, there was an error connecting to my brain."

    async def mock_generate(self, prompt: str) -> str:
        """
        Mock generation for testing when LLM is offline.
        """
        # Simple heuristic to return valid JSON for extraction tasks
        if "Extract the following details from the Job Description" in prompt:
             return '''
             {
                "role": "Software Engineer (Mock)",
                "must_have_skills": ["Python", "React", "FastAPI"],
                "good_to_have_skills": ["Docker", "Kubernetes"],
                "experience_required_years": 3,
                "tools": ["Git", "VS Code"],
                "domain": "Technology",
                "soft_skills": ["Communication", "Problem Solving"],
                "education_requirement": "Bachelors in CS"
             }
             '''
        elif "Extract the following details from the Resume" in prompt:
            return '''
            {
                "candidate_name": "John Doe (Mock)",
                "phone_number": "123-456-7890",
                "email": "john@example.com",
                "skills": ["Python", "React", "JavaScript"],
                "experience_years": 4,
                "company_history": ["Tech Corp", "Startup Inc"],
                "projects": ["E-commerce App", "AI Chatbot"],
                "education": ["BS Computer Science"],
                "certifications": ["AWS Certified"]
            }
            '''
        
        return "I apologize, but I am currently running in offline mode. I can hear you, but my brain is disconnected from the LLM. Please check your Ollama connection."

llm_client = LLMInterface()
