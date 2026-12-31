"""Voices for the people: every line is spoken once by a voice of nobody in
particular, and the game makes everybody's own voice of that.

    voices.py list [FOLDER] [--all]         what is still to be recorded and what it costs
    voices.py look FOLDER                   the ready voices of the catalogue, read only
    voices.py hear FOLDER BEGINNING...      a sample of each voice whose description begins so
    voices.py record FOLDER [--only TAKE]   has the takes made, each of them once
    voices.py cut FOLDER                    one file for each line, trimmed and equally loud
    voices.py check FOLDER                  whether every word can be heard
    voices.py bank FOLDER FILE              all of it as the one file that the game reads

FOLDER is outside of Git and keeps everything. The lines come from
tools/story/lines.py, who speaks them from assets/story and assets/life, and out
of what mood from assets/story/moments.json. voices.json has the voices and the
pilot. The speech is generated, an optional authoring step that goes through
ask.py and needs what that needs. Each take counts against the allowance of the
account. Links and numbers of an account are neither printed nor kept.

Needs NumPy, SciPy and FFmpeg with libvorbis.
"""
import argparse
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/story'), str(Path(__file__).parent)]
from ask import links, run, save, saver  # noqa: E402

PLAN = json.loads(Path(__file__).with_name('voices.json').read_text(encoding='utf-8'))
RATE = 24000
MAN, WOMAN = ['young-man', 'old-man'], ['young-woman', 'old-woman']
#: Words of a second, seconds of a breath within a line, and between two lines.
PACE, BREATH, GAP = 3.1, .22, .8
HOLE = re.compile(r'\{[^}]*\}')


# What is said.


def book(name):
    return json.loads((ROOT / 'assets' / name).read_text(encoding='utf-8'))


def voice_of(person):
    """The recorded voice from which somebody's own one is made, as in who.rs."""
    limits = book('life/voices.json')
    child = person['age'] <= limits['child']
    pair = MAN if person['sex'] == 'm' and not child else WOMAN
    return pair[person['age'] >= limits['old']]


def everybody():
    files = ['story/residents.json', *(f'life/{n}.json' for n in ('outsiders', 'road-people', 'highlands-people', 'york-people'))]
    people = {}
    for file in files:
        it = book(file)
        for one in [*it.get('people', ()), *it.get('outsiders', ())]:
            people.setdefault(one['id'], one)
    return people


def spoken():
    """Every line of the game that somebody says, with the voices that it needs."""
    import lines
    people = everybody()
    for line in lines.everything():
        if line.kind not in ('said', 'chosen') or not line.in_game or line.text.startswith('('):
            continue
        who = people.get(line.speaker)
        yield line, [voice_of(who)] if who else [*MAN, *WOMAN]


def pieces(text):
    """A line without its holes. What is only a stop or a comma is not spoken."""
    return [part.strip() for part in HOLE.split(text) if re.search(r'\w', part)]


def direction(line, moments):
    """The mood of whoever speaks, for the delivery alone."""
    how = moments['talks'].get(line.talk, {}).get('who', {}).get(line.speaker, {})
    return ', '.join(how.get('state', ()))


def wanted(whole):
    """What each voice has to say, in order: the pilot or all of it."""
    moments, pilot = book('story/moments.json'), PLAN['pilot']
    out = {name: {} for name in PLAN['voices']}
    for line, voices in spoken():
        if whole or line.talk in pilot['talks']:
            for voice in voices:
                for text in pieces(line.text):
                    out[voice].setdefault(text, direction(line, moments))
    for voice, texts in (holes() if whole else pilot['more']).items():
        for text in texts:
            out[voice].setdefault(text, '')
    return out


def holes():
    """What can stand in a hole: places, feasts, names and hours."""
    words, people = book('life/words.json'), everybody()
    here = [p['name'].split(' ')[0] for p in people.values() if not p['id'].startswith(('york-', 'road-', 'north-'))]
    texts = [*(w for two in words['places'].values() for w in two), *words['feasts'].values(), *here,
             'until noon', 'until evening', 'until morning', 'he', 'she', 'him', 'her']
    return {voice: list(dict.fromkeys(texts)) for voice in PLAN['voices']}


def lasts(text):
    return len(text.split()) / PACE + BREATH * len(re.findall(r'[,.?!;:]\s', text)) + .15


def before(folder):
    """What has been asked for, and which of its lines are no good and wait for
    another take: a list of their files in spoiled.json."""
    asked, spoiled = folder / 'takes/asked.json', folder / 'spoiled.json'
    return (json.loads(asked.read_text(encoding='utf-8')) if asked.exists() else {},
            set(json.loads(spoiled.read_text(encoding='utf-8')) if spoiled.exists() else ()))


def takes(whole=False, folder=None):
    """Clips of at most so many seconds, each with one voice and one line after
    the other, for all that is not there yet."""
    out = {}
    asked, spoiled = before(folder) if folder else ({}, set())
    there = {(take['voice'], row['say']) for name, take in asked.items() for k, row in enumerate(take['rows'], 1)
             if f'{name}-{k:02}.wav' not in spoiled}
    # Somebody else may have read a line for another reason, so it has another place in the next take.
    missed = {(take['voice'], row['say']) for name, take in asked.items() for row in take['rows']} - there
    # The first words of a take may come from somebody else. They are cut off.
    lead = {'start': .4, 'end': round(.4 + lasts(PLAN['lead']), 2), 'say': PLAN['lead'], 'mood': ''}
    start = lead['end'] + GAP
    for voice, texts in wanted(whole).items():
        now, rows = start, [lead]
        def ends():
            if len(rows) > 1:
                n = sum(name.startswith(voice) for name in [*asked, *out]) + 1
                out[f'{voice}-{n:02}'] = {'voice': voice, 'seconds': round(now + .3, 1), 'rows': list(rows)}
        for text, mood in sorted(texts.items(), key=lambda it: (voice, it[0]) in missed):
            if (voice, text) in there:
                continue
            long = lasts(text)
            if len(rows) > 1 and now + long > PLAN['seconds']:
                ends()
                now, rows = start, [lead]
            rows.append({'start': round(now, 2), 'end': round(now + long, 2), 'say': text, 'mood': mood})
            now += long + GAP
        ends()
    return out


def listed(whole, folder):
    all_of = takes(whole, folder)
    for name, take in all_of.items():
        print(f"{name}: {take['seconds']} s, {len(take['rows'])} lines, {sum(len(r['say'].split()) for r in take['rows'])} words")
        for row in take['rows'] if not whole else ():
            print(f"   {row['start']:5.1f}  {row['say']}   [{row['mood']}]")
    seconds = sum(t['seconds'] for t in all_of.values())
    said = sum(r['end'] - r['start'] for t in all_of.values() for r in t['rows'])
    print(f"{len(all_of)} takes, {seconds / 60:.1f} minutes, {said / 60:.1f} of them speech, {sum(len(t['rows']) for t in all_of.values())} lines")


# Having it spoken.


def inside(result, key):
    """Every value of this name in an answer, however deep it lies."""
    if isinstance(result, dict):
        if key in result:
            yield result[key]
        for value in result.values():
            yield from inside(value, key)
    elif isinstance(result, list):
        for value in result:
            yield from inside(value, key)
    elif isinstance(result, str) and f'"{key}"' in result:
        try:
            yield from inside(json.loads(result), key)
        except ValueError:
            pass


def look(folder):
    folder.mkdir(parents=True, exist_ok=True)
    found = []

    def heard(_, result):
        found.extend(v for v in inside(result, 'voices') if isinstance(v, list))

    run(folder, 'Use the Sound plugin. Call list_voices exactly once with source="voicecaster" and no other argument. Render and '
                  'save nothing and run no shell commands. When the list has come answer with the number of voices in it.', heard)
    best = max(found, key=len, default=[])
    if not best:
        raise SystemExit('No list came')
    (folder / 'catalogue.json').write_text(json.dumps(best, indent=1), encoding='utf-8')
    for voice in best:
        print('-', voice['description'])


def known(folder, begins):
    """The voice of the catalogue whose description begins like this. None has a name."""
    for voice in json.loads((folder / 'catalogue.json').read_text(encoding='utf-8')):
        if begins and voice['description'].startswith(begins):
            return voice['voice_id']
    raise SystemExit(f'No voice in the catalogue begins with "{begins}"')


def hear(folder, names):
    helper = saver()
    folder = folder / 'samples'
    folder.mkdir(parents=True, exist_ok=True)
    numbers = {known(folder.parent, name): name for name in names}

    def heard(given, result):
        name = numbers.get(given.get('voice_id'))
        for link in links(result) if name else ():
            to = folder / (re.sub(r'\W+', '-', name).strip('-').lower()[:40] + '.wav')
            if not to.exists():
                save(link, helper, to)

    run(folder, 'Use the Sound plugin. Call get_voice exactly once for each of these voice ids, with include_preview=true. Render and '
                  'save nothing and run no shell commands. At the end answer "done".\n' + json.dumps(list(numbers)), heard)


def how(take):
    moods = dict.fromkeys(r['mood'] for r in take['rows'] if r['mood'])
    return f"The speaker is {'; later '.join(moods)}, and does not make a show of it." if moods else ''


def record(folder, only, whole):
    helper, to = saver(), folder / 'takes'
    to.mkdir(parents=True, exist_ok=True)
    asked, _ = before(folder)
    new, todo = takes(whole, folder), {}
    for name, take in new.items():
        if only and name not in only:
            continue
        voice = PLAN['voices'][take['voice']]
        # Every row of a transcript is a turn in a talk, and somebody else may come in with it. So all lines are one turn.
        rows = [{'start': take['rows'][0]['start'], 'end': take['rows'][-1]['end'], 'text': ' [long pause] '.join(r['say'] for r in take['rows'])}]
        todo[name] = {'voice_id': known(folder, voice['begins']), 'seconds': take['seconds'], 'seed': voice['seed'] + int(name[-2:]),
                      'caption': {'description': ' '.join([PLAN['delivery'], voice['delivery'], how(take)]).strip(), 'language': 'English'},
                      'transcript': rows}
    if not todo:
        return
    # It is written down first, so that nothing is ever asked for twice.
    asked |= {name: new[name] for name in todo}
    (to / 'asked.json').write_text(json.dumps(asked, indent=1, ensure_ascii=False), encoding='utf-8')
    seeds = {it['seed']: name for name, it in todo.items()}

    def heard(given, result):
        name = seeds.get(given.get('seed'))
        if name and not given.get('voice_id'):
            print(f'{name} was asked for without its voice')
        for link in links(result) if name else ():
            if not (to / f'{name}.wav').exists():
                save(link, helper, to / f'{name}.wav')

    run(folder, 'Use the Sound plugin. Call extend_audio exactly once for each entry of this JSON, with exactly these arguments, unchanged, '
                  'one after the other. Poll get_audio_result only while a take is pending, as the tool says. Never submit a take twice, never '
                  'rephrase one, and never retry one that is blocked or has failed. Never create or save a voice. Run no shell commands and '
                  'save nothing yourself, as the caller takes the files from the results. At the end answer with one line for each entry: its '
                  'name and done, blocked or failed.\n\n' + json.dumps(todo, indent=1, ensure_ascii=False), heard)
    missing = [name for name in todo if not (to / f'{name}.wav').exists()]
    print(f'{len(todo) - len(missing)} takes made' + (f', not made: {", ".join(missing)}' if missing else ''))


# One file for each line.


def read(path):
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<f4').astype(float)


def islands(x):
    """Where somebody speaks, in hundredths of a second, without a silence of more than a quarter of a second."""
    import numpy as np
    n = RATE // 100
    level = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    level = np.sqrt(np.convolve(level ** 2, np.ones(3) / 3, 'same'))
    loud = np.percentile(level, 92)
    floor = np.percentile(level, 4)
    on = level > max(.018 * loud, 2.5 * floor)
    edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]]))).reshape(-1, 2)
    out = []
    for a, b in edges:
        if out and a - out[-1][1] < 18:
            out[-1][1] = b
        elif b - a > 4:
            out.append([a, b])
    return [(a, b) for a, b in out if b - a > 6]


def shared(parts, rows):
    """Which of the parts belong to which line: the silences between two lines
    are the long ones, and each line has the length that its words ask for."""
    n, m = len(rows), len(parts)
    if m < n:
        raise ValueError(f'{m} parts for {n} lines')
    own = [lasts(r['say']) for r in rows]
    pace = sum(b - a for a, b in parts) / 100 / sum(own)
    best = {(0, 0): (0., None)}
    for line in range(1, n + 1):
        for end in range(line, m - n + line + 1):
            for start in range(line - 1, end):
                if (line - 1, start) not in best:
                    continue
                long = (parts[end - 1][1] - parts[start][0]) / 100
                cost = best[line - 1, start][0] + 4 * (long / (pace * own[line - 1]) - 1) ** 2
                # No long silence within a line, and none that is short before it.
                cost += sum(max(0, (parts[k + 1][0] - parts[k][1]) / 100 - .6) * 3 for k in range(start, end - 1))
                if start:
                    cost += max(0, .7 - (parts[start][0] - parts[start - 1][1]) / 100) * 3
                if (line, end) not in best or cost < best[line, end][0]:
                    best[line, end] = (cost, start)
    end, out = m, []
    for line in range(n, 0, -1):
        start = best[line, end][1]
        out.append((parts[start][0], parts[end - 1][1]))
        end = start
    return out[::-1]


def alike(sounds, asked):
    """The same person can be nearer to the glass in one take and duller in the
    next. The spectrum of each take goes to the middle of all takes of that voice."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import fftconvolve, stft
    n = 1024
    bend = {}
    for name, x in sounds.items():
        power = np.abs(stft(x, RATE, nperseg=n)[2]) ** 2
        loud = power.sum(0)
        bend[name] = np.log(power[:, loud > .02 * np.percentile(loud, 95)].mean(1) + 1e-12)
        bend[name] = gaussian_filter1d(bend[name] - bend[name][4:200].mean(), 10)
    out = {}
    for name, x in sounds.items():
        own = [bend[other] for other in sounds if asked[other]['voice'] == asked[name]['voice']]
        gain = np.exp(np.clip(np.mean(own, 0) - bend[name], -1.2, 1.2) / 2)
        filter_of = np.fft.fftshift(np.fft.irfft(gain, n)) * np.hanning(n)
        out[name] = fftconvolve(x, filter_of, 'same')
    return out


def cut(folder):
    """The lines of each take, and lines.json, which says where each of them is."""
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import butter, sosfiltfilt
    asked, spoiled = before(folder)
    to = folder / 'lines'
    to.mkdir(exist_ok=True)
    found, sounds = [], {}
    for name, take in asked.items():
        path = folder / 'takes' / f'{name}.wav'
        if path.exists():
            sounds[name] = sosfiltfilt(butter(3, 60, 'highpass', fs=RATE, output='sos'), read(path))
        else:
            print(f'{name} is missing')
    for name, x in alike(sounds, asked).items():
        take = asked[name]
        for k, (row, (a, b)) in enumerate(zip(take['rows'], shared(islands(x), take['rows'])), 1):
            a, b = max(0, a * RATE // 100 - RATE // 25), min(len(x), b * RATE // 100 + RATE * 7 // 100)
            y = x[a:b].copy()
            y[:RATE // 50] *= np.linspace(0, 1, RATE // 50)
            y[-RATE // 20:] *= np.linspace(1, 0, RATE // 20)
            rows = np.sqrt((y[:len(y) // 480 * 480].reshape(-1, 480) ** 2).mean(1))
            loud = np.sqrt((rows[rows > .1 * rows.max()] ** 2).mean())
            y *= min(.09 / loud, .95 / np.abs(y).max())
            file = f'{name}-{k:02}.wav'
            if file in spoiled or row['say'] == PLAN['lead']:
                continue
            wavfile.write(to / file, RATE, (y * 32767).round().astype('<i2'))
            long = (b - a) / RATE
            found.append({'file': file, 'voice': take['voice'], 'take': name, 'say': row['say'], 'seconds': round(long, 2)})
            off = long / (lasts(row['say']) + .1)
            print(f"{file} {long:5.2f} s {'' if .6 < off < 1.6 else f'({off:.2f} of what it should be) '}{row['say']}")
    (folder / 'lines.json').write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding='utf-8')


def check(folder):
    """Somebody who has not read them writes down what he hears, and it is held
    against what should be said. Whatever is spoiled goes into spoiled.json by hand."""
    from difflib import SequenceMatcher
    from listen import words
    lines = json.loads((folder / 'lines.json').read_text(encoding='utf-8'))
    heard = words([folder / 'lines' / line['file'] for line in lines])
    plain = lambda text: re.sub(r"[^a-z' ]", '', text.lower().replace('’', "'")).split()
    good = 0
    for line, said in zip(lines, heard.values()):
        like = SequenceMatcher(None, plain(line['say']), plain(said)).ratio()
        good += like == 1
        if like < 1:
            print(f"{line['file']} {like:.2f}\n   should be: {line['say']}\n   is heard:  {said}")
    print(f'{good} of {len(lines)} lines word for word')


# The file of the game.


def packets(ogg):
    """What lies in the pages of an Ogg file, and where its last sample is."""
    at, now, out, last = 0, b'', [], 0
    while at < len(ogg):
        if ogg[at:at + 4] != b'OggS':
            raise ValueError('no page of Ogg')
        last, count = struct.unpack_from('<q', ogg, at + 6)[0], ogg[at + 26]
        table = ogg[at + 27:at + 27 + count]
        at += 27 + count
        for size in table:
            now += ogg[at:at + size]
            at += size
            if size < 255:
                out.append(now)
                now = b''
    return out, last


def usual(folder, lines):
    """How high somebody speaks on the whole, by the program that converts it."""
    import numpy as np
    hz = []
    for line in lines:
        x = read(folder / 'lines' / line['file']).astype('<f4')
        raw = folder / 'one.f32'
        x.tofile(raw)
        said = subprocess.run([str(folder / 'turn.exe')], input=f'{raw.as_posix()} {(folder / "one.s16").as_posix()} 0',
                              capture_output=True, encoding='utf-8', check=True).stdout
        hz.append((float(re.search(r'([\d.]+) Hz to', said)[1]), line['seconds']))
    order = sorted(hz)
    half, sum_of = sum(s for _, s in hz) / 2, 0
    for value, seconds in order:
        sum_of += seconds
        if sum_of >= half:
            return value


def build(folder):
    """The conversion as a program of its own (turn.rs)."""
    exe = folder / 'turn.exe'
    source = [Path(__file__).with_name('turn.rs'), ROOT / 'src/sound/voice/turn.rs']
    if not exe.exists() or exe.stat().st_mtime < max(p.stat().st_mtime for p in source):
        subprocess.run(['rustc', '-O', '--edition', '2024', str(source[0]), '-o', str(exe)], check=True)
    return exe


def bank(folder, to):
    build(folder)
    lines = json.loads((folder / 'lines.json').read_text(encoding='utf-8'))
    names = [name for name in PLAN['voices'] if any(line['voice'] == name for line in lines)]
    body, head, all_of = bytearray(), {}, []

    def lay(data):
        at = len(body)
        body.extend(data)
        return at, len(data)

    # One take of a voice is a little higher than another one of it.
    high = {take: usual(folder, [line for line in lines if line['take'] == take]) for take in dict.fromkeys(line['take'] for line in lines)}
    seconds = 0
    for line in lines:
        ogg = folder / 'one.ogg'
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', str(folder / 'lines' / line['file']), '-ac', '1', '-ar', str(RATE),
                        '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', str(PLAN['quality']), '-fflags', '+bitexact', '-flags:a', '+bitexact',
                        str(ogg)], check=True)
        (ident, _, setup, *sound), last = packets(ogg.read_bytes())
        if not head:
            head = {'ident': lay(ident), 'setup': lay(setup)}
            first = ident, setup
        if (ident, setup) != first:
            raise ValueError(f"{line['file']} needs another decoder")
        at, size = lay(b''.join(struct.pack('<H', len(p)) + p for p in sound))
        all_of.append({'say': line['say'], 'voice': names.index(line['voice']), 'hz': round(high[line['take']], 1), 'at': at, 'bytes': size, 'samples': last})
        seconds += last / RATE
    voices = [{'name': name, 'hz': round(usual(folder, [line for line in lines if line['voice'] == name]), 1)} for name in names]
    with_holes = sorted({tuple(HOLE.split(line.text)) for line, _ in spoken() if HOLE.search(line.text)})
    text = json.dumps({**head, 'voices': voices, 'takes': all_of, 'holes': with_holes}, ensure_ascii=False).encode()
    to.write_bytes(b'VOICES 1' + struct.pack('<I', len(text)) + text + body)
    size = to.stat().st_size
    print(f'{to}: {len(all_of)} lines, {seconds:.0f} s, {size / 1000:.0f} kB, {size / seconds * 3600 / 1e6:.1f} MB for an hour')
    print(', '.join(f"{v['name']} {v['hz']:.0f} Hz" for v in voices))
    print('takes:', ', '.join(f'{take} {hz:.0f}' for take, hz in high.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('do', choices=['list', 'look', 'hear', 'record', 'cut', 'check', 'bank'])
    parser.add_argument('folder', type=Path, nargs='?')
    parser.add_argument('rest', nargs='*')
    parser.add_argument('--all', action='store_true', help='all lines and not only the pilot')
    parser.add_argument('--only', nargs='+')
    args = parser.parse_args()
    if args.do != 'list' and not args.folder:
        parser.error('a folder')
    folder = args.folder and args.folder.resolve()
    {'list': lambda: listed(args.all, folder), 'look': lambda: look(folder), 'hear': lambda: hear(folder, args.rest),
     'record': lambda: record(folder, args.only, args.all), 'cut': lambda: cut(folder), 'check': lambda: check(folder),
     'bank': lambda: bank(folder, Path(args.rest[0]))}[args.do]()
