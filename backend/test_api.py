import requests

def test_extraction():
    url = "http://localhost:8000/api/v1/extract-jd"
    files = {'file': ('test.txt', 'Software Engineer needed. Skills: Python, React.', 'text/plain')}
    
    try:
        resp = requests.post(url, files=files)
        print(f"Status: {resp.status_code}")
        print(f"Response: {resp.json()}")
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    test_extraction()
