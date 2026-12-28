"""An offline portrait type animation for short scripts without supplied pictures."""
import os, subprocess, math, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from picture import ff

def render(lines, borders, dest):
    face=next((str(p) for p in [os.getenv('MULIGHT_FONT',''),'C:/Windows/Fonts/msyhbd.ttc',
        '/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'] if Path(p).is_file()),None)
    if not face: raise ValueError('请用 MULIGHT_FONT 指定中文字体路径')
    def font(size):return ImageFont.truetype(face,size)
    w,h=720,1280
    y,x=np.mgrid[0:h,0:w].astype('f4')
    noise=np.random.default_rng(27).normal(0,1.25,(h,w,1))
    palette=[('#d5ff66',(18,55,41)),('#71e6ff',(12,45,97)),('#ffb187',(81,29,37))]
    with subprocess.Popen(ff('-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{w}x{h}',
        '-framerate',30,'-i','pipe:0','-an','-vf','scale=1080:1920:flags=lanczos','-pix_fmt','yuv420p',
        '-c:v','libx264','-preset','veryfast','-crf',16,'-threads',6,'-movflags','+faststart',dest),stdin=subprocess.PIPE) as enc:
        for j,line in enumerate(lines):
            accent,col=palette[j%3]
            gl=np.exp(-((x-(570 if j%2==0 else 150))**2+(y-790)**2)/210000)
            bg=Image.fromarray(np.clip(noise+[9,12,18]+gl[:,:,None]*col,0,255).astype('uint8'))
            d=ImageDraw.Draw(bg)
            d.text((61,104),f'{j+1:02}   /   {len(lines):02}',font=font(24),fill=accent)
            d.line((60,159,660,159),fill='#39454e',width=2)
            # Keep numeric amounts and English words together whenever possible.
            for size in range(104,25,-3):
                f=font(size)
                rows=['']
                for token in re.findall(r'[A-Za-z0-9$%.￥,+/-]+|.',line):
                    if f.getlength(rows[-1]+token)>574 and rows[-1] and token not in '，。？！：、':
                        rows.append('')
                    rows[-1]+=token
                if len(rows)*(size+20)<560 and max(map(f.getlength,rows))<610:break
            if max(map(f.getlength,rows))>610 or len(rows)>12:raise ValueError('单句过长，请分行或改用独立画面')
            layers=[]
            for k,row in enumerate(rows):
                layer=Image.new('RGBA',(640,size+42))
                ImageDraw.Draw(layer).text((4,0),row,font=f,fill=accent if re.search(r'\d',row) or k==len(rows)-1 else '#f6f8fb')
                layers.append(layer)
            start,end=borders[j:j+2]
            for frame in range(start,end):
                t=(frame-start)/max(1,end-start-1)
                image=bg.copy()
                d=ImageDraw.Draw(image,'RGBA')
                u=frame/30
                for i in range(14):
                    cx=517+int(56*math.sin(u*.73+i*.054))
                    cy=938+int(99*math.cos(u*.84+i*.082))
                    rx=155+i*13
                    ry=60+i*13
                    d.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),outline=accent+'24',width=2)
                for k,layer in enumerate(layers):
                    q=min(1,max(0,t*(5+.24*len(rows))-.18*k))
                    shift=round((1-q)**3*75)
                    py=round(578-len(rows)*(size+20)/2+k*(size+20))
                    image.paste(layer,(55+(shift if j%2 else 0),py+(0 if j%2 else shift)),layer)
                d.line((60,1110,660,1110),fill='#36464d',width=4)
                d.line((60,1110,60+600*(frame+1)/borders[-1],1110),fill=accent,width=5)
                enc.stdin.write(image.tobytes())
        enc.stdin.close()
        if enc.wait():raise RuntimeError('动效画面编码失败')

