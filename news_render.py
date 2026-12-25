"""Motion-graphic vertical newsroom renderer with neural voice and timed captions."""
import json,subprocess,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from scripts.render_news_preview import make_music
from voice import synthesize
from quality import inspect

W,H=1080,1920
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def run(args): subprocess.run([str(x) for x in args],check=True)
def wrap(draw,text,font,width):
    lines=[]
    for word in text.split():
        if lines and draw.textlength(lines[-1]+" "+word,font=font)<=width: lines[-1]+=" "+word
        else: lines.append(word)
    return lines

def category(title):
    t=title.lower()
    for words,label in [(("election","minister","government","parliament","court"),"POLICY & GOVERNMENT"),
      (("war","strike","army","ceasefire","military"),"WORLD AFFAIRS"),
      (("storm","flood","earthquake","climate","fire"),"WEATHER & CLIMATE"),
      (("health","hospital","cancer","medical"),"HEALTH"),
      (("business","economy","budget","bank","market"),"BUSINESS & ECONOMY"),
      (("technology","ai ","data","space","science"),"SCIENCE & TECHNOLOGY")]:
        if any(w in t for w in words): return label
    return "LATEST DEVELOPMENTS"

def card(region,story,index,total,target,photo=None,hook=False):
    im=Image.new("RGB",(W,H),"#071321");d=ImageDraw.Draw(im)
    accent="#ffbd45" if region=="india" else "#43d9e8"
    f=lambda n,regular=False:ImageFont.truetype(REG if regular else BOLD,n)
    # Layered editorial grid and subtle data-line pattern, all original vector artwork.
    d.rectangle((0,0,W,16),fill=accent);d.rectangle((0,174,W,178),fill=accent)
    for x in range(40,1080,120): d.line((x,210,x,1770),fill="#10243a",width=1)
    for y in range(250,1800,120): d.line((35,y,1045,y),fill="#10243a",width=1)
    d.text((64,58),"NEWS DESK  /  "+region.upper(),font=f(34),fill=accent)
    d.text((64,205),("TODAY'S TOP STORY" if hook else category(story["title"])),font=f(28),fill=accent)
    d.text((64,260),f"STORY {index:02d}  /  {total:02d}",font=f(24),fill="#9bb0c6")
    max_width=920
    if photo:
        from PIL import ImageOps
        with Image.open(photo) as src: pic=ImageOps.fit(src.convert("RGB"),(920,480))
        im.paste(pic,(80,330));d.rectangle((80,330,1000,810),outline=accent,width=3);y=870;size=43
    else:
        from visuals import draw_category
        draw_category(d,category(story["title"]),850,700,accent)
        y=390;size=62;max_width=650
    lines=[]
    while size>=34:
        ff=f(size);lines=wrap(d,story["title"],ff,max_width)
        if len(lines)*int(size*1.24)<=560:break
        size-=3
    ff=f(size)
    for line in lines:
        d.text((72,y),line,font=ff,fill="white",stroke_width=1,stroke_fill="#071321");y+=int(size*1.24)
    d.rounded_rectangle((64,1250,1016,1490),radius=24,fill="#10243a",outline="#29445d",width=2)
    d.text((94,1280),"SOURCE",font=f(23),fill=accent)
    source=story["source"].removeprefix("www.")
    d.text((94,1330),source[:48],font=f(34),fill="white")
    count=story.get("corroboration_count",1)
    label=f"{count} independent source(s) in feed" if count>1 else "Single-source report"
    d.text((94,1400),label,font=f(25,True),fill="#b8c8d9")
    d.rectangle((64,1580,1016,1588),fill="#29445d")
    d.rectangle((64,1580,64+int(952*index/max(1,total)),1588),fill=accent)
    d.text((64,1660),"READ THE SOURCES  •  CONTEXT BEFORE CONCLUSIONS",font=f(21),fill="#9bb0c6")
    im.save(target)

def stamp(t):
    ms=round(t*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def render(region,stories,out,hook):
    out=Path(out).resolve();work=out/"work";work.mkdir(exist_ok=True)
    segments=[];captions=[];cursor=0;credits=[];voice_modes=[]
    # Short opening line gives the video a deliberate editorial entry.
    intro=hook
    intro_wav=work/"intro.wav";voice_modes.append(synthesize(intro,intro_wav,region))
    with wave.open(str(intro_wav)) as f:intro_d=f.getnframes()/f.getframerate()
    intro_img=work/"intro.png"
    card(region,stories[0],1,len(stories),intro_img,hook=True)
    segments.append((intro_img,intro_wav,intro_d+0.25))
    captions.append(f"1\n{stamp(0)} --> {stamp(intro_d)}\n{intro}\n");cursor=intro_d+0.25
    rendered=[]
    for i,s in enumerate(stories,1):
        wav=work/f"voice{i}.wav";voice_modes.append(synthesize(s["narration"],wav,region))
        with wave.open(str(wav)) as f:duration=f.getnframes()/f.getframerate()
        if cursor+duration+0.35>175:break
        img=work/f"card{i}.png"
        from news_media import illustration
        photo=work/f"photo{i}.jpg";credit=None
        if __import__("os").getenv("NEWS_DISABLE_IMAGES")!="1":credit=illustration(s["title"],photo)
        if credit:credits.append(credit)
        card(region,s,i,len(stories),img,photo if credit else None)
        words=s["narration"].split();chunks=[" ".join(words[j:j+7]) for j in range(0,len(words),7)];t=cursor
        for chunk in chunks:
            end=t+duration*len(chunk.split())/len(words)
            captions.append(f"{len(captions)+1}\n{stamp(t)} --> {stamp(end)}\n{chunk}\n");t=end
        segments.append((img,wav,duration+0.35));cursor+=duration+0.35;rendered.append(s)
    if not rendered:raise RuntimeError("No story fits the 3-minute duration budget")
    (out/"captions.srt").write_text("\n".join(captions),encoding="utf-8")
    for i,(img,wav,dur) in enumerate(segments):
        run(["ffmpeg","-loglevel","error","-y","-loop","1","-i",img,"-i",wav,
          "-vf","scale=1200:2134,zoompan=z='min(zoom+0.00025,1.06)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24,format=yuv420p",
          "-af","apad","-t",f"{dur:.3f}","-c:v","libx264","-preset","veryfast","-crf","21","-c:a","aac","-ar","48000",work/f"seg{i}.mp4"])
    listing=work/"concat.txt";listing.write_text("".join(f"file 'seg{i}.mp4'\n" for i in range(len(segments))))
    music=work/"bed.wav";make_music(music,cursor)
    sub=str(out/"captions.srt").replace("\\","/").replace(":","\\:")
    vf=f"subtitles='{sub}':force_style='FontName=DejaVu Sans,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101824,BorderStyle=3,BackColour=&H90081018,Alignment=2,MarginV=180'"
    run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i",listing,"-i",music,
      "-filter_complex",f"[0:v]{vf}[v];[0:a]asplit=2[sc][voice];[1:a]volume=0.22[bed];[bed][sc]sidechaincompress=threshold=0.02:ratio=8[duck];[duck][voice]amix=inputs=2:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
      "-map","[v]","-map","[a]","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-movflags","+faststart","-t",f"{cursor:.3f}",out/"news.mp4"])
    result=inspect(out/"news.mp4",out/"captions.srt")
    if not result["pass"]:
        from quality import repair
        result=repair(out/"news.mp4",out/"captions.srt")
        result["repair_attempted"]=True
    result["voice_engines"]=sorted(set(voice_modes))
    (out/"quality-report.json").write_text(json.dumps(result,indent=2))
    if not result["pass"]:raise RuntimeError("Video QC failed: "+str(result["issues"]))
    from newsroom import metadata
    meta=metadata(region,rendered,hook)
    if credits:meta["description"]+="\n\nIllustrations: "+"; ".join(f"{c['author']} / {c['license']} / {c['page']}" for c in credits)
    (out/"metadata.json").write_text(json.dumps(meta,indent=2))
    (out/"credits.json").write_text(json.dumps(credits,indent=2))
    (out/"voice-report.json").write_text(json.dumps({"engines":voice_modes},indent=2))
    card(region,rendered[0],1,len(rendered),out/"thumbnail.png",hook=True)
