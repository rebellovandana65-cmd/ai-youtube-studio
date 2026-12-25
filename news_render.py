"""Original motion-graphic news cards, synchronized narration and MP4 export."""
import json, math, subprocess, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from scripts.render_news_preview import make_music

W,H=1080,1920
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def run(args):
    subprocess.run([str(x) for x in args],check=True)

def wrap(draw, text, font, width):
    lines=[]
    for word in text.split():
        if lines and draw.textlength(lines[-1]+" "+word,font=font)<=width:
            lines[-1]+=" "+word
        else:
            lines.append(word)
    return lines

def card(region, story, index, total, target, photo=None):
    im=Image.new("RGB",(W,H),"#091526")
    d=ImageDraw.Draw(im)
    accent="#ffbb32" if region=="india" else "#42d6e8"
    d.rectangle((0,0,W,18),fill=accent)
    d.rectangle((0,180,W,184),fill=accent)
    d.rectangle((56,245,1024,1100),fill="#142941")
    # Original editorial graphics; no unlicensed or misleading stock imagery.
    for i in range(7):
        x=70+i*145
        d.line((x,1030,x+95,930),fill="#25435d",width=4)
    def font(n,regular=False):
        return ImageFont.truetype(REG if regular else FONT,n)
    d.text((64,65),"NEWS DESK  /  "+region.upper(),font=font(36),fill=accent)
    d.text((64,260),f"STORY {index:02d} / {total:02d}",font=font(30),fill=accent)
    title=story["title"]
    size=70
    while size>32:
        f=font(size)
        lines=wrap(d,title,f,880)
        if len(lines)*int(size*1.25)<650: break
        size-=4
    if photo:
        from PIL import ImageOps
        with Image.open(photo) as src:
            pic=ImageOps.fit(src.convert("RGB"),(920,500))
        im.paste(pic,(80,320))
        d.text((85,830),"ILLUSTRATION / COMMONS",font=font(23),fill=accent)
        size=40; f=font(size); lines=wrap(d,title,f,900); y=885
    else:
        y=350
    for line in lines:
        d.text((90,y),line,font=f,fill="white")
        y+=int(size*1.25)
    d.text((65,1180),"SOURCE",font=font(26),fill=accent)
    for i,line in enumerate(wrap(d,story["source"],font(36,True),940)[:2]):
        d.text((65,1230+i*48),line,font=font(36,True),fill="white")
    d.text((65,1390),"Source links in description",font=font(28,True),fill="#b8c8d9")
    d.rectangle((65,1530,1015,1538),fill="#30445a")
    d.rectangle((65,1530,65+int(950*index/total),1538),fill=accent)
    im.save(target)

def stamp(t):
    ms=round(t*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def render(region, stories, out):
    out=Path(out).resolve()
    work=out/"work"; work.mkdir(exist_ok=True)
    segments=[]; captions=[]; cursor=0; credits=[]
    for i,s in enumerate(stories,1):
        wav=work/f"voice{i}.wav"
        run(["espeak-ng","-v","en-us","-s","155","-w",wav,s["narration"]])
        with wave.open(str(wav)) as w:
            duration=w.getnframes()/w.getframerate()
        if cursor+duration+0.4>175:
            break
        img=work/f"card{i}.png"
        from news_media import illustration
        photo=work/f"photo{i}.jpg"
        credit=illustration(s["title"],photo)
        if credit: credits.append(credit)
        card(region,s,i,len(stories),img,photo if credit else None)
        # Captions split into short phrases, timed proportionally to speech.
        words=s["narration"].split()
        chunks=[" ".join(words[j:j+7]) for j in range(0,len(words),7)]
        t=cursor
        for chunk in chunks:
            end=t+duration*len(chunk.split())/len(words)
            captions.append(f"{len(captions)+1}\n{stamp(t)} --> {stamp(end)}\n{chunk}\n")
            t=end
        segments.append((img,wav,duration+0.4)); cursor+=duration+0.4
    if not segments: raise RuntimeError("No story fits duration budget")
    (out/"captions.srt").write_text("\n".join(captions))
    # Render individual segments; concat with a short fade and a consistent encoding.
    for i,(img,wav,dur) in enumerate(segments):
        run(["ffmpeg","-loglevel","error","-y","-loop","1","-i",img,"-i",wav,
             "-vf","scale=1200:2134,zoompan=z='min(zoom+0.00025,1.06)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24,format=yuv420p",
             "-af","apad","-t",f"{dur:.3f}","-c:v","libx264","-preset","ultrafast","-crf","23","-c:a","aac","-ar","48000",work/f"seg{i}.mp4"])
    listing=work/"concat.txt"
    listing.write_text("".join(f"file 'seg{i}.mp4'\n" for i in range(len(segments))))
    music=work/"bed.wav"; make_music(music,cursor)
    # Burn captions and duck original music under narration.
    sub=str(out/"captions.srt").replace("\\","/").replace(":","\\:")
    vf=f"subtitles='{sub}':force_style='FontName=DejaVu Sans,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101824,BorderStyle=3,BackColour=&H90081018,Alignment=2,MarginV=180'"
    run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i",listing,"-i",music,
         "-filter_complex",f"[0:v]{vf}[v];[0:a]asplit=2[sc][voice];[1:a]volume=0.25[bed];[bed][sc]sidechaincompress=threshold=0.02:ratio=8[duck];[duck][voice]amix=inputs=2:duration=first,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
         "-map","[v]","-map","[a]","-c:v","libx264","-preset","ultrafast","-crf","23","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-movflags","+faststart","-t",f"{cursor:.3f}",out/"news.mp4"])
    info=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"news.mp4")],text=True)
    data=json.loads(info); streams=data["streams"]
    video=next(s for s in streams if s["codec_type"]=="video")
    if (video["width"],video["height"])!=(W,H) or not any(s["codec_type"]=="audio" for s in streams) or float(data["format"]["duration"])>=180:
        raise RuntimeError("Video quality gate failed")
    (out/"probe.json").write_text(info)
    # Only include stories actually rendered in published metadata.
    from newsroom import metadata
    meta=metadata(region,stories[:len(segments)])
    if credits:
        meta["description"]+="\n\nIllustrations: "+"; ".join(f"{c['author']} / {c['license']} / {c['page']}" for c in credits)
    (out/"metadata.json").write_text(json.dumps(meta,indent=2))
    (out/"credits.json").write_text(json.dumps(credits,indent=2))
    card(region,stories[0],1,len(segments),out/"thumbnail.png")
