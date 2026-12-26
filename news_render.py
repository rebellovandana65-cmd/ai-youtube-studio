"""Vertical newsroom renderer with story-specific imagery, motion, captions and audio mix."""
import json,subprocess,wave,os,hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
from scripts.render_news_preview import make_music
from voice import synthesize
from quality import inspect
W,H=1080,1920
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def run(args):subprocess.run([str(x) for x in args],check=True)
def wrap(draw,text,font,width):
    lines=[]
    for word in (text or "").split():
        if lines and draw.textlength(lines[-1]+" "+word,font=font)<=width:lines[-1]+=" "+word
        else:lines.append(word)
    return lines
def category(title):
    t=title.lower()
    for words,label in [(("election","minister","government","parliament","court","policy"),"POLICY & GOVERNMENT"),
      (("war","strike","army","ceasefire","military","conflict"),"WORLD AFFAIRS"),
      (("storm","flood","earthquake","climate","fire","cyclone"),"WEATHER & CLIMATE"),
      (("health","hospital","cancer","medical","disease"),"HEALTH"),
      (("business","economy","budget","bank","market","trade"),"BUSINESS & ECONOMY"),
      (("technology","artificial intelligence","data","space","science"),"SCIENCE & TECHNOLOGY")]:
        if any(w in t for w in words):return label
    return "LATEST DEVELOPMENTS"
def card(region,story,index,total,target,photo=None,hook=False):
    im=Image.new("RGB",(W,H),"#071321");d=ImageDraw.Draw(im)
    accent="#ffbd45" if region=="india" else "#43d9e8"
    f=lambda n,regular=False:ImageFont.truetype(REG if regular else BOLD,n)
    d.rectangle((0,0,W,16),fill=accent);d.rectangle((64,174,1016,178),fill=accent)
    for x in range(40,1080,120):d.line((x,210,x,1770),fill="#10243a",width=1)
    for y in range(250,1800,120):d.line((35,y,1045,y),fill="#10243a",width=1)
    d.text((64,58),"NEWS DESK  /  "+region.upper(),font=f(34),fill=accent)
    d.text((64,205),("TODAY'S TOP STORY" if hook else category(story["title"])),font=f(28),fill=accent)
    d.text((64,260),f"STORY {index:02d}  /  {total:02d}",font=f(24),fill="#9bb0c6")
    max_width=920
    if photo and Path(photo).exists():
        with Image.open(photo) as src:pic=ImageOps.fit(src.convert("RGB"),(920,380))
        im.paste(pic,(80,330));d.rectangle((80,330,1000,710),outline=accent,width=3)
        d.rounded_rectangle((95,345,530,392),radius=10,fill="#071321")
        d.text((112,352),"ILLUSTRATIVE IMAGE • NOT EVENT FOOTAGE",font=f(17),fill="#ffffff")
        y=770;size=43;max_width=900;max_height=270
    else:
        from visuals import draw_category
        draw_category(d,category(story["title"]),850,700,accent)
        y=390;size=62;max_width=650;max_height=560
    lines=[]
    while size>=32:
        ff=f(size);lines=wrap(d,story["title"],ff,max_width)
        if len(lines)*int(size*1.22)<=max_height:break
        size-=2
    ff=f(size)
    for line in lines:
        d.text((72,y),line,font=ff,fill="white",stroke_width=1,stroke_fill="#071321");y+=int(size*1.22)
    # A short factual feed summary appears on screen, not only in the voiceover.
    summary=(story.get("description") or "Open the linked publisher report for the full details.")[:260]
    sy=max(y+28,1050 if photo else 990)
    if sy<1220:
        d.rounded_rectangle((64,sy,1016,1215),radius=22,fill="#10243a",outline="#29445d",width=2)
        d.text((92,sy+22),"THE STORY",font=f(21),fill=accent)
        sf=f(27,True);summary_lines=wrap(d,summary,sf,870)[:3]
        ty=sy+62
        for line in summary_lines:
            d.text((92,ty),line,font=sf,fill="#edf4fb");ty+=38
    d.rounded_rectangle((64,1290,1016,1515),radius=24,fill="#10243a",outline="#29445d",width=2)
    d.text((94,1315),"SOURCE",font=f(23),fill=accent)
    d.text((94,1360),story.get("source_name") or story["source"].removeprefix("www."),font=f(32),fill="white")
    count=story.get("corroboration_count",1)
    label=f"{count} publisher reports found" if count>1 else "Single-source report • verify before sharing"
    d.text((94,1420),label,font=f(23,True),fill="#b8c8d9")
    d.rectangle((64,1580,1016,1588),fill="#29445d")
    d.rectangle((64,1580,64+int(952*index/max(1,total)),1588),fill=accent)
    d.text((64,1660),"READ THE SOURCES  •  CONTEXT BEFORE CONCLUSIONS",font=f(21),fill="#9bb0c6")
    im.save(target)
def caption_chunks(text,max_chars=36,max_words=7):
    result=[];line=[]
    for word in text.split():
        candidate=" ".join(line+[word])
        if line and (len(candidate)>max_chars or len(line)>=max_words):
            result.append(" ".join(line));line=[word]
        else:line.append(word)
    if line:result.append(" ".join(line))
    return result

def make_thumbnail(region,story,target):
    im=Image.new("RGB",(1280,720),"#071321");d=ImageDraw.Draw(im)
    accent="#ffbd45" if region=="india" else "#43d9e8"
    d.rectangle((0,0,1280,14),fill=accent)
    for x in range(20,1280,100):d.line((x,30,x,690),fill="#10243a",width=1)
    for y in range(40,720,80):d.line((20,y,1260,y),fill="#10243a",width=1)
    d.text((62,48),"NEWS DESK  /  "+region.upper(),font=ImageFont.truetype(BOLD,28),fill=accent)
    d.text((62,125),"TODAY'S TOP STORY",font=ImageFont.truetype(BOLD,25),fill="#a9bdcf")
    size=62;lines=[]
    while size>=40:
        font=ImageFont.truetype(BOLD,size);lines=wrap(d,story["title"],font,820)
        if len(lines)<=4 and len(lines)*int(size*1.18)<=340:break
        size-=2
    y=190
    for line in lines[:4]:
        d.text((62,y),line,font=font,fill="white");y+=int(size*1.18)
    from visuals import draw_category
    draw_category(d,category(story["title"]),1080,380,accent)
    d.rounded_rectangle((62,625,1218,680),radius=12,fill="#10243a",outline="#29445d",width=2)
    d.text((88,637),(story.get("source_name") or story["source"].removeprefix("www."))[:55],font=ImageFont.truetype(BOLD,24),fill="#edf4fb")
    d.text((1010,640),"DAILY BRIEF",font=ImageFont.truetype(BOLD,20),fill=accent)
    im.save(target,format="PNG",optimize=True)

def stamp(t):
    ms=round(t*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"
def write_ass(captions,path):
    # SRT has no script resolution. Explicit ASS coordinates prevent oversized
    # captions when libass renders vertical 1080x1920 video.
    def ass_time(t):
        h,m,sec=t.replace(",",".").split(":")
        return f"{int(h)}:{int(m):02d}:{float(sec):05.2f}"
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,42,&H00FFFFFF,&H00FFFFFF,&H00101824,&H90081018,0,0,0,0,100,100,0,0,3,2,0,2,70,70,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines=[header]
    for block in captions:
        parts=block.splitlines()
        if len(parts)<3:continue
        start,end=parts[1].split(" --> ")
        text=" ".join(parts[2:]).replace("\\","/").replace("{","(").replace("}",")")
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Caption,,0,0,0,,{text}")
    Path(path).write_text("\n".join(lines)+"\n",encoding="utf-8")

def cached_voice(text, target, region):
    # Reuse audio only for identical text and region during a repair pass.
    target=Path(target)
    digest=hashlib.sha256((region+"\0"+text+"\0voice-v1").encode()).hexdigest()
    cache=target.parent/"voice-cache";cache.mkdir(exist_ok=True)
    wav=cache/(digest+".wav");mode=cache/(digest+".txt")
    if not wav.exists() or not mode.exists():
        engine=synthesize(text,wav,region)
        mode.write_text(engine)
    import shutil
    shutil.copyfile(wav,target)
    return mode.read_text().strip()

def render(region,stories,out,hook):
    out=Path(out).resolve();work=out/"work";work.mkdir(exist_ok=True)
    segments=[];captions=[];cursor=0;credits=[];voice_modes=[]
    intro_wav=work/"intro.wav";voice_modes.append(cached_voice(hook,intro_wav,region))
    with wave.open(str(intro_wav)) as f:intro_d=f.getnframes()/f.getframerate()
    intro_img=work/"intro.png";card(region,stories[0],1,len(stories),intro_img,hook=True)
    segments.append((intro_img,intro_wav,intro_d+.25))
    captions.append(f"1\n{stamp(0)} --> {stamp(intro_d)}\n{hook}\n");cursor=intro_d+.25
    rendered=[]
    for i,s in enumerate(stories,1):
        wav=work/f"voice{i}.wav";voice_modes.append(cached_voice(s["narration"],wav,region))
        with wave.open(str(wav)) as f:duration=f.getnframes()/f.getframerate()
        if cursor+duration+.35>175:break
        img=work/f"card{i}.png";photo=work/f"photo{i}.jpg";credit=None
        if os.getenv("NEWS_DISABLE_IMAGES")!="1" and not s.get("repair_vector"):
            from news_media import illustration
            credit=illustration(s["title"],photo)
        if credit:credits.append(credit)
        card(region,s,i,len(stories),img,photo if credit else None)
        words=s["narration"].split();chunks=caption_chunks(s["narration"]);t=cursor
        for chunk in chunks:
            end=t+duration*len(chunk.split())/max(1,len(words))
            captions.append(f"{len(captions)+1}\n{stamp(t)} --> {stamp(end)}\n{chunk}\n");t=end
        segments.append((img,wav,duration+.35));cursor+=duration+.35;rendered.append(s)
    if not rendered:raise RuntimeError("No story fits the 3-minute duration budget")
    (out/"captions.srt").write_text("\n".join(captions),encoding="utf-8")
    for i,(img,wav,dur) in enumerate(segments):
        digest=hashlib.sha256(img.read_bytes()+wav.read_bytes()+str(round(dur,3)).encode()+b"segment-v1").hexdigest()
        cached=work/("segment-"+digest+".mp4")
        if cached.exists():
            import shutil
            shutil.copyfile(cached,work/f"seg{i}.mp4")
            continue
        run(["ffmpeg","-loglevel","error","-y","-loop","1","-i",img,"-i",wav,
          "-vf","scale=1200:2134,zoompan=z='min(zoom+0.00025,1.06)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24,format=yuv420p",
          "-af","apad","-t",f"{dur:.3f}","-c:v","libx264","-preset","veryfast","-crf","21","-c:a","aac","-ar","48000",work/f"seg{i}.mp4"])
        import shutil
        shutil.copyfile(work/f"seg{i}.mp4",cached)
    listing=work/"concat.txt";listing.write_text("".join(f"file 'seg{i}.mp4'\n" for i in range(len(segments))))
    music=work/"bed.wav";make_music(music,cursor)
    ass=out/"captions.ass"
    write_ass(captions,ass)
    sub=str(ass).replace("\\","/").replace(":","\\:")
    vf=f"ass='{sub}'"
    run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i",listing,"-i",music,
      "-filter_complex",f"[0:v]{vf}[v];[0:a]asplit=2[sc][voice];[1:a]volume=0.22[bed];[bed][sc]sidechaincompress=threshold=0.02:ratio=8[duck];[duck][voice]amix=inputs=2:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
      "-map","[v]","-map","[a]","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-movflags","+faststart","-t",f"{cursor:.3f}",out/"news.mp4"])
    make_thumbnail(region,rendered[0],out/"thumbnail.png")
    result=inspect(out/"news.mp4",out/"captions.srt",out/"thumbnail.png")
    if not result["pass"]:
        from quality import repair
        result=repair(out/"news.mp4",out/"captions.srt")
        result["repair_attempted"]=True
        result=inspect(out/"news.mp4",out/"captions.srt",out/"thumbnail.png")
    result["voice_engines"]=sorted(set(voice_modes))
    (out/"quality-report.json").write_text(json.dumps(result,indent=2))
    if not result["pass"]:raise RuntimeError("Video QC failed: "+str(result["issues"]))
    from newsroom import metadata
    meta=metadata(region,rendered,hook)
    if credits:meta["description"]+="\n\nIllustrations: "+"; ".join(f"{c['author']} / {c['license']} / {c['page']}" for c in credits)
    (out/"metadata.json").write_text(json.dumps(meta,indent=2))
    (out/"credits.json").write_text(json.dumps(credits,indent=2))
    (out/"voice-report.json").write_text(json.dumps({"engines":voice_modes},indent=2))


    return rendered
