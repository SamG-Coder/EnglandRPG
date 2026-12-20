"""Render orthographic motion comparisons and current-reference residuals."""
import sys
import numpy as np
from PIL import Image,ImageFont,ImageDraw
from films import OUT, display,ground_truth,png,report,Y
from score_focus import alpha

def plate(series,case="focus"):
    r=report(OUT/("ortho-focus" if case=="focus" else f"second-{case}"))
    keys=dict(focus=[198,234],check=[86,89],thorn=[55,202],oak=[161,175],glass=[21,25])
    labels={"speed1":"DLSS 4.5 Quality","speed0":"Original one pass","fused3":"Original one pass",
            "second":"DLSS 4.5 Quality","edge":"Orthographic edges","final3":"Orthographic edges"}
    zoom=2
    w,h=198,164
    stride=w*zoom+8
    step=h*zoom+144
    img=Image.new("RGB",((len(series)+1)*stride+4,36+step*2),"#101923")
    draw=ImageDraw.Draw(img)
    font=ImageFont.truetype("segoeui.ttf",18)
    tiny=ImageFont.truetype("segoeui.ttf",15)
    for n,k in enumerate(keys[case]):
        goal=display(ground_truth(r,case,k,"first")[0],r["frames"][k]["multiplier"])
        if case=="focus":
            mask=alpha(OUT/"ortho-focus",k,"parallel")>0
            x,y=[int(v.mean()) for v in np.nonzero(mask)[::-1]]
        else:
            x,y=dict(check=(402,358),thorn=(130,204),oak=(1346,90),glass=(355,221))[case]
        crop=np.s_[y-h//2:y+h//2,x-w//2:x+w//2]
        for j,v in enumerate(["ref"]+series):
            data=goal if not j else png(OUT/f"{v}-{case}/{k:05}.png")
            x0=4+stride*j
            y0=36+n*step
            if not n: draw.text((x0+6,4),"Reference" if not j else labels.get(v,v),font=font,fill="#f3f6f9")
            a=data[crop]
            tile=Image.fromarray(a.round().astype("u1")).resize((w*zoom,h*zoom),Image.Resampling.NEAREST)
            img.paste(tile,(x0,y0))
            e=a-goal[crop]
            residual=np.clip(np.abs(e)*5,0,255).astype("u1")
            band=Image.fromarray(residual[32:86]).resize((w*zoom,108),Image.Resampling.NEAREST)
            img.paste(band,(x0,y0+h*zoom+2))
            caption=f"Frame {k}   /   2×   /   absolute error below crop ×5" if not j else f"Crop MAE    {np.abs(e).mean():.3f}"
            draw.text((x0+5,y0+h*zoom+112),caption,font=tiny,fill="#afc8de")
    img.save(OUT/f"{series[-1]}-{case}-crop.png")


if __name__=="__main__":
    plate(sys.argv[2:],sys.argv[1])
