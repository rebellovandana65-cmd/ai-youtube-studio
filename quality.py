"""Deterministic MP4, caption and audio validation; no unsupported AI claims."""
import json,re,subprocess
from pathlib import Path

def inspect(video,srt):
    video=Path(video);srt=Path(srt);issues=[]
    if not video.exists() or video.stat().st_size<100000: return {"pass":False,"issues":["missing or implausibly small MP4"]}
    raw=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)],text=True)
    data=json.loads(raw);streams=data["streams"];v=next((x for x in streams if x["codec_type"]=="video"),{})
    duration=float(data["format"]["duration"])
    if (v.get("width"),v.get("height"))!=(1080,1920): issues.append("wrong vertical resolution")
    if duration>=180 or duration<10: issues.append("duration outside 10-179 seconds")
    if not any(x["codec_type"]=="audio" for x in streams): issues.append("audio stream missing")
    text=srt.read_text(encoding="utf-8") if srt.exists() else ""
    blocks=[x for x in text.strip().split("\n\n") if x.strip()]
    if not blocks: issues.append("subtitle file empty")
    previous=0
    for block in blocks:
        lines=block.splitlines()
        if len(lines)<3 or "-->" not in lines[1]: issues.append("malformed subtitle block");continue
        def sec(stamp):
            h,m,rest=stamp.split(":");s,ms=rest.split(",");return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
        try:
            left,right=map(str.strip,lines[1].split("-->"));start,end=sec(left),sec(right)
            if start<previous or end<=start or end>duration+0.5: issues.append("subtitle timing invalid");break
            previous=end
        except Exception: issues.append("subtitle timestamp invalid");break
    # Detect a completely silent audio stream, not speech quality.
    audio=subprocess.run(["ffmpeg","-hide_banner","-i",str(video),"-af","volumedetect","-f","null","-"],capture_output=True,text=True)
    match=re.search(r"mean_volume:\s*(-?[0-9.]+) dB",audio.stderr)
    if not match or float(match.group(1))<-50: issues.append("audio absent or near-silent")
    return {"pass":not issues,"issues":issues,"duration_seconds":round(duration,2),
            "resolution":f"{v.get('width')}x{v.get('height')}","bytes":video.stat().st_size,
            "subtitle_blocks":len(blocks),"audio_mean_db":float(match.group(1)) if match else None}
