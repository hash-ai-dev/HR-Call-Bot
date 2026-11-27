import os
import sys

# Add backend to sys.path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

try:
    import imageio_ffmpeg
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    print(f"DEBUG: imageio-ffmpeg executable: {ffmpeg_path}")
    
    ffmpeg_dir = os.path.dirname(ffmpeg_path)
    if ffmpeg_dir not in os.environ["PATH"]:
        print(f"DEBUG: Adding {ffmpeg_dir} to PATH")
        os.environ["PATH"] += os.pathsep + ffmpeg_dir
    else:
        print("DEBUG: ffmpeg dir already in PATH")
        
    # Check if we can execute ffmpeg
    import subprocess
    try:
        version = subprocess.check_output(["ffmpeg", "-version"]).decode("utf-8")
        print(f"DEBUG: ffmpeg found! Version: {version.splitlines()[0]}")
    except FileNotFoundError:
        print("ERROR: ffmpeg still not found in subprocess call!")
    except Exception as e:
        print(f"ERROR calling ffmpeg: {e}")

    # Now try importing the service
    from app.services.local_whisper_service import LocalWhisperService
    service = LocalWhisperService()
    print("Service initialized.")
    
except Exception as e:
    print(f"CRITICAL ERROR: {e}")
    import traceback
    traceback.print_exc()
