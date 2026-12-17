from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SIZE = 512
out = Image.new("RGB", (SIZE, SIZE), "#09111f")
px = out.load()
stops = [(0,(17,21,49)),(0.42,(83,43,91)),(0.72,(221,105,105)),(1,(10,25,38))]
for y in range(SIZE):
    t=y/(SIZE-1)
    for i in range(len(stops)-1):
        if stops[i][0] <= t <= stops[i+1][0]:
            t0,c0=stops[i]; t1,c1=stops[i+1]
            f=(t-t0)/(t1-t0)
            color=tuple(int(c0[k]*(1-f)+c1[k]*f) for k in range(3))
            break
    for x in range(SIZE):
        px[x,y]=color

draw=ImageDraw.Draw(out)
draw.ellipse((285,90,470,275),fill="#ffca83")
buildings=[(0,250,78,425),(65,215,142,438),(130,270,205,430),(190,190,270,448),(255,250,326,432),(320,210,390,445),(382,260,450,430),(440,235,512,445)]
for x1,y1,x2,y2 in buildings:
    draw.rounded_rectangle((x1,y1,x2,y2),radius=7,fill="#142237")
    for yy in range(y1+25,y2-10,38):
        for xx in range(x1+14,x2-8,27):
            draw.rectangle((xx,yy,xx+5,yy+8),fill="#ffbd79")
draw.line((74,420,120,135),fill="#17212c",width=15)
for ex,ey in [(5,65),(35,18),(90,10),(145,30),(165,75),(125,95),(65,100)]:
    draw.line((120,140,120+ex,140-ey),fill="#143b36",width=13)
draw.ellipse((205,195,278,268),fill="#111725")
draw.ellipse((300,215,367,282),fill="#111725")
draw.rounded_rectangle((190,260,290,385),radius=28,fill="#101827")
draw.rounded_rectangle((290,270,382,385),radius=27,fill="#101827")
draw.line((207,268,188,345),fill="#e08a92",width=5)
draw.line((356,278,375,345),fill="#79e4df",width=5)
draw.polygon([(45,375),(105,335),(210,322),(265,352),(440,352),(482,382),(470,420),(54,420)],fill="#101a2b",outline="#caff78")
draw.polygon([(147,340),(212,332),(252,352),(128,352)],fill="#70a9b2")
draw.polygon([(260,352),(300,337),(360,340),(392,352)],fill="#70a9b2")
draw.ellipse((105,395,178,468),fill="#050911",outline="#caff78",width=7)
draw.ellipse((355,395,428,468),fill="#050911",outline="#caff78",width=7)
draw.ellipse((126,416,157,447),fill="#8da1b2")
draw.ellipse((376,416,407,447),fill="#8da1b2")
draw.rounded_rectangle((9,9,503,503),radius=76,outline="#caff78",width=8)
try:
    font=ImageFont.truetype("arialbd.ttf",48)
except OSError:
    font=ImageFont.load_default()
draw.rounded_rectangle((374,30,478,100),radius=18,fill="#0a1421",outline="#caff78",width=3)
draw.text((393,39),"GU",font=font,fill="#d6ff8b")
out=out.filter(ImageFilter.UnsharpMask(radius=1.4,percent=130,threshold=3))
assets=Path("assets")
assets.mkdir(parents=True,exist_ok=True)
out.save(assets/"GtaUmerla.png",optimize=True)
out.save(assets/"GtaUmerla.ico",format="ICO",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print("Generated assets/GtaUmerla.ico and assets/GtaUmerla.png")
