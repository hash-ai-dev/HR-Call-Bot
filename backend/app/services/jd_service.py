from app.core.llm import llm_client
from pydantic import BaseModel
from typing import List, Optional

class JobDescription(BaseModel):
    role: str
    must_have_skills: List[str]
    good_to_have_skills: List[str]
    experience_required_years: int
    tools: List[str]
    domain: str
    soft_skills: List[str]
    education_requirement: str

class JDService:
    async def extract_requirements(self, jd_text: str) -> JobDescription:
        """
        Extracts structured requirements from JD text using LLM.
        """
        prompt = f"""
        Extract the following details from the Job Description below into a valid JSON object:
        - role (string)
        - must_have_skills (list of strings)
        - good_to_have_skills (list of strings)
        - experience_required_years (integer)
        - tools (list of strings)
        - domain (string)
        - soft_skills (list of strings)
        - education_requirement (string)

        Job Description:
        {jd_text}
        
        Return ONLY the JSON object.
        """
        
        try:
            messages = [{"role": "user", "content": prompt}]
            response = await llm_client.generate(messages, system_prompt="You are an expert HR Parser. Extract structured data from JD text.")
            # Basic cleanup if the LLM wraps in markdown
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
                "role": data.get("role") or "Unknown",
                "must_have_skills": data.get("must_have_skills") or [],
                "good_to_have_skills": data.get("good_to_have_skills") or [],
                "experience_required_years": data.get("experience_required_years") if isinstance(data.get("experience_required_years"), int) else 0,
                "tools": data.get("tools") or [],
                "domain": data.get("domain") or "",
                "soft_skills": data.get("soft_skills") or [],
                "education_requirement": data.get("education_requirement") or ""
            }
            
            return JobDescription(**normalized_data)
            
        except Exception as e:
            print(f"Error parsing JD: {e}")
            # Fallback or empty object for now
            return JobDescription(
                role="Unknown", must_have_skills=[], good_to_have_skills=[], 
                experience_required_years=0, tools=[], domain="", soft_skills=[], education_requirement=""
            )

jd_service = JDService()
