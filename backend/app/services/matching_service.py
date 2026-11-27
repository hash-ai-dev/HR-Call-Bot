from app.services.jd_service import JobDescription
from app.services.resume_service import Resume
from app.core.llm import llm_client
from typing import Dict, Any
import json

class MatchingService:
    async def calculate_score(self, jd: JobDescription, resume: Resume) -> Dict[str, Any]:
        """
        Calculates match percentage between JD and Resume using semantic LLM evaluation.
        """
        jd_dict = jd.dict() if hasattr(jd, 'dict') else jd.model_dump()
        resume_dict = resume.dict() if hasattr(resume, 'dict') else resume.model_dump()
        
        prompt = f"""
        Evaluate the candidate's Resume against the Job Description objectively and strictly.

        Job Description:
        {json.dumps(jd_dict, indent=2)}

        Resume:
        {json.dumps(resume_dict, indent=2)}
        
        Provide an accurate match score from 0 to 100 for the following categories: 
        1. skills (weight: 40 points maximum)
        2. experience (weight: 25 points maximum)
        3. domain (weight: 15 points maximum)
        4. tools (weight: 10 points maximum)
        5. education (weight: 10 points maximum)
        
        Sum them up to calculate the overall `match_percentage`. Return the values out of their maximum weights, not percentage!
        For example, if skills is perfect, it should be 40. The sum of the breakdown values should equal the match_percentage.
        
        Return ONLY a valid JSON object exactly in this format:
        {{
            "match_percentage": 85,
            "breakdown": {{
                "skills": 35,
                "experience": 20,
                "domain": 10,
                "tools": 10,
                "education": 10
            }}
        }}
        """
        
        messages = [{"role": "user", "content": prompt}]
        try:
            response = await llm_client.generate(
                messages, 
                system_prompt="You are an expert HR AI Recruiter. You accurately grade candidate resumes against job descriptions using semantic matching.",
                model="llama3.2:latest",
                force_local=True
            )
            
            # Clean up JSON
            json_str = response.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            elif json_str.startswith("```"):
                json_str = json_str[3:]
                
            if json_str.endswith("```"):
                json_str = json_str[:-3]
                
            json_str = json_str.strip()
            data = json.loads(json_str)
            return data
        except Exception as e:
            print(f"Error calling LLM for matching score: {e}")
            return {
                "match_percentage": 0,
                "breakdown": {
                    "skills": 0,
                    "experience": 0,
                    "domain": 0,
                    "tools": 0,
                    "education": 0
                }
            }

matching_service = MatchingService()
