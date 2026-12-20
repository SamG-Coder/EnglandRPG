"""Build resolution sweeps. One 8K reference pose or two smaller poses per lease."""
from plan import job, read, write, DYN, OUT

SIZES={720:1280,769:1361,900:1600,1080:1920,1440:2560,2160:3840,4320:7680}
PAIRS=[(86,87),(197,198),(233,234),(281,282)]
GROUPS=["shake","outbound","return","combined"]
PROFILE={"hold":10,"shake":74,"object":186,"combined":276,"shutter":373,"fire":462}

def profile(steps):
    route=[dict(steps[start+i],cut=(i==0)) for start in PROFILE.values() for i in range(16)]
    for height,width in SIZES.items():
        name=f"profile{height}"
        job(name,route,[],width=width,height=height)
        path=OUT/(name+".job.json")
        args=read(path)["args"]
        write(path,dict(args=args[:args.index("movie")]+["timing"]))


def make():
    steps=read(DYN/"motion.json")
    profile(steps)
    keys=[k for pair in PAIRS for k in pair]
    for height,width in SIZES.items():
        name=f"size{height}"
        job(name,steps[:max(keys)+1],keys,width=width,height=height)
        if height==4320:
            job(name+"quick",steps[184:202],[17],width=width,height=height)
            for j,k in enumerate(keys):
                job(f"{name}ref{j}",[dict(steps[k],cut=True)],[],
                    spp=128,width=width,height=height)
            continue
        for i,pair in enumerate(PAIRS):
            job(f"{name}ref{i}",[dict(steps[k],cut=True) for k in pair],[],
                spp=256,width=width,height=height)


if __name__=="__main__": make()
