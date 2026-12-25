"""Original vector illustrations for news topics when licensed photography is unavailable."""
def draw_category(draw,label,cx,cy,color):
    navy="#18334b";pale="#dce8f3"
    if label=="WEATHER & CLIMATE":
        for x,y,r in [(cx-55,cy,55),(cx,cy-35,72),(cx+65,cy,50)]:
            draw.ellipse((x-r,y-r,x+r,y+r),fill=navy,outline=color,width=7)
        draw.rounded_rectangle((cx-120,cy,cx+120,cy+70),radius=35,fill=navy,outline=color,width=7)
        for x in (cx-55,cx,cx+55):draw.line((x,cy+95,x-25,cy+145),fill=color,width=9)
    elif label=="HEALTH":
        draw.rounded_rectangle((cx-125,cy-125,cx+125,cy+125),radius=30,fill=navy,outline=color,width=7)
        draw.rectangle((cx-28,cy-90,cx+28,cy+90),fill=color);draw.rectangle((cx-90,cy-28,cx+90,cy+28),fill=color)
    elif label=="BUSINESS & ECONOMY":
        for i,h in enumerate((100,160,230,135)):
            x=cx-145+i*80;draw.rounded_rectangle((x,cy+120-h,x+48,cy+120),radius=8,fill=color)
        draw.line((cx-165,cy+135,cx+175,cy+135),fill=pale,width=5)
    elif label=="POLICY & GOVERNMENT":
        draw.polygon([(cx-150,cy-60),(cx,cy-150),(cx+150,cy-60)],fill=color)
        for x in (cx-110,cx-38,cx+38,cx+110):draw.rectangle((x-15,cy-45,x+15,cy+100),fill=pale)
        draw.rectangle((cx-165,cy+100,cx+165,cy+130),fill=color)
    elif label=="WORLD AFFAIRS":
        draw.ellipse((cx-145,cy-145,cx+145,cy+145),outline=color,width=10)
        draw.ellipse((cx-65,cy-145,cx+65,cy+145),outline=pale,width=6)
        draw.arc((cx-145,cy-80,cx+145,cy+80),0,180,fill=pale,width=6)
        draw.arc((cx-145,cy-80,cx+145,cy+80),180,360,fill=pale,width=6)
        draw.line((cx-135,cy,cx+135,cy),fill=pale,width=6)
    elif label=="SCIENCE & TECHNOLOGY":
        nodes=[(-105,-80),(100,-95),(-80,100),(120,95),(0,0)]
        for x,y in nodes:draw.line((cx,cy,cx+x,cy+y),fill=pale,width=8)
        for x,y in nodes:draw.ellipse((cx+x-25,cy+y-25,cx+x+25,cy+y+25),fill=color)
    else:
        draw.rounded_rectangle((cx-125,cy-145,cx+125,cy+145),radius=22,fill=navy,outline=color,width=7)
        for y in (cy-80,cy-20,cy+40,cy+100):draw.rounded_rectangle((cx-80,y,cx+80,y+12),radius=5,fill=pale)
