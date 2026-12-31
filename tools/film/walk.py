"""Films a walk through any scene with a ground, as a small action camera on
somebody's chest sees it.

    python -X utf8 tools/film/walk.py route FOLDER WAY.json SCENE.json
    python -X utf8 tools/film/walk.py draft FOLDER ENGINE SCENE.json
    python -X utf8 tools/film/walk.py shoot FOLDER ENGINE SCENE.json [PIECE...]
    python -X utf8 tools/film/walk.py cut FOLDER OUT.mp4

`route` works out how he goes: where he puts his feet, how fast, where he looks
and how that shakes the camera. `draft` records it small, with its sound, and
measures how bright every picture is, for the exposure of the camera. `shoot`
renders it in pieces with more to each side than is seen, and bends every picture
as a wide lens does. `cut` joins the pieces and lays the sound under them. All of
it, picture and sound, comes from the engine. QUEUE in the environment is put
before every call of the engine. README.md says what stands in WAY.json."""
import json
import os
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import walkable  # noqa: E402

FPS = 60
TALL = 1.60                     # the lens above the ground
WIDE, HIGH = 1920, 1080         # the finished picture
RENDER = (3200, 1800)
SMALL = (1280, 720)             # and the draft of it
LENS = 112.                     # degrees from side to side, as the finished picture has them
SPARE = 124.6                   # and as the engine renders them, straight lines straight
FISH = .62                      # nought is a lens without distortion, one a full fisheye
PIECE, LEAD, BLEND = 900, 54, 12     # pictures in a piece, before it, and shared by two
SETTLES = 30                    # the first pictures, in which the engine still gathers light
HOW = ('--upscaler dlss --dlss-model m --ray-reconstruction auto --leaf-normals surface --micromap auto --nee 2 --bounce-nee 1 '
       '--depth 8 --coverage 4').split()


def ease(t):
    """From nought to one as a head turns or somebody begins to walk."""
    t = np.clip(t, 0., 1.)
    return t*t*t*(10.-15.*t+6.*t*t)


def follow(goal, quick):
    """Goes after something without ever jumping: as fast as `quick` allows."""
    out, x, v, dt = np.empty(len(goal)), goal[0], 0., 1./FPS
    for k, g in enumerate(goal):
        v += (quick*quick*(g-x)-2.*quick*v)*dt
        x += v*dt
        out[k] = x
    return out


def drift(n, seconds, seed):
    """Slow uneven movement around nought."""
    w = np.random.default_rng(seed).normal(size=n+2000)
    q = gaussian_filter1d(w, seconds*FPS)[1000:1000+n]
    return q/max(q.std(), 1e-9)


def ground(scene):
    """How high the ground lies, as those who walk on it feel it."""
    scene = Path(scene)
    site = json.loads(scene.read_text(encoding='utf8')).get('site') or {}
    if 'shape' not in site or not (site.get('height_mm') or scene.with_suffix('.heights').exists()):
        sys.exit(f'{scene} has no ground to walk on')
    cols, rows = site['shape']
    z = .001*np.asarray(walkable.millimetres(scene, site), float)
    low, pitch = np.asarray(site['lower'], float), float(site['pitch'])

    def height(x, y):
        fx, fy = (np.asarray(x)-low[0])/pitch, (np.asarray(y)-low[1])/pitch
        i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
        if i.min() < 0 or j.min() < 0 or i.max() > cols-2 or j.max() > rows-2:
            sys.exit('the way leaves the ground of the scene')
        u, v = fx-i, fy-j
        # The two triangles of a cell, as in src/footing.rs.
        return (z[j, i]*(1.-np.maximum(u, v))+z[j, i+1]*np.maximum(u-v, 0.)
                + z[j+1, i+1]*np.minimum(u, v)+z[j+1, i]*np.maximum(v-u, 0.))
    return height


def walked(points, height):
    """The line on the ground, one point for every centimetre: east, north, up,
    which way it goes and how much it falls."""
    p = np.asarray(points, float)
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = np.arange(0., s[-1], .01)
    if len(p) < 2 or len(q) < 300:
        sys.exit('a way needs two points and three metres at least')
    line = np.stack([np.interp(q, s, p[:, k]) for k in (0, 1)], 1)
    line = gaussian_filter1d(line, 55., axis=0, mode='nearest')
    # Nobody keeps to the middle of a path.
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    aside = np.random.default_rng(7).normal(size=len(q)+4000)
    aside = gaussian_filter1d(aside, 260.)[2000:2000+len(q)]
    line = line+np.stack([-d[:, 1], d[:, 0]], 1)*(.13*aside/aside.std()*ease(q/4.))[:, None]
    up = height(line[:, 0], line[:, 1])
    q = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    d = np.gradient(line, axis=0)
    turn = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    fall = -np.gradient(gaussian_filter1d(up, 30., mode='nearest'), q)
    return q, line, gaussian_filter1d(up, 16., mode='nearest'), gaussian_filter1d(turn, 22., mode='nearest'), fall


def route(plan, height):
    """Every picture of the film."""
    q, line, up, turn, fall = walked(plan['points'], height)
    bend = abs(gaussian_filter1d(np.gradient(turn, q), 30.))
    pace = 1.24/(1.+1.05*np.clip(fall, 0., 1.)+.55*np.clip(-fall, 0., 1.))/(1.+.75*np.clip(bend-.12, 0., 1.4))
    # Where there is something to see he slows down, at the end he comes to rest.
    for place in plan.get('slow', []):
        pace *= 1.-.62*np.exp(-((q-place*q[-1])/.62)**2)
    pace *= 1.+.05*np.interp(q, np.linspace(0., q[-1], 400), drift(400, .25, 11))
    pace = gaussian_filter1d(pace, 25., mode='nearest')
    v, s, at, dt = 0., 0., [], 1./FPS
    begin, rest = int(1.5*FPS), int(plan.get('rest', 5.)*FPS)
    for _ in range(begin):
        at.append(0.)
    while s < q[-1]-.012:
        want = min(float(np.interp(s, q, pace)), np.sqrt(2.*.75*max(q[-1]-s, 0.))+.03)
        v += np.clip(want-v, -1.3*dt, 1.15*dt)
        s += v*dt
        at.append(min(s, q[-1]))
    at = np.array(at+[at[-1]]*rest)
    n = len(at)
    t = np.arange(n)*dt
    of = lambda what: np.interp(at, q, what)
    x, y, z = of(line[:, 0]), of(line[:, 1]), of(up)
    speed = np.r_[0., np.hypot(np.diff(x), np.diff(y))]*FPS

    # The feet, exactly as src/sound.rs lets them come down.
    steps, progress, idle = [], .7, 0.
    for k in range(1, n):
        way = float(np.hypot(x[k]-x[k-1], y[k]-y[k-1]))
        if way < 1e-4:
            idle += dt
            progress = .7 if idle > .32 else progress
            continue
        idle = 0.
        progress += way/float(np.clip(.41+.21*way*FPS, .57, 1.25))
        if progress >= 1.:
            progress -= 1.
            steps.append(k)
    steps = np.array(steps)

    # Where he looks: ahead along the way, sooner than he turns, now and then
    # before his feet and at what is worth it.
    soon = np.interp(np.minimum(at+1.35+.55*speed, q[-1]), q, turn)
    steep = np.interp(np.minimum(at+1., q[-1]), q, fall)
    yaw = np.degrees(soon)
    pitch = -12.-14.*np.clip(steep, 0., .8)

    def towards(to):
        """The short way round to it from where he looks now."""
        a = np.degrees(np.arctan2(to[1]-y, to[0]-x))
        return yaw+(a-yaw+180.) % 360.-180.

    def when(along):
        """The time at which he has gone this share of the way. He stops just short of its end."""
        return t[np.argmax(at >= min(along*q[-1], at.max()))]
    for look in plan.get('looks', []):
        start, long = when(look['along']), look.get('seconds', 2.4)
        much, low = look.get('much', .6), look.get('pitch', -12.)
        w = ease((t-start)/.75)*(1.-ease((t-start-long)/.85))
        yaw = yaw+much*w*(towards(look['to'])-yaw)
        pitch += .8*w*(low-pitch)
    for place in plan.get('feet', []):
        start = when(place)
        pitch -= 9.*ease((t-start)/.5)*(1.-ease((t-start-1.1)/.6))
    if 'end' in plan:
        # When he stands there: down before his feet, then up and out.
        done = t[-1]-rest*dt
        pitch += ease((t-done+1.6)/1.3)*(-37.-pitch)
        w = ease((t-done-2.)/1.9)
        yaw = yaw+w*(towards(plan['end']['to'])-yaw)
        pitch += w*(plan['end'].get('pitch', -6.5)-pitch)
    yaw, pitch = follow(yaw, 5.2), follow(pitch, 5.6)

    # What the steps do to it. Lowest just after a foot has come down, over the
    # foot that carries him in between, and a small knock with every heel.
    phase = np.interp(np.arange(n), np.r_[steps[0]-26, steps], np.arange(len(steps)+1.))
    after = np.arange(n) > steps[-1]
    much = gaussian_filter1d(np.clip(speed/1.1, 0., 1.2), 7.)
    rng = np.random.default_rng(5)
    own = np.interp(phase, np.arange(len(steps)+1.), rng.normal(1., .20, len(steps)+1).clip(.55, 1.5))
    hard = 1.+1.1*np.clip(of(fall), 0., .8)
    beat = 2.*np.pi*(phase-.10)
    lift = -.021*np.cos(beat)*much*own
    side = np.sin(np.pi*(phase-.06))*much
    knock = np.zeros((n, 3))
    for j, k in enumerate(steps):
        u = np.arange(min(n-k, 40))*dt
        a = float(much[k]*hard[k]*np.clip(rng.normal(1., .28), .4, 1.8))
        ring = np.exp(-u/.075)*np.sin(2.*np.pi*7.3*u)
        knock[k:k+len(u), 0] -= .0052*a*ring                                    # down
        knock[k:k+len(u), 1] -= .36*a*ring                                      # nods
        knock[k:k+len(u), 2] += (.30 if j % 2 else -.30)*a*ring                 # tilts
    hand = lambda seconds, seed: drift(n, seconds, seed)
    calm = .35+.65*np.minimum(much, 1.)
    z = z+TALL+lift+knock[:, 0]+.004*np.sin(2.*np.pi*.27*t)*(1.-np.minimum(much, 1.))
    pitch = pitch+.42*np.sin(beat+.5)*much*own+knock[:, 1]+calm*(.40*hand(.42, 21)+.10*hand(.09, 22))
    yaw = yaw-.85*np.sin(np.pi*(phase-.22))*much+calm*(.62*hand(.55, 23)+.10*hand(.10, 24))
    roll = 1.05*side*own+knock[:, 2]+calm*(.75*hand(.75, 25)+.08*hand(.10, 26))
    # The camera leans a little into a bend.
    roll = roll+.045*np.gradient(gaussian_filter1d(yaw, 25.), dt)*np.minimum(much, 1.)
    a, b = np.radians(yaw), np.radians(pitch)
    # `after`: when he stands he shifts his weight once more.
    sway = .023*side*own+.018*np.where(after, ease((t-t[steps[-1]]-2.6)/1.8)-ease((t-t[steps[-1]]-6.)/2.), 0.)
    right = np.stack([np.sin(np.radians(yaw)), -np.cos(np.radians(yaw))], 1)
    eye = np.column_stack([x+right[:, 0]*sway, y+right[:, 1]*sway, z])
    ahead = np.column_stack([np.cos(a)*np.cos(b), np.sin(a)*np.cos(b), np.sin(b)])
    return dict(t=t, plain=np.column_stack([x, y, of(up)+TALL]), eye=eye, ahead=ahead, roll=roll, steps=steps, speed=speed, yaw=yaw, pitch=pitch)


def written(path, eye, ahead, t, fov, gain=None):
    rows = [dict(eye=[round(float(c), 5) for c in e], aim=[round(float(c), 5) for c in e+4.*a], fov=fov, cut=k == 0, time=dict(wind=round(20.+float(s), 5)),
                 **({} if gain is None else dict(gain=round(float(gain[k]), 5)))) for k, (e, a, s) in enumerate(zip(eye, ahead, t))]
    path.write_text(json.dumps(rows, separators=(',', ':')), encoding="utf8")


def engine(exe, scene, folder, size, dlss, how, log):
    shutil.rmtree(folder, ignore_errors=True)
    call = [*shlex.split(os.environ.get('QUEUE', '')), str(Path(exe).resolve()), scene, '--sequence', str(folder), '--width', str(size[0]), '--height', str(size[1]),
            *HOW, '--dlss', dlss, *json.loads((folder.parent/'way.json').read_text(encoding='utf8')).get('options', []), *how]
    with open(log, 'w', encoding='utf8') as out:
        code = subprocess.run(call, stdout=out, stderr=subprocess.STDOUT).returncode
    if code or not (folder/'report.json').exists():
        sys.exit(f'{log}: {code}\n'+Path(log).read_text(encoding='utf8', errors='replace')[-600:])


def draft(folder, exe, scene):
    """Small and quick, to look at it and to hear it."""
    r = np.load(folder/'route.npz')
    same, of = folder/'heard'/'way.npy', folder/'heard'/'of.json'
    # The sound knows only where he goes and what the weather is there, and need not be made again for a look.
    options = json.loads((folder/'way.json').read_text(encoding='utf8')).get('options', [])
    key = json.dumps([options, str(Path(scene).resolve()), Path(exe).stat().st_mtime_ns])
    if not (same.exists() and of.exists() and of.read_text(encoding='utf8') == key and np.array_equal(np.load(same), r['plain'])):
        written(folder/'plain.json', r['plain'], r['ahead'], r['t'], SPARE)
        engine(exe, scene, folder/'heard', SMALL, 'performance', ['--record', 'timing', '--soundtrack', '--route', str(folder/'plain.json')], folder/'heard.log')
        np.save(same, r['plain'])
        of.write_text(key, encoding='utf8')
    written(folder/'small.json', r['eye'], r['ahead'], r['t'], SPARE)
    engine(exe, scene, folder/'small', SMALL, 'performance', ['--record', 'movie', '--route', str(folder/'small.json')], folder/'small.log')
    measure(folder)


def measure(folder):
    """How bright the draft is, and what the camera makes of it."""
    film = np.memmap(folder/'small'/'preview.rgba', np.uint8, 'r').reshape(-1, SMALL[1], SMALL[0], 4)
    # The camera measures the middle more than the edges, and it is slow to answer.
    y, x = np.mgrid[-1:1:SMALL[1]*1j, -1:1:SMALL[0]*1j]
    w = np.exp(-1.6*(x*x+y*y))[::8, ::8]
    w /= w.sum()
    light = np.array([((f[::8, ::8, :3]@np.array([.2126, .7152, .0722])/255.)**2.2*w).sum() for f in film])
    want = np.clip((np.median(light)/light)**.42, .74, 1.32)
    gain = np.exp(follow(np.log(np.r_[np.full(int(.12*FPS), want[0]), want][:len(want)]), 3.1))
    np.savez(folder/'light.npz', light=light, gain=gain)
    del film
    code = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', f'{SMALL[0]}x{SMALL[1]}', '-framerate', str(FPS),
                           '-i', str(folder/'small'/'preview.rgba'), '-i', str(folder/'heard'/'sound.wav'), '-c:v', 'libx264', '-crf', '19', '-preset', 'veryfast',
                           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(folder/'draft.mp4')]).returncode
    if code:
        sys.exit('ffmpeg')
    (folder/'small'/'preview.rgba').unlink()
    print('light', light.min().round(3), np.median(light).round(3), light.max().round(3), 'gain', gain.min().round(2), gain.max().round(2))


def lens(roll):
    """Where each point of the finished picture lies in the rendered one."""
    half = np.radians(LENS/2.)
    x = (np.arange(WIDE)+.5-WIDE/2.)/(WIDE/2.)
    y = (np.arange(HIGH)+.5-HIGH/2.)/(WIDE/2.)
    x, y = np.meshgrid(x, y)
    r = np.hypot(x, y)
    # Between the lens that keeps lines straight and the one that keeps angles even.
    flat, even = np.arctan(np.tan(half)*r), half*r
    angle = np.minimum((1.-FISH)*flat+FISH*even, 1.35)
    k = np.tan(angle)/np.maximum(r, 1e-6)*(RENDER[0]/2.)/np.tan(np.radians(SPARE/2.))
    a = np.radians(roll)
    u, v = x*np.cos(a)-y*np.sin(a), x*np.sin(a)+y*np.cos(a)
    return (u*k+RENDER[0]/2.-.5).astype(np.float32), (v*k+RENDER[1]/2.-.5).astype(np.float32)


def pieces(n):
    return [(a, min(a+PIECE, n)) for a in range(0, n, PIECE)]


def shoot(folder, exe, scene, only):
    import cv2
    r, gain = np.load(folder/'route.npz'), np.load(folder/'light.npz')['gain']
    n = len(r['t'])
    for k, (a, b) in enumerate(pieces(n)):
        if only and k not in only:
            continue
        # A few pictures before it, until everything has settled, and a few that
        # it shares with the next one.
        first, last = max(a-LEAD, 0), min(b+BLEND, n)
        at = np.arange(first, last)
        written(folder/f'piece-{k:02}.json', r['eye'][at], r['ahead'][at], r['t'][at], SPARE, gain[at])
        out = folder/f'piece-{k:02}'
        engine(exe, scene, out, RENDER, 'quality', ['--record', 'movie', '--warmup', '40' if a == 0 else '8', '--route', str(folder/f'piece-{k:02}.json')], folder/f'piece-{k:02}.log')
        film = np.memmap(out/'preview.rgba', np.uint8, 'r').reshape(-1, RENDER[1], RENDER[0], 4)
        to = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'bgr24', '-video_size', f'{WIDE}x{HIGH}', '-framerate', str(FPS), '-i', '-',
                               '-c:v', 'libx264rgb', '-crf', '9', '-preset', 'veryfast', str(folder/f'piece-{k:02}.mkv')], stdin=subprocess.PIPE)

        def bent(j):
            u, v = lens(float(r['roll'][j]))
            return cv2.remap(cv2.cvtColor(np.asarray(film[j-first]), cv2.COLOR_RGBA2BGR), u, v, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
        with ThreadPoolExecutor(6) as pool:
            for c in range(a, last, 24):
                for image in pool.map(bent, range(c, min(c+24, last))):
                    to.stdin.write(image.tobytes())
        to.stdin.close()
        if to.wait():
            sys.exit(f'piece {k}: ffmpeg')
        del film
        (out/'preview.rgba').unlink()
        print(f'piece {k+1} of {len(pieces(n))}', flush=True)


def cut(folder, out):
    """All pieces in one, each going over into the next, with its sound."""
    import cv2
    n = len(np.load(folder/'route.npz')['t'])
    tags = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709']
    to = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pixel_format', 'bgr24', '-video_size', f'{WIDE}x{HIGH}', '-framerate', str(FPS), '-i', '-',
                           '-ss', f'{SETTLES/FPS}', '-i', str(folder/'heard'/'sound.wav'), '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-af', f'volume=8dB,alimiter=limit=0.8:attack=2:release=60:level=0,afade=t=in:d=0.25,afade=t=out:st={(n-SETTLES)/FPS-.7:.3f}:d=0.7',
                           '-ar', '48000', '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'slow', '-crf', '17', '-maxrate', '24M', '-bufsize', '36M', '-g', '120', *tags,
                           '-c:a', 'aac', '-b:a', '256k', '-shortest', '-map_metadata', '-1', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    tail = []
    for k, (a, b) in enumerate(pieces(n)):
        film, rest = cv2.VideoCapture(str(folder/f'piece-{k:02}.mkv')), []
        for j in range(a, min(b+BLEND, n)):
            ok, image = film.read()
            if not ok:
                sys.exit(f'piece {k} is too short')
            if j-a < len(tail):
                w = (j-a+1.)/(len(tail)+1.)
                image = cv2.addWeighted(tail[j-a], 1.-w, image, w, 0.)
            if j < SETTLES:
                continue
            if j < b:
                to.stdin.write(image.tobytes())
            else:
                rest.append(image)
        tail = rest
    to.stdin.close()
    if to.wait():
        sys.exit('ffmpeg')


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('route', 'draft', 'measure', 'shoot', 'cut'):
        sys.exit(__doc__)
    what, folder = sys.argv[1], Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    if what == 'route':
        way = json.loads(Path(sys.argv[3]).read_text(encoding='utf8'))
        r = route(way, ground(sys.argv[4]))
        np.savez(folder/'route.npz', **r)
        (folder/'way.json').write_text(json.dumps(way, indent=1), encoding='utf8')
        print(f"{len(r['t'])/FPS:.1f} s, {len(r['steps'])} steps, {np.median(np.diff(r['steps']))/FPS:.2f} s from one to the next, at most {r['speed'].max():.2f} m/s")
    elif what == 'draft':
        draft(folder, *sys.argv[3:5])
    elif what == 'measure':
        measure(folder)
    elif what == 'shoot':
        shoot(folder, *sys.argv[3:5], [int(k) for k in sys.argv[5:]])
    else:
        cut(folder, Path(sys.argv[3]))


if __name__ == '__main__':
    main()
