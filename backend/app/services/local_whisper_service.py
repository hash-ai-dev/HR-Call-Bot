import whisper
import torch
import os
import io
import shutil

class LocalWhisperService:
    def __init__(self):
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
        # Ensure ffmpeg component is available
        try:
            import imageio_ffmpeg
            ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
            print(f"Found ffmpeg at: {ffmpeg_path}")
            
            # Check if ffmpeg is callable
            import subprocess
            try:
                subprocess.check_call(["ffmpeg", "-version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print("ffmpeg is already callable from PATH")
            except (FileNotFoundError, subprocess.CalledProcessError):
                print("ffmpeg not callable, ensuring it's in the current directory...")
                # Copy to current working directory (where uvicorn runs)
                target_path = os.path.join(os.getcwd(), "ffmpeg.exe")
                if not os.path.exists(target_path):
                    print(f"Copying ffmpeg to {target_path}...")
                    try:
                        shutil.copy(ffmpeg_path, target_path)
                        print("Copy successful.")
                    except Exception as copy_err:
                        print(f"Failed to copy ffmpeg: {copy_err}")
                
                # Add current dir to PATH just in case
                if os.getcwd() not in os.environ["PATH"]:
                    os.environ["PATH"] += os.pathsep + os.getcwd()
                    
        except ImportError:
            print("imageio-ffmpeg not found. Please install ffmpeg or run 'pip install imageio-ffmpeg'.")
        except Exception as e:
            print(f"Error setting up ffmpeg path: {e}")

        print(f"Loading Whisper model on {self.device}...")
        try:
            # Load 'base' model - good balance of speed/accuracy for GTX 1650
            # Options: tiny, base, small, medium, large
            self.model = whisper.load_model("base", device=self.device)
            print("Whisper model loaded successfully.")
        except Exception as e:
            print(f"Failed to load Whisper model: {e}")

    def transcribe(self, audio_bytes: bytes, filename: str = "audio.wav") -> str:
        """
        Transcribes audio bytes using local Whisper model.
        """
        if not self.model:
            return "Error: Whisper model not loaded."

        try:
            # Save bytes to temp file because Whisper expects a file path or numpy array
            temp_filename = f"temp_{filename}"
            with open(temp_filename, "wb") as f:
                f.write(audio_bytes)
            
            # Transcribe
            result = self.model.transcribe(temp_filename, fp16=False) # fp16=False for CPU compatibility if fallback needed
            text = result["text"].strip()
            
            # Cleanup
            if os.path.exists(temp_filename):
                os.remove(temp_filename)
                
            return text
        except Exception as e:
            print(f"Local Whisper Transcription Error: {e}")
            return f"Error transcribing audio: {e}"

local_whisper_service = LocalWhisperService()
