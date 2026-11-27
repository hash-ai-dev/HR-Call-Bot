import sys
import os
import asyncio

# Ensure we can import app modules
sys.path.append(os.getcwd())

from app.services.interview_service import interview_manager

async def test():
    print(f"CWD: {os.getcwd()}")
    
    session_id = "debug_test_session"
    print(f"Creating session: {session_id}")
    
    res = await interview_manager.start_interview(session_id, "DebugUser", "DebugRole")
    print(f"Start Result: {res}")
    
    # Verify persistence
    if os.path.exists("sessions.json"):
        print("SUCCESS: sessions.json exists")
        with open("sessions.json", "r") as f:
            print(f"File content: {f.read()}")
    else:
        print("FAILURE: sessions.json not found")

    # Verify log
    if os.path.exists("interview_debug.log"):
         print("SUCCESS: interview_debug.log exists")
    else:
         print("FAILURE: interview_debug.log not found")

if __name__ == "__main__":
    asyncio.run(test())
