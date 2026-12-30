"""Create local Chinese signage textures for the formal teaching wings."""

import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

if __name__=="__main__":
    target,scene,values=sys.argv[1:]
    for key,title in json.loads(values):
        image=Image.new("RGB",(1440,240),{"002":"#352524","003":"#47272b","004":"#183340","005":"#153144","006":"#463128","007":"#1c304a"}[scene])
        draw=ImageDraw.Draw(image)
        draw.rectangle((14,14,1426,226),outline="#b5935d",width=4)
        font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",112 if key=="entry" else 92)
        draw.text((720,118),title,font=font,fill="#f4e8d5",anchor="mm")
        image.save(Path(target)/f"lh-sign-{scene}-{key}.png")
