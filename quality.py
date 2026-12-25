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

def repair(video,srt):
    """One bounded technical repair pass; never fabricate missing narration."""
    video=Path(video);srt=Path(srt)
    raw=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)],text=True)
    data=json.loads(raw);streams=data["streams"];duration=float(data["format"]["duration"])
    v=next((x for x in streams if x["codec_type"]=="video"),{})
    has_audio=any(x["codec_type"]=="audio" for x in streams)
    tmp=video.with_name(video.stem+".repair.mp4")
    args=["ffmpeg","-loglevel","error","-y","-i",str(video)]
    if not has_audio:
        raise RuntimeError("Cannot repair a missing narration/audio stream without regenerating voice")
    filters=[]
    if (v.get("width"),v.get("height"))!=(1080,1920):
        filters.append("scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2")
    if duration>=180: args += ["-t","179.5"]
    if filters: args += ["-vf",",".join(filters)]
    args += ["-af","loudnorm=I=-16:TP=-1.5:LRA=11","-c:v","libx264","-preset","veryfast","-crf","22","-c:a","aac","-movflags","+faststart",str(tmp)]
    subprocess.run(args,check=True)
    tmp.replace(video)
    # Clamp SRT cue times to the repaired duration and discard malformed cues.
    if srt.exists():
        blocks=[]
        for block in srt.read_text(encoding="utf-8").strip().split("\\n\\n"):
            lines=block.splitlines()
            if len(lines)<3 or "-->" not in lines[1]: continue
            try:
                left,right=map(str.strip,lines[1].split("-->"))
                def to_sec(st):
                    h,m,rest=st.split(":");ss,ms=rest.split(",");return int(h)*3600+int(m)*60+int(ss)+int(ms)/1000
                start=max(0,to_sec(left));end=min(duration,to_sec(right))
                if end<=start: continue
                def stamp2(t):
                    ms=round(t*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);ss,ms=divmod(ms,1000)
                    return f"{h:02}:{m:02}:{ss:02},{ms:03}"
                blocks.append(f"{len(blocks)+1}\\n{stamp2(start)} --> {stamp2(end)}\\n"+"\\n".join(lines[2:]))
            except Exception: continue
        srt.write_text("\\n\\n".join(blocks)+"\\n",encoding="utf-8")
    return inspect(video,srt)
