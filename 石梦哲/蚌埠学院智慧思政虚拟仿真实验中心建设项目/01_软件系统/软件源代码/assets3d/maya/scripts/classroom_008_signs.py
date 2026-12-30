"""Render the classroom nameplates from Chinese labels with Pillow."""

import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont


if __name__=="__main__":
    target = Path(sys.argv[1])
    for key,title in json.loads(sys.argv[2]):
        image=Image.new("RGB",(1440,220),"#152737")
        draw=ImageDraw.Draw(image)
        draw.rectangle((17,17,1423,203),outline="#7597a8",width=3)
        font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",114 if key=="entry" else 94)
        draw.text((720,108),"沉浸式思政课堂" if key=="entry" else title,anchor="mm",font=font,fill="#f0eee3")
        image.save(target/f"lh-sign-c8-{key}.png")
