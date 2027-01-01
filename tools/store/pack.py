"""One package of everything that a play folder needs, wherever it lies.

    python tools/store/pack.py PLAY_FOLDER PACKAGE_FOLDER [--since OLD_PACKAGE] [--with NAME ...]
                               [--without-demos] [--threads 4]

PLAY_FOLDER holds the program and play.json. That file is read as src/title.rs reads it: its
arguments name places, casts and people, these name others, and every loader in src/ has files
that it looks for beside them. What is found is written into PACKAGE_FOLDER in blocks (blocks.py
tells the format), each of them once. tools/store/unpack.py brings it all back:

    EnglandRPG.exe, play.json, fg-sync/   as they lie in the play folder
    game/         the folder in which the game runs, with casts, crowds and fixtures
    places/NAME/  a place, or a piece of land or rooms, with its trees
    people/NAME/  somebody's body and clothes
    beasts/NAME/  a horse
    dlss/, streamline/   where the program looks for NVIDIA's libraries
    licences/     the credits that belong to the files

play.json and the casts name their files relative to the folder that reads them, so the unpacked
folder can lie anywhere. Everything else stays as it is, byte for byte, and keeps its date: the
game knows the near forms of a crowd by the dates of the files behind them (src/crowd.rs).

licence-open.txt in the package lists what nobody should get before the owner has decided. Of
NVIDIA's libraries nothing is packed unless --with names it: dlss, streamline, dlss5 or all.

--since writes only blocks that an older package does not have, and says how large this update is.
The older folder keeps its packs. Both together are the new package."""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import blocks

PACK = 1 << 30                   # bytes, after which another pack begins
ROOT = Path(__file__).resolve().parents[2]
NEURAL = Path('C:/DLSS5infy/build/bin/Release/nvngx_dlssnr.dll')   # where src/nvidia/runtime.rs looks
LIBRARIES = {
    'dlss': ('ENGLANDRPG_DLSS_DIR', 'dlss', 'NVIDIA DLSS Super Resolution and Ray Reconstruction'),
    'streamline': ('ENGLANDRPG_STREAMLINE_DIR', 'streamline', 'NVIDIA Streamline, Reflex and Frame Generation'),
    'dlss5': ('ENGLANDRPG_DLSSNR', 'dlss', 'NVIDIA DLSS 5 Neural Rendering')}
# Left behind by earlier builds, or by programs that made the files. The game reads none of it.
STALE = re.compile(r'\.before-|\.with-|\.set-aside$|\.(blend\d?|pfm|pdb|draft|lock|part)$')
SCENE = ('bin', 'maps', 'heights', 'land', 'surfaces.json', 'plants.json', 'sounds.json')
TISSUE = ('anatomy.hga', 'clothes.hga', 'armour.hga', 'flesh.hgf', 'shoulders.hgs')
CREDITS = ('MODEL-CREDIT.txt', 'HUMANGENPROC-NOTICES.txt')


def whole(path):
    return Path(os.path.abspath(path))


def same(path):
    return os.path.normcase(whole(path))


def species(text):
    return [n.decode() for n in dict.fromkeys(re.findall(rb'"species"\s*:\s*"([^"]+)"', text))]


class Needed:
    """Every file that the game needs, by the place where it will lie."""

    def __init__(self, play, demos=True, program=None):
        self.play, self.files, self.folders, self.taken = whole(play), {}, {}, {}
        self.missing, self.dropped, self.seen = [], [], set()
        told = json.loads((self.play/'play.json').read_text(encoding='utf8'))
        self.game = whole(self.play/told['folder'])
        self.folders[same(self.game)] = 'game'
        self.env = dict(told.get('env', {}))
        programs = [p for p in self.play.glob('*.exe') if not STALE.search(p.name)]
        if len(programs) != 1:
            raise SystemExit(f'{self.play} has to hold one program, not {len(programs)}')
        program = whole(program or programs[0])
        self.must(program, programs[0].name)
        # What the program needs of Windows that is not on every computer, such as the C++ runtime.
        for path in program.parent.glob('*.dll'):
            self.add(path, path.name)
        for path in [*(self.play/'fg-sync').glob('*'), self.play/'voices.bank']:
            if path.is_file():
                self.add(path, path.relative_to(self.play).as_posix())
        for path in sorted(self.game.rglob('*')):
            if path.is_file() and not STALE.search(path.relative_to(self.game).as_posix()):
                self.add(path, 'game/'+path.relative_to(self.game).as_posix())
        told['folder'] = 'game'
        told['env'] = {k: v for k, v in self.env.items() if not blocks.is_private(v.encode())}
        self.dropped += [f'{k} in play.json' for k in self.env if k not in told['env']]
        # A folder is called after the place that play.json names there, whatever else lies in it.
        for path in (whole(self.game/arg) for arg in told['village'] if arg.endswith('.json')):
            if path.with_suffix('.bin').is_file() and not self.inside(path):
                self.folder(path, 'places', path.stem)
        told['village'] = self.args(told['village'])
        for name in sorted(self.game.glob('*.json')):
            if 'game/'+name.name in self.files:
                self.any(name)
        if not demos:
            told.pop('demos', None)
        for one in told.get('demos', [])+told.get('begins', []):
            one['args'] = self.args(one.get('args', []))
            if 'picture' in one:
                one['picture'] = self.named(one['picture'])
        self.write('play.json', told, self.play/'play.json')
        for path in (ROOT/'LICENSE', ROOT/'NOTICE.md'):
            if path.is_file():
                self.add(path, 'licences/'+path.name)

    def add(self, path, target):
        """One file, or nothing if it is not there."""
        path = whole(path)
        if not path.is_file():
            return False
        if same(self.files.setdefault(target, (path, None))[0]) != same(path):
            raise SystemExit(f'two files for {target}')
        return True

    def write(self, target, told, like):
        text = json.dumps(told, indent=1, ensure_ascii=False)+'\n'
        self.files[target] = (whole(like), text.encode())

    def must(self, path, target):
        if not self.add(path, target):
            self.missing.append(target)

    def folder(self, path, kind, name):
        """Where the folder of this file goes. All that lies in it stays together."""
        key = same(path.parent)
        if key not in self.folders:
            name = re.sub(r'[^a-z0-9-]+', '-', name.lower()).strip('-') or 'one'
            free = (f'{kind}/{name}'+(f'-{n}' if n > 1 else '') for n in range(1, 10000))
            self.folders[key] = next(f for f in free if f not in self.taken)
            self.taken[self.folders[key]] = key
        return self.folders[key]

    def args(self, args):
        out = []
        for before, arg in zip([None, *args], args):
            if before == '--live-state':
                # The game writes this one. What one player did there is nobody else's.
                name = self.inside(whole(self.game/arg)) or 'game/'+Path(arg).name
                self.files.pop(name, None)
                out.append(os.path.relpath(name, 'game').replace('\\', '/'))
            else:
                out.append(self.named(arg) if re.search(r'[\\/]|\.(json|treegen|png|bin)$', arg) else arg)
        return out

    def inside(self, path):
        """Where something in the folder of the game goes, and nothing for all else."""
        if same(path).startswith(same(self.game)+os.sep):
            return 'game/'+Path(path).relative_to(self.game).as_posix()
        return None

    def named(self, name):
        """How the game will find the file that it calls `name` today, seen from its own folder."""
        path = whole(self.game/name)
        if not path.is_file():
            self.missing.append(f'play.json names {path.name}')
            return path.name
        return os.path.relpath(self.any(path), 'game').replace('\\', '/')

    def any(self, path):
        """Take a file with all that the game looks for beside it. Returns where it goes."""
        path, stem = whole(path), path.name.split('.')[0]
        here = self.inside(path)
        known = self.folders.get(same(path.parent)) if here is None else here.rsplit('/', 1)[0]
        plain = path.suffix != '.json' or path.stat().st_size >= 1 << 22
        told = {} if plain else json.loads(path.read_text(encoding='utf8'))
        told = told if isinstance(told, dict) else {}
        items = told.get('items') if isinstance(told.get('items'), list) else []
        if path.name.endswith('.plants.json') or path.with_suffix('.bin').is_file():
            folder = known or self.folder(path, 'places', stem)
            how = self.scene
        elif items and 'slot' in items[0]:
            folder, how = known or self.folder(path, 'people', path.parent.name), self.body
        elif items and 'asset' in items[0]:
            folder, how = known or self.folder(path, 'beasts', path.parent.name), self.horse
        elif isinstance(told.get('men'), list):
            folder, how = known or 'game', self.cast
        else:
            folder, how = known or 'game', None
        target = f'{folder}/{path.name}'
        if target not in self.seen:
            self.seen.add(target)
            self.add(path, target)
            if how:
                how(path, folder, told)
        return target

    def scene(self, path, folder, told):
        stem = path.name.removesuffix('.plants.json').removesuffix('.json')
        beside = path.with_name(stem+'.json')
        self.must(beside, f'{folder}/{beside.name}')
        for end in SCENE:
            self.add(path.with_name(f'{stem}.{end}'), f'{folder}/{stem}.{end}')
        if path.with_name(stem+'.sounds.json').is_file():
            for sound in sorted((path.parent/'sounds').glob('*.ogg')):
                self.add(sound, f'{folder}/sounds/{sound.name}')
        text = beside.read_bytes() if beside.is_file() else b''
        charts = re.search(rb'"charts"\s*:\s*\[([^\]]*)\]', text)
        for chart in re.findall(r'"([^"]+)"', charts[1].decode()) if charts else []:
            self.must(path.with_name(f'{chart}.maps'), f'{folder}/{chart}.maps')
        # What is added to a place takes its plants from the trees of that place.
        need = self.add if re.search(rb'"bare"\s*:', text) else self.must
        for name in dict.fromkeys(species(text)+(species(path.read_bytes()) if path != beside else [])):
            need(path.parent/'trees'/f'{name}.treegen', f'{folder}/trees/{name}.treegen')

    def body(self, path, folder, told):
        here = path.parent
        for item in told['items']:
            self.must(here/f"{item['asset']}.bin", f"{folder}/{item['asset']}.bin")
            for end in ('cloth', 'cover'):
                self.add(here/f"{item['asset']}.{end}", f"{folder}/{item['asset']}.{end}")
            chart = item.get('swatch') or (item['asset'] if item.get('surface') else None)
            if chart:
                self.must(here/f'{chart}.maps', f'{folder}/{chart}.maps')
        for name in TISSUE:
            self.add(here/name, f'{folder}/{name}')
        for name in CREDITS:
            if (here/name).is_file():
                self.credit(here/name)

    def credit(self, path):
        """The same words come with many people. One copy of them is enough."""
        n, text = 1, path.read_bytes()
        while True:
            target = f'licences/{path.stem}{"-"+str(n) if n > 1 else ""}{path.suffix}'
            if target not in self.files:
                return self.add(path, target)
            if self.files[target][0].read_bytes() == text:
                return True
            n += 1

    def horse(self, path, folder, told):
        here = path.parent
        for item in told['items']:
            names = [f"{item['asset']}.bin", f"{item['asset']}.hold"]
            names += [f"{item['tint']}.tint"] if item.get('tint') else []
            names += [f'{c}.maps' for c in {item.get('chart'), *(s.get('chart') for s in item['sections'])} if c]
            for name in sorted(names):
                self.must(here/name, f'{folder}/{name}')

    def cast(self, path, folder, told):
        """A cast names its people as seen from itself."""
        def seen(name):
            file = whole(path.parent/name)
            if not file.is_file():
                self.missing.append(f'{path.name} names {file.name}')
                return file.name
            return os.path.relpath(self.any(file), folder).replace('\\', '/')
        for one in told['men']+told.get('beasts', []):
            one['body'] = seen(one['body'])
        for key in ('yard', 'rooms'):
            if told.get(key):
                told[key] = seen(told[key])
        if told.get('land'):
            told['land'] = [seen(name) for name in told['land']]
        self.write(f'{folder}/{path.name}', told, path)

    def libraries(self, wanted):
        """NVIDIA's files: those that are wanted come along. Returns the lines about all of them."""
        lines = []
        for group, (key, folder, what) in LIBRARIES.items():
            at = Path(self.env[key]) if key in self.env else NEURAL if group == 'dlss5' else self.play/folder
            at = at if at.is_absolute() else self.game/at
            files = [at] if at.is_file() else sorted(at.glob('*.dll')) if at.is_dir() else []
            took = group in wanted or 'all' in wanted
            for file in files:
                if took:
                    self.add(file, f'{folder}/{file.name}')
                lines.append((took, f'{folder}/{file.name}', file.stat().st_size, what))
        return lines


def licences(lines, files):
    """What the owner has to decide, in words."""
    out = ['Files that need a decision before this package goes to anybody.', '']
    for took in (False, True):
        some = [line for line in lines if line[0] == took]
        if some:
            out += ['In this package, because it was asked for:' if took else 'Left out of this package. They belong here, and without DLSS the game does not start:', '']
            out += [f'  {name:36}{size/1e6:8.1f} MB  {what}' for _, name, size, what in some]
            out += ['', "  NVIDIA's own terms apply to them, not the licence of this project (NOTICE.md).", '']
    credits_ = sorted(f for f in files if f.startswith('licences/') and not f.endswith(('LICENSE', 'NOTICE.md')))
    if credits_:
        bodies = len({f.rsplit('/', 1)[0] for f in files if f.startswith('people/')})
        out += ['In this package, with terms of their own:', '',
                f'  people/ ({bodies} bodies)', '', '  Their anatomy was adapted from HumanGenProc, BodyParts3D and Z-Anatomy. The credits in',
                '  licences/ name CC BY-SA 4.0 for the adapted model: name the authors, say what was changed,',
                '  and pass the adapted model on under the same terms.', '']
    return '\n'.join(out)+'\n'


class Writer:
    """Packs in a folder. A group of files has its own ones, so a change stays where it belongs."""

    def __init__(self, folder, old):
        self.folder, self.old = folder, old
        self.known = {row[0]: [row[0], old['packs'][row[1]], *row[2:]] for row in old['blocks']} if old else {}
        self.used = set(old['packs']) if old else set()
        self.rows, self.numbers, self.file, self.name, self.group, self.at = [], {}, None, None, None, 0
        self.fresh = self.old_bytes = self.seen = 0

    def open(self, group):
        self.close()
        n = next(n for n in range(1, 10000) if f'{group}-{n}.pack' not in self.used)
        self.name, self.group, self.at = f'{group}-{n}.pack', group, 0
        self.used.add(self.name)
        self.file = (self.folder/'store'/self.name).open('xb')

    def close(self):
        if self.file:
            self.file.close()
            self.file = None

    def put(self, group, digest, size, made):
        """The number of a block. `made` is nothing for one that is there already."""
        if digest not in self.numbers:
            if digest in self.known:
                row = self.known[digest]
                self.old_bytes += row[3]
            else:
                kind, width, packed = made
                if self.file is None or group != self.group or self.at+len(packed) > PACK:
                    self.open(group)
                row = [digest, self.name, self.at, len(packed), size, kind, width]
                self.file.write(packed)
                self.at += len(packed)
                self.fresh += len(packed)
            self.numbers[digest] = len(self.rows)
            self.rows.append(row)
        return self.numbers[digest]


def group(target):
    """The packs that a file belongs to."""
    parts = target.split('/')
    return '-'.join(parts[:2]) if parts[0] == 'places' and len(parts) > 2 else parts[0] if len(parts) > 1 else 'program'


def packed(pool, writer, target, source, text):
    """One file. Returns its line in the list."""
    before = source.stat()
    size = len(text) if text is not None else before.st_size
    pieces = blocks.cut(source, size) if text is None else [(size, 1, False)]
    all_ = hashlib.sha256()
    look = Path(target).suffix in ('.json', '.txt', '.md', '.exe') or text is not None
    private = False

    def read():
        nonlocal private
        file = source.open('rb') if text is None else None
        for bytes_, width, steps in pieces:
            data = file.read(bytes_) if file else text
            all_.update(data)
            private |= look and blocks.is_private(data)
            yield data, width, steps
        if file:
            file.close()

    def work(piece):
        data, width, steps = piece
        low = None
        if steps:
            data, low = blocks.lowered(data)
        digest = blocks.mark(data)
        there = digest in writer.numbers or digest in writer.known
        return digest, len(data), low, None if there else blocks.pack(data, width, steps)
    numbers = []
    for digest, bytes_, low, made in pool.map(work, read(), buffersize=12):
        number = writer.put(group(target), digest, bytes_, made)
        numbers.append([number, low] if low is not None else number)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise SystemExit(f'{source} has changed while it was packed')
    writer.seen += size
    return dict(path=target, size=size, sha256=all_.hexdigest(), date=before.st_mtime_ns//100*100, blocks=numbers), private


def make(play, folder, since=None, with_=(), demos=True, threads=4, say=print, program=None):
    """The package. Returns its list and a few numbers."""
    folder, began = Path(folder), time.time()
    if folder.exists() and any(folder.iterdir()):
        raise SystemExit(f'{folder} is not empty')
    old = blocks.read_list(since) if since else None
    need = Needed(play, demos, program)
    lines = need.libraries(with_)
    if need.missing:
        raise SystemExit('missing:\n  '+'\n  '.join(need.missing))
    (folder/'store').mkdir(parents=True)
    writer, files, private, sizes = Writer(folder, old), [], [], defaultdict(lambda: [0, 0])
    with ThreadPoolExecutor(threads) as pool:
        for target in sorted(need.files, key=lambda t: (group(t), t)):
            fresh = writer.fresh
            line, is_private = packed(pool, writer, target, *need.files[target])
            files.append(line)
            private += [target] if is_private else []
            sum_ = sizes[group(target)]
            sum_[0] += line['size']
            sum_[1] += writer.fresh-fresh
    writer.close()
    names = sorted({row[1] for row in writer.rows})
    told = dict(version=blocks.VERSION, packs=names, blocks=[[r[0], names.index(r[1]), *r[2:]] for r in writer.rows], files=files)
    (folder/'licence-open.txt').write_text(licences(lines, need.files), encoding='utf8')
    draft = folder/'list.part'
    draft.write_text(json.dumps(told, separators=(',', ':')), encoding='utf8')
    draft.replace(folder/'list.json')
    list_ = (folder/'list.json').stat().st_size
    for name, (size, new) in sorted(sizes.items(), key=lambda s: -s[1][0]):
        say(f'{name:24}{size/1e9:9.3f} GB  new {new/1e9:7.3f} GB')
    say(f'{len(files)} files, {writer.seen/1e9:.3f} GB, in {len(writer.rows)} blocks: {(writer.fresh+list_)/1e9:.3f} GB written, {list_/1e6:.1f} MB of it the list ({time.time()-began:.0f} s)')
    if old:
        kept = sum(row[3] for row in old['blocks'])
        say(f'update: {(writer.fresh+list_)/1e6:.1f} MB to fetch. {writer.old_bytes/1e6:.1f} MB stay as they are, {(kept-writer.old_bytes)/1e6:.1f} MB of the old package are not used any more')
    for name in need.dropped:
        say(f'not taken along, it names a folder of this computer: {name}')
    for name in private:
        say(f'NAMES A FOLDER OF THIS COMPUTER inside: {name}')
    for took, name, size, what in lines:
        say(f'{"with" if took else "without"} {name} ({size/1e6:.1f} MB, {what}), see licence-open.txt')
    return told, dict(written=writer.fresh+list_, read=writer.seen, private=private)


def main():
    it = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    it.add_argument('play')
    it.add_argument('package')
    it.add_argument('--since')
    it.add_argument('--with', dest='with_', nargs='+', default=[], choices=[*LIBRARIES, 'all'])
    it.add_argument('--without-demos', action='store_true')
    it.add_argument('--program', help='a build for other computers, in place of the one in the play folder, with the .dll files beside it')
    it.add_argument('--threads', type=int, default=4)
    a = it.parse_args()
    try:
        make(a.play, a.package, a.since, a.with_, not a.without_demos, a.threads, lambda line: print(line, flush=True), a.program)
    except blocks.Damaged as reason:
        sys.exit(f'damaged: {reason}')


if __name__ == '__main__':
    main()
