from app.core.llm import llm_client
from pydantic import BaseModel
from typing import List, Optional

class Project(BaseModel):
    title: str
    description: str

class Resume(BaseModel):
    candidate_name: str
    phone_number: str
    email: str
    skills: List[str]
    experience_years: int
    company_history: List[str]
    projects: List[Project]
    education: List[str]
    certifications: List[str]

class ResumeService:
    async def parse_resume(self, resume_text: str) -> Resume:
        """
        Extracts structured data from Resume text using LLM.
        """
        prompt = f"""
        Extract the following details from the Resume below into a valid JSON object:
        - candidate_name (string)
        - phone_number (string)
        - email (string)
        - skills (list of strings)
        - experience_years (integer)
        - company_history (list of strings)
        - projects (list of objects with "title" and "description")
        - education (list of strings)
        - certifications (list of strings)

        Resume Text:
        {resume_text}
        
        Return ONLY the JSON object.
        """
        
        try:
            messages = [{"role": "user", "content": prompt}]
            response = await llm_client.generate(messages, system_prompt="You are an expert Resume Parser. Extract structured data from Resume text. Do not output anything but JSON.")
            
            # Basic cleanup
            json_str = response.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            elif json_str.startswith("```"):
                json_str = json_str[3:]
                
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            
            json_str = json_str.strip()
            
            import json
            data = json.loads(json_str)
            
            # Normalize data to handle None values from LLM
            normalized_data = {
                "candidate_name": data.get("candidate_name") or "Unknown",
                "phone_number": data.get("phone_number") or "",
                "email": data.get("email") or "",
                "skills": data.get("skills") or [],
                "experience_years": data.get("experience_years") if isinstance(data.get("experience_years"), int) else 0,
                "company_history": data.get("company_history") or [],
                "projects": [
                    {"title": p.get("title", ""), "description": p.get("description", "")}
                    for p in (data.get("projects") or [])
                    if isinstance(p, dict)
                ],
                "education": data.get("education") or [],
                "certifications": data.get("certifications") or []
            }
            
            return Resume(**normalized_data)
            
        except Exception as e:
            print(f"Error parsing Resume: {e}")
            return Resume(
                candidate_name="Unknown", phone_number="", email="", skills=[], 
                experience_years=0, company_history=[], projects=[], education=[], certifications=[]
            )

resume_service = ResumeService()
