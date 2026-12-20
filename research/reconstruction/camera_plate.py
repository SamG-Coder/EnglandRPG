"""Native crops and scientific error plots. No resizing, sharpening or correction."""
import argparse
from PIL import Image, ImageDraw, ImageFont
from camera_score import validate
from camera_masks import GEOM, TRACK, identity, directory
from films import OUT, report, ground_truth, display, png, require, Y
from camera_plan import spec
import numpy as np


def film(r,case,k):
    raw,links=ground_truth(r,case,k,"native")
    return display(raw,np.exp2(np.float32(r["exposure"])))


def errors(case,r,k,rgb,prev,goal,old):
    # Display the measured reprojection residual only on valid geometric edges.
    with np.load(directory(case)/f"{k}.npz") as cache:
        require(cache["id"].item()==identity(r,case,k),"stale visibility")
        flags=cache["flags"]
        valid=(flags&TRACK)!=0
        edge=(flags[valid]&GEOM)!=0
        addr=cache["addr"][edge]
        weights=cache["weights"][edge].astype("f4")
        idx=cache["indices"][valid][edge]
    w=r["width"]
    residual=((prev-old)@Y).ravel()
    warped=sum(residual[addr+offset]*weights[:,i] for i,offset in enumerate((0,1,w,w+1)))
    e=np.zeros((r["height"],w),"f4")
    e.ravel()[idx]=abs(((rgb-goal)@Y).ravel()[idx]-warped)
    return np.clip(np.stack([e*15.,e*9.,e*4.],axis=-1),0,255).astype("u1")


def chart(case,methods,k,labels,base,output,tracking=False):
    require(any(k in seq[1:] for seq in spec(case).values()),"use a retained adjacent pair")
    folder=OUT/f"{base}-{case.replace('Tune','Move')}"
    r=report(folder)
    goal=film(r,case,k)
    frames=[]
    for method in methods:
        path,_=validate(case,method,folder)
        frames.append(png(path/f"{k:05}.png"))
    if tracking:
        old=film(r,case,k-1)
        frames=[errors(case,r,k,rgb,png(validate(case,method,folder)[0]/f"{k-1:05}.png"),goal,old)
                for rgb,method in zip(frames,methods)]
    frames.append(np.rint(goal).clip(0,255).astype("u1"))
    labels=labels+["256 spp reference"]
    require(len(frames)==len(labels),"missing label")
    W,H=352,208
    pad,head,gap=18,86,5
    board=Image.new("RGB",(2*pad+(W+gap)*len(frames)-gap,head+(H+gap)*3+36),"#111920")
    draw=ImageDraw.Draw(board)
    def label(x,y,msg,size,colour="#dfedee",bold=False):
        draw.text((x,y),msg,fill=colour,font=ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf",size))
    name=next(g for g,keys in spec(case).items() if k in keys)
    title="Tracked edge error" if tracking else "Camera motion"
    label(pad,10,f"{title}    /    {name.capitalize()}    /    {r['width']} × {r['height']}    /    Frame {k}",22,bold=True)
    for col,(pixels,text) in enumerate(zip(frames,labels)):
        x=pad+col*(W+gap)
        label(x,52,text,18,"#a3e3ce" if col!=len(frames)-1 else "#efd6a6",True)
        for row,(cx,cy) in enumerate([(920,245),(445,421),(219,548)]):
            a=int(cx*r["width"]/1600)-W//2
            b=int(cy*r["height"]/900)-H//2
            board.paste(Image.fromarray(pixels[b:b+H,a:a+W]),(x,head+row*(H+gap)))
    note=("Brighter pixels show larger changes in luma error on visible geometry. The last column is the reference image." if tracking
          else "Native pixels. Same camera, input film size, sampling budget and exposure in each live mode.")
    label(pad,board.height-30,note,15,"#abc1d0")
    board.save(OUT/f"{output}.png")
    print(OUT/f"{output}.png")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("case")
    p.add_argument("frame",type=int)
    p.add_argument("series",nargs="+",help="method=caption")
    p.add_argument("--output",required=True)
    p.add_argument("--base",default="stock1")
    p.add_argument("--tracking",action="store_true")
    a=p.parse_args()
    require(a.output.replace("-","").isalnum(),"invalid file label")
    m,text=zip(*(s.split("=",1) for s in a.series))
    chart(a.case,m,a.frame,list(text),a.base,a.output,a.tracking)