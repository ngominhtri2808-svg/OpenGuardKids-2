
from pathlib import Path
import json, math, sys, os
from PIL import Image, ImageDraw, ImageFont
def render(path):
    spec=json.loads(path.read_text(encoding='utf-8'))
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    def font(n,bold=False):
        return ImageFont.truetype(str(fonts/('timesbd.ttf' if bold else 'times.ttf')),n)
    im=Image.new('RGB',(1500,spec['height']),'white')
    d=ImageDraw.Draw(im)
    navy='#20354E'
    def text(x,y,t,n=37,b=False,a='mm'):
        d.multiline_text((x,y),t,font=font(n,b),fill=navy,anchor=a,align='center',spacing=7)
    def arrow(points,dashed=False):
        for start,end in zip(points,points[1:]):
            x,y=start; xx,yy=end
            if dashed:
                length=math.dist(start,end)
                for i in range(0,int(length),22):
                    j=min(i+13,length)
                    d.line((x+(xx-x)*i/length,y+(yy-y)*i/length,x+(xx-x)*j/length,y+(yy-y)*j/length),fill='#5C7086',width=4)
            else: d.line((x,y,xx,yy),fill='#5C7086',width=4)
        x,y=points[-2]; xx,yy=points[-1]
        a=math.atan2(yy-y,xx-x)
        d.polygon([(xx,yy),(xx-20*math.cos(a-.48),yy-20*math.sin(a-.48)),(xx-20*math.cos(a+.48),yy-20*math.sin(a+.48))],fill='#5C7086')
    def block(x,y,w,h,label):
        d.rounded_rectangle((x,y,x+w,y+h),radius=12,fill='#EDF3F8',outline='#4F6883',width=3)
        text(x+w/2,y+h/2,label,36,True)
    if spec['kind']=='sequence':
        actors=spec['actors']
        xs=[170,750,1330] if len(actors)==3 else [145,545,955,1355]
        for x,a in zip(xs,actors):
            block(x-129,18,258,101,a)
            d.line((x,119,x,spec['height']-25),fill='#9AA9B7',width=3)
        for i,(a,b,label,dash) in enumerate(spec['steps']):
            y=170+78*i
            arrow([(xs[a],y),(xs[b],y)],dash)
            text((xs[a]+xs[b])/2,y-29,label,31)
    else:
        for points,*label in spec['edges']:
            arrow(points)
            if label:
                x,y,t=label[0]
                text(x,y,t,29)
        for b in spec['boxes']: block(*b)
    im.save(path.with_suffix('.png'),dpi=(240,240))
if __name__=='__main__':
    for arg in sys.argv[1:]: render(Path(arg))
