"""Free online neural narration with deterministic offline fallback."""
import asyncio, shutil, subprocess
from pathlib import Path

def synthesize(text,target,region):
    target=Path(target); mp3=target.with_suffix(".mp3")
    try:
        import edge_tts
        async def speak():
            voice="en-IN-NeerjaNeural" if region=="india" else "en-US-AriaNeural"
            await edge_tts.Communicate(text,voice,rate="+0%",volume="+0%").save(str(mp3))
        asyncio.run(asyncio.wait_for(speak(),timeout=30))
        subprocess.run(["ffmpeg","-loglevel","error","-y","-i",str(mp3),"-ar","22050","-ac","1",str(target)],check=True)
        mp3.unlink(missing_ok=True)
        return "edge-tts-neural"
    except Exception as exc:
        mp3.unlink(missing_ok=True)
        subprocess.run(["espeak-ng","-v","en-us","-s","148","-w",str(target),text],check=True)
        return "espeak-offline-fallback"
