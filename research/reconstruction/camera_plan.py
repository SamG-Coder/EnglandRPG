"""Camera-only replays. Controls, candidates and references share the same poses."""
from math import cos, sin
from plan import job, read, write, DYN, OUT

# Adjacent samples at four velocities plus a second, independently framed route.
# The short screening replay is a prefix of the longer replay, including jitter.
N = 40
TRAIN = ("drift", "pan", "strafe", "shake")
HOLD = ("oblique", "reverse", "settle")
WIDTH = {900:1600, 1080:1920, 1440:2560, 2160:3840}


def poses(kind, source):
    pose = source[15]
    for j in range(N):
        t = j - 32.
        x,y,z = pose["eye"]
        dirx,diry,dirz = (a-b for a,b in zip(pose["aim"],pose["eye"]))
        yaw, pitch = 0., 0.
        if kind == "drift":
            # 0.4 px per frame horizontally at image centre in 4K.
            yaw, pitch = .000157*t, -.000071*t
        elif kind == "pan":
            yaw, pitch = .00385*t, .00047*t
        elif kind == "strafe":
            x += .0115*t
            z += .0015*t
        elif kind == "shake":
            step = source[55+j]
            yield dict(pose, eye=step["eye"], aim=step["aim"], cut=j==0)
            continue
        elif kind == "oblique":
            x,y,z = -.14-.006*t,-2.14+.009*t,1.18-.001*t
            yaw,pitch = -.104+.0018*t,.06-.0019*t
        elif kind == "reverse":
            v = 4.8*sin(.31*t)
            x,y,z = .12+.014*v,-2.24,1.56
            yaw,pitch = .058+.005*v,-.062+.001*v
        elif kind == "settle":
            v = min(t,0.)
            x,y,z = .44-.007*v,-2.32,1.32
            yaw,pitch = -.091+.006*v,.03-.001*v
        else:
            raise ValueError(kind)
        aim = [x+cos(yaw)*dirx-sin(yaw)*diry,
               y+sin(yaw)*dirx+cos(yaw)*diry,z+dirz+pitch]
        yield dict(pose, eye=[x,y,z], aim=aim, cut=j==0)


def group_keys(hold=False):
    return {kind: [i*N+k for k in (range(30,38) if hold else range(30,36))]
            for i,kind in enumerate(HOLD if hold else TRAIN)}


def spec(case):
    hold = case.startswith("camTest")
    groups = group_keys(hold)
    if case.startswith("camTune"):
        groups = {g:keys[:3] for g,keys in groups.items()}
    return groups


def all_keys(groups):
    return [k for keys in groups.values() for k in keys]


def ref_job(case,k):
    name=case.replace("camTune","camMove")
    i=all_keys(spec(name)).index(k)
    return f"{name}ref{i//2}",i%2


def make():
    source=read(DYN/"motion.json")
    for height,width in WIDTH.items():
        for hold,tag in [(False,"Move"),(True,"Test")]:
            name=f"cam{tag}{height}"
            groups=spec(name)
            keys=all_keys(groups)
            route=[s for kind in groups for s in poses(kind,source)]
            job(name,route,keys,width=width,height=height)
            if not hold:
                short=f"camTune{height}"
                job(short,route,all_keys(spec(short)),width=width,height=height)
                speed=f"camClock{height}"
                job(speed,route,[],width=width,height=height)
                p=OUT/(speed+".job.json")
                args=read(p)["args"]
                write(p,dict(args=args[:args.index("movie")]+["timing"]))
            for i in range(0,len(keys),2):
                job(ref_job(name,keys[i])[0],[dict(route[k],cut=True) for k in keys[i:i+2]],[],
                    width=width,height=height,spp=256)


if __name__=="__main__": make()
