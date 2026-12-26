"""The sounds of the winter wood.
    python -X utf8 tools/bluff/sounds.py make TAKES [NAME...]
    python -X utf8 tools/bluff/sounds.py lay TAKES SCENE.json
`make` has Codex generate every recording of sounds.json with its Sound plugin,
which has to be installed there, and listen to it. `lay` cuts them, brings them
to their levels and writes SCENE.sounds.json and the folder sounds beside the
scene. Where the leaves flutter and the trees creak it reads from the scene."""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

HERE = Path(__file__).parent
RATE, SLOT, MS = 48000, 24000, 48
PLAN = HERE/'sounds.json'
# Lowest and highest Hz that belong to it, and how loud it is. A real step in dry
# leaves is some 30 dB above such a breeze; here it is half as many, or nobody
# would hear the wood over a fan.
MIX = {
    'air': (75, 9500, .27), 'branches': (170, 13000, .36), 'river': (70, 7000, .34), 'lap': (120, 13000, .62),
    'flutter': (350, 15000, .40), 'skitter': (300, 15000, .34), 'creak': (90, 9000, .32), 'tick': (250, 14000, .22), 'bird': (1500, 15000, .24),
    'leaves': (75, 15000, 1.), 'gravel': (75, 14000, .82), 'twig': (180, 15000, .55),
}
TWIGS = 7.                      # of a hundred steps in the leaves


def codex(prompt, folder, minutes=20):
    """Its sandbox lets it write in this folder only. It needs the network to
    fetch what the Sound service has made."""
    folder.mkdir(parents=True, exist_ok=True)
    out = folder/'last.txt'
    out.unlink(missing_ok=True)
    call = ['codex', 'exec', '--ephemeral', '--no-read-memories', '--skip-git-repo-check', '-s', 'workspace-write',
            '-c', 'sandbox_workspace_write.network_access=true', '-C', str(folder.resolve()), '-o', str(out.resolve()), '-']
    r = subprocess.run(call, input=prompt, text=True, encoding='utf8', errors='replace', capture_output=True, timeout=60*minutes)
    # The links in it are signed and nobody else's business.
    (folder/'log.txt').write_text(re.sub(r'https?://\S+', '<link>', r.stdout+'\n'+r.stderr), encoding='utf8')
    return out.read_text(encoding='utf8') if out.exists() else ''


def make(takes, names):
    plan = json.loads(PLAN.read_text(encoding='utf8'))
    look = {'beds': 'It must be steady from beginning to end, without a fade, so that it can loop, with no single event that one would notice when it comes again.',
            'calls': 'The takes must be clearly apart from each other, with near silence between them.',
            'steps': 'Every step must stand clearly apart from the next, with near silence between them.'}
    jobs = [(kind, q) for kind in look for q in plan[kind] if (q['name'] in names if names else True)]

    def one(job):
        kind, q = job
        name, final = q['name'], takes/f'{q["name"]}.wav'
        if final.exists():
            return f'{name}: kept'
        text = codex(f'''Use the Sound plugin (skill generate-audio) to make one sound for a first-person 3D scene. {plan['place']}

Make exactly this, {q['seconds']} seconds long: {q['caption']}

{look[kind]} No music, no speech, no room echo, no hiss. Save the original WAV in the current folder. Listen to it. If it clearly misses the brief, make one replacement at most and keep the better one. Copy the one you keep to {name}.wav in the current folder, unchanged. Make no MP3.
Then answer with one JSON object and nothing else: "hear": what is really in it in one or two sentences, "faults": what is wrong with it, one short line each, "why": if there is no file, exactly what stopped you.''', takes/name)
        made = takes/name/f'{name}.wav'
        if made.exists():
            shutil.copyfile(made, final)
        return f'{name}: {"ready" if made.exists() else "NO FILE"} {text}'
    with ThreadPoolExecutor(5) as pool:
        for line in pool.map(one, jobs):
            print(line, flush=True)


def read(file):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(file), '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<f4').astype(float)


def level(x):
    return np.sqrt(np.mean(x*x))


def match(x, target):
    """Only the highest peaks reach the soft knee."""
    y = x*(target/max(1e-9, level(x)))
    a = np.abs(y)
    return np.where(a < .39, y, np.sign(y)*(.39+.41*np.tanh((a-.39)/.41)))


def power(x):
    """In every millisecond."""
    return np.mean(x[:len(x)//MS*MS].reshape(-1, MS)**2, 1)


def even(x, above=2.):
    """One would know single louder moments again each time round."""
    w = np.hanning(260)
    p = np.convolve(power(x), w/w.sum(), 'same')
    gain = np.minimum(1., (above*np.median(p)/np.maximum(p, 1e-12))**.45)
    return x*np.interp(np.arange(len(x)), (np.arange(len(p))+.5)*MS, gain)


def loop(x):
    """The last seconds go over into the first ones."""
    x = x[250*MS:len(x)-250*MS]
    n = 2600*MS
    a = np.linspace(0., .5*np.pi, n)
    y = x.copy()
    y[-n:] = y[-n:]*np.cos(a)+y[:n]*np.sin(a)
    return match(y[n:], .0316)


def steps(x, apart=900):
    """The eight clearest of them, one in each half second."""
    e = np.convolve(power(x), np.ones(24)/24., 'same')
    e[:140] = e[-440:] = 0.
    out = []
    for _ in range(8):
        k = int(np.argmax(e))
        assert e[k] > 0., 'fewer than eight steps'
        out.append(k)
        e[max(0, k-apart):k+apart] = 0.
    slots = []
    for k in sorted(out):
        p = power(x[(k-125)*MS:(k+30)*MS])
        first = k-125+int(np.argmax(np.convolve(p, np.ones(7)/7., 'same') > p.max()*.012))-16
        y = x[max(first, 0)*MS:max(first, 0)*MS+SLOT].copy()
        y[:12*MS] *= np.sin(np.linspace(0., .5*np.pi, 12*MS))**2
        y[250*MS:430*MS] *= np.cos(np.linspace(0., .5*np.pi, 180*MS))**2
        y[430*MS:] = 0.
        slots.append(match(y, .029))
    return np.concatenate(slots)


def cut(x, target, gap=700, tail=240):
    """Each take by itself, with nothing between them."""
    e = np.convolve(power(x), np.ones(15)/15., 'same')
    on = np.flatnonzero(e > max(e.max()*2e-6, 30.*np.percentile(e, 15)))
    runs = np.split(on, np.flatnonzero(np.diff(on) > gap)+1)
    # A single tick of the recording is no take.
    runs = [r for r in runs if len(r) >= 12 and e[r].max() > np.median([e[q].max() for q in runs])*.01]
    out, at, spans = [], 0, []
    for r in runs:
        a, b = max(0, r[0]-25), min(len(x)//MS, r[-1]+tail)
        y = x[a*MS:b*MS].copy()
        y[:20*MS] *= np.sin(np.linspace(0., .5*np.pi, 20*MS))**2
        y[-tail*MS:] *= np.cos(np.linspace(0., .5*np.pi, tail*MS))**2
        loud = np.sqrt(np.percentile(power(y), 85))
        y *= target/max(loud, 1e-9)
        q = np.abs(y)
        y = np.where(q < .39, y, np.sign(y)*(.39+.41*np.tanh((q-.39)/.41)))
        spans.append([at, at+len(y)])
        at += len(y)+40*MS
        out += [y, np.zeros(40*MS)]
    return np.concatenate(out), spans


def write(file, x):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-map_metadata', '-1',
                    '-c:a', 'libvorbis', '-q:a', '7', '-fflags', '+bitexact', '-flags:a', '+bitexact', str(file)], input=x.astype('<f4').tobytes(), check=True)


def places(scene):
    """Where in the finished scene leaves still hang, and trees stand."""
    sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
    import limbs
    data = json.loads(scene.read_text())
    count = 0
    for part in data['parts']:
        if part['name'] == 'Last leaves':
            break
        count += part['triangles']
    faces = np.memmap(scene.with_suffix('.bin'), '<u4', 'r', 64*data['vertices']+12*count, (part['triangles'], 3))
    points = np.memmap(scene.with_suffix('.bin'), '<f4', 'r', 0, (data['vertices'], 16))
    hang = np.unique(np.round(np.array(points[faces[::60, 0], :3])*2.)/2., axis=0)
    stand = lambda name: np.concatenate([np.array(v)[:, :3] for k, v in data['site']['patches'].items() if k.startswith(name)])
    old, young = stand('Tree oak-'), stand('Tree young-')
    around = np.array([[q[0], q[1], 0.] for q in limbs.AROUND])
    near = lambda p, reach: p[(np.hypot(p[:, 0], p[:, 1]+20.) < reach)]
    behind = lambda p: p[p[:, 1] < 4.]
    some = lambda p, up: np.round(p[np.linspace(0, len(p)-1, min(len(p), 240)).astype(int)]+[0., 0., up], 2).tolist()
    return dict(flutter=some(hang, 0.), creak=some(np.concatenate([around, near(old, 45.)]), 6.),
                tick=some(near(behind(young), 60.), 3.), bird=some(near(behind(old), 110.), 9.))


def lay(takes, scene):
    import spur
    plan = json.loads(PLAN.read_text(encoding='utf8'))
    folder = scene.parent/'sounds'
    folder.mkdir(exist_ok=True)
    where = places(scene)
    clean = lambda name: sosfiltfilt(butter(3, MIX[name][:2], 'bandpass', fs=RATE, output='sos'), read(takes/f'{name}.wav'))
    out = dict(beds=[], calls=[])
    for q in plan['beds']:
        name = q['name']
        write(folder/f'{name}.ogg', loop(even(clean(name)) if name == 'lap' else clean(name)))
        bed = dict(file=name, level=MIX[name][2], gusts=q['gusts'])
        if name in ('river', 'lap'):
            # Along the foot of the bluff. The wash of the whole shore is as loud as it
            # gets on the edge, the single small waves only where they come in.
            x = np.arange(-70., 71., 2.5)
            y = np.arange(0., 160., .25)
            wet = spur.height(*np.meshgrid(x, y, indexing='ij')) < spur.LEVEL
            shore = np.array([[a, y[np.argmax(w)], spur.LEVEL] for a, w in zip(x, wet, strict=True) if w.any()])
            bed.update({'from': np.round(shore, 2).tolist(), 'near': 2.6 if name == 'lap' else round(float(np.linalg.norm(shore-[0., 6.5, 1.7], axis=1).min()), 1)})
        out['beds'].append(bed)
    for q in plan['calls']:
        name = q['name']
        sound, spans = cut(clean(name), .05)
        write(folder/f'{name}.ogg', sound)
        print(f'{name:9} {len(spans)} takes of', [round((b-a)/RATE, 2) for a, b in spans], 's')
        out['calls'].append({'file': name, 'takes': spans, 'level': MIX[name][2], 'gusts': 0. if name == 'bird' else .8,
                             'every': q['every_seconds'], 'metres': q['metres'], 'from': where.get(name, [])})
    for name in ('leaves', 'gravel'):
        write(folder/f'{name}.ogg', steps(clean(name)))
    snaps, spans = cut(clean('twig'), .11, 300, 90)
    write(folder/'twig.ogg', snaps)
    print(f'twig      {len(spans)} takes')
    pitch, (x0, x1, y0, y1) = .25, (-44., 44., -64., 62.)
    x, y = np.meshgrid(np.arange(x0, x1, pitch), np.arange(y0, y1, pitch))
    bare = np.maximum(np.maximum(spur.path(x, y), .9*spur.trodden(x, y)), spur.shingle(x, y))
    out['floor'] = dict(files=['leaves', 'gravel'], levels=[MIX['leaves'][2], MIX['gravel'][2]], lower=[x0, y0], pitch=pitch, shape=[x.shape[1], x.shape[0]],
                        second=np.rint(255.*bare).astype(int).ravel().tolist(),
                        twigs=dict(file='twig', takes=spans, level=MIX['twig'][2], hundred=TWIGS))
    scene.with_name(scene.stem+'.sounds.json').write_text(json.dumps(out))
    print({q['file']: q['near'] for q in out['beds'] if 'near' in q}, 'm;', {k: len(v) for k, v in where.items()}, 'places;', sum(f.stat().st_size for f in folder.iterdir())//1024, 'KiB')


if __name__ == '__main__':
    if sys.argv[1] == 'make':
        make(Path(sys.argv[2]), sys.argv[3:])
    else:
        lay(Path(sys.argv[2]), Path(sys.argv[3]))
