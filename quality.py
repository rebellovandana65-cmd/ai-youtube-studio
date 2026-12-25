"""Technical quality gates for mobile-first Shorts exports."""
import json,re,subprocess
from pathlib import Path

def probe(video):
    raw=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)],text=True)
    return json.loads(raw)

def inspect(video,srt,thumbnail=None):
    video=Path(video);srt=Path(srt);issues=[]
    if not video.exists() or video.stat().st_size<100000:
        return {"pass":False,"issues":["missing or implausibly small MP4"]}
    data=probe(video);streams=data["streams"]
    v=next((x for x in streams if x["codec_type"]=="video"),{})
    audio=next((x for x in streams if x["codec_type"]=="audio"),{})
    duration=float(data["format"]["duration"])
    if (v.get("width"),v.get("height"))!=(1080,1920):issues.append("wrong vertical resolution")
    if duration>=180 or duration<10:issues.append("duration outside 10-179 seconds")
    if not audio:issues.append("audio stream missing")
    if v.get("codec_name")!="h264":issues.append("video is not H.264")
    if audio and audio.get("codec_name")!="aac":issues.append("audio is not AAC")
    if v.get("pix_fmt")!="yuv420p":issues.append("pixel format is not mobile-compatible yuv420p")
    try:
        num,den=v.get("avg_frame_rate","0/1").split("/")
        fps=float(num)/float(den)
        if not 23<=fps<=31:issues.append("frame rate outside expected 24-30 fps")
    except Exception:issues.append("frame rate unavailable")
    text=srt.read_text(encoding="utf-8") if srt.exists() else ""
    blocks=[x for x in text.strip().split("\n\n") if x.strip()]
    if not blocks:issues.append("subtitle file empty")
    previous=0;last=0
    for block in blocks:
        lines=block.splitlines()
        if len(lines)<3 or "-->" not in lines[1]:
            issues.append("malformed subtitle block");continue
        def sec(stamp):
            h,m,rest=stamp.split(":");ss,ms=rest.split(",")
            return int(h)*3600+int(m)*60+int(ss)+int(ms)/1000
        try:
            left,right=map(str.strip,lines[1].split("-->"));start,end=sec(left),sec(right)
            if start<previous or end<=start or end>duration+.5:
                issues.append("subtitle timing invalid");break
            if any(len(line)>52 for line in lines[2:]):
                issues.append("subtitle line exceeds mobile-safe width")
            previous=end;last=end
        except Exception:
            issues.append("subtitle timestamp invalid");break
    if duration-last>2.5:issues.append("subtitle coverage ends too early")
    audio_check=subprocess.run(["ffmpeg","-hide_banner","-i",str(video),"-af","volumedetect","-f","null","-"],capture_output=True,text=True)
    mean=re.search(r"mean_volume:\s*(-?[0-9.]+) dB",audio_check.stderr)
    peak=re.search(r"max_volume:\s*(-?[0-9.]+) dB",audio_check.stderr)
    if not mean or float(mean.group(1))<-50:issues.append("audio absent or near-silent")
    if peak and float(peak.group(1))>0:issues.append("audio clipping detected")
    thumbnail_size=None
    if thumbnail:
        try:
            from PIL import Image
            with Image.open(thumbnail) as im:thumbnail_size=list(im.size)
            if thumbnail_size != [1280,720]:issues.append("thumbnail must be 1280x720 (16:9)")
        except Exception:
            issues.append("thumbnail missing or unreadable")
    return {"pass":not issues,"issues":issues,"thumbnail_size":thumbnail_size,
      "duration_seconds":round(duration,2),"resolution":f"{v.get('width')}x{v.get('height')}",
      "video_codec":v.get("codec_name"),"audio_codec":audio.get("codec_name"),
      "fps":v.get("avg_frame_rate"),"bytes":video.stat().st_size,
      "subtitle_blocks":len(blocks),"audio_mean_db":float(mean.group(1)) if mean else None,
      "audio_peak_db":float(peak.group(1)) if peak else None}

def repair(video,srt):
    """One bounded technical repair pass; do not fabricate absent narration."""
    video=Path(video);srt=Path(srt);data=probe(video);streams=data["streams"]
    duration=float(data["format"]["duration"]);v=next((x for x in streams if x["codec_type"]=="video"),{})
    if not any(x["codec_type"]=="audio" for x in streams):
        raise RuntimeError("Cannot repair missing narration/audio")
    tmp=video.with_name(video.stem+".repair.mp4");args=["ffmpeg","-loglevel","error","-y","-i",str(video)]
    if duration>=180:args += ["-t","179.5"]
    filters=[]
    if (v.get("width"),v.get("height"))!=(1080,1920):
        filters.append("scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2")
    args += ["-vf",",".join(filters) if filters else "null","-af","loudnorm=I=-16:TP=-1.5:LRA=11",
      "-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","22","-c:a","aac","-movflags","+faststart",str(tmp)]
    subprocess.run(args,check=True);tmp.replace(video)
    return inspect(video,srt)
