import httpx
import asyncio

async def check_ollama():
    base_url = "http://localhost:11434"
    print(f"Checking Ollama at {base_url}...")
    
    try:
        async with httpx.AsyncClient() as client:
            # Check Root
            resp = await client.get(base_url)
            print(f"Root Status: {resp.status_code}")
            
            # List Models
            resp = await client.get(f"{base_url}/api/tags")
            if resp.status_code == 200:
                models = resp.json().get("models", [])
                print("\nAvailable Models:")
                for m in models:
                    print(f"- {m['name']}")
            else:
                print(f"Failed to list models: {resp.text}")

    except Exception as e:
        print(f"\nERROR: Could not connect to Ollama: {e}")
        print("Please ensure Ollama is running and accessible at localhost:11434")

if __name__ == "__main__":
    asyncio.run(check_ollama())
