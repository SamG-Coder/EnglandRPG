"""Plot actual native crops, signed-error change and reference residuals."""
import argparse
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from films import OUT, report, require, display, ground_truth, png
from size_score import geometry
from base_check import verify,LABELS
from edge_build import LABEL


def plate(first,third):
    folders=[OUT/f"{m}-size2160" for m in (first,third)]
    ref,run=map(report,folders)
    verify(run,ref,LABEL)
    require(ref["reconstruction"]==LABELS[0] and ref["render_size"]==[2560,1440],"expected Quality at 4K")
    roi,mask=geometry(ref)
    w,h=418,364
    top,gap,row=102,14,518
    width=w*3+gap*4
    img=Image.new("RGB",(width,top+2*row+18),"#111a24")
    d=ImageDraw.Draw(img)
    bold=ImageFont.truetype("segoeuib.ttf",24)
    regular=ImageFont.truetype("segoeui.ttf",17)
    label=ImageFont.truetype("segoeuib.ttf",18)
    d.text((gap,7),"Moving edges at 3840 × 2160",font=bold,fill="#f7fbff")
    d.text((gap,41),"One image pixel per output pixel. The lower strips show absolute RGB error amplified 5× at the rim and handle.",font=regular,fill="#bacadb")
    for j,title in enumerate(["DLSS 4.5 Quality","Orthographic · one pass","Independent reference · 256 spp"]):
        d.text((gap+j*(gap+w),73),title,font=label,fill=["#d5e6f7","#72dfc3","#f1dfad"][j])
    for n,k in enumerate((198,234)):
        yy,xx=np.nonzero(mask[k])
        x=roi[1].start+int((xx.min()+xx.max())*.5)-w//2
        y=roi[0].start+int((yy.min()+yy.max())*.5)-h//2
        cut=np.s_[y:y+h,x:x+w]
        truth,_=ground_truth(ref,"size2160",k,"native")
        goal=display(truth[cut],np.exp2(np.float32(ref["exposure"])))
        del truth
        for j,v in enumerate([*folders,None]):
            x1=gap+j*(gap+w)
            y1=top+n*row
            data=goal if v is None else png(v/f"{k:05}.png")[cut]
            img.paste(Image.fromarray(np.rint(data).clip(0,255).astype("u1")),(x1,y1))
            if v is None:
                d.rectangle((x1,y1+h+5,x1+w-1,y1+h+116),fill="#182a39")
                d.text((x1+13,y1+h+16),f"Frame {k}   /   "+("outbound" if n==0 else "return"),font=label,fill="#f7fbff")
                d.text((x1+13,y1+h+48),f"Top left ({x}, {y})    ·    {w} × {h} crop",font=regular,fill="#c0d6e6")
                d.text((x1+13,y1+h+76),"Residual strip spans crop rows 27–138",font=regular,fill="#c0d6e6")
                continue
            error=np.abs(data-goal)
            strip=(error[27:139]*5).clip(0,255).astype("u1")
            img.paste(Image.fromarray(strip),(x1,y1+h+5))
            d.text((x1,y1+h+120),f"Crop MAE   {error.mean():.3f}   /   255",font=regular,fill="#d1e1ed")
    img.save(OUT/f"{third}-4k-compare.png")
    with Image.open(folders[1]/"00198.png") as im:
        im.convert("RGB").resize((1280,720),Image.Resampling.LANCZOS).save(OUT/f"{third}-4k-overview.png")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--first",default="final1")
    p.add_argument("--third",default="final3")
    a=p.parse_args()
    plate(a.first,a.third)
