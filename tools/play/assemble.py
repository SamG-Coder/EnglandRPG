"""Put a play folder together from finished people and finished places.

    python tools/play/assemble.py PEOPLE_FOLDER PLACES_FOLDER TARGET [--also FOLDER ...]
                                  [--program EnglandRPG.exe] [--crowds] [--without-demos]
    python tools/play/assemble.py PEOPLE_FOLDER PLACES_FOLDER PLAY_FOLDER --check
    python tools/play/assemble.py --records

people.json beside this file says who stands in which cast and whose body he has, places.json where
each place lies and with what the game is started. Both name their files below PEOPLE_FOLDER and
PLACES_FOLDER. What is not there is looked for in the folders after --also.

Written are TARGET/play.json, the casts and the fixtures in TARGET/game. People and places stay
where they are, and the files name them as seen from TARGET/game. tools/store/pack.py makes one
package of all that they need.

--program copies the game and the folder fg-sync beside it. --crowds lets that game write the near
forms of the large casts, without a window. Without this switch nothing is started.

--check writes nothing. It holds what would be written against a play folder that exists and lists
every difference. --records says of how many people and places the commands are on record, and which
programs they name that are not in this repository. docs/whole-game.md has the whole way."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent/'store'))
from pack import STALE, same, whole  # noqa: E402

PROGRAM = 'EnglandRPG.exe'
ONE, MANY = ('yard', 'rooms'), ('men', 'beasts')
TOKEN = re.compile(r'<(scene|plants|body|place) ([^>]+)>')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def body(name):
    """A folder has its resident.json. A horse is named by his own file."""
    return name if name.endswith('.json') else f'{name}/resident.json'


class Play:
    """What a play folder has to hold, worked out without writing anything."""

    def __init__(self, people, places, target, also=(), lists=HERE, demos=True, fixtures=ROOT/'fixtures'):
        self.people, self.places = load(Path(lists)/'people.json'), load(Path(lists)/'places.json')
        self.roots = dict(people=[whole(people), *map(whole, also)], places=[whole(places), *map(whole, also)])
        self.target, self.missing = whole(target), []
        self.game = self.target/'game'
        self.fixtures = {f'game/fixtures/{p.relative_to(fixtures).as_posix()}': p for p in sorted(Path(fixtures).rglob('*')) if p.is_file() and not STALE.search(p.name)}
        self.casts = {name: self.cast(cast) for name, cast in self.people['casts'].items()}
        start = self.places['start']
        self.play = dict(folder='game', env={}, village=self.args(start['village']))
        if demos:
            self.play['demos'] = [demo | dict(args=self.args(demo['args'])) for demo in start.get('demos', [])]

    def seen(self, kind, name):
        """How the game finds a file of a person or a place from its own folder."""
        path = next((p for root in self.roots[kind] if (p := root/name).is_file()), None)
        if path is None:
            path = self.roots[kind][0]/name
            self.missing += [name] if name not in self.missing else []
        try:
            return os.path.relpath(path, self.game).replace('\\', '/')
        except ValueError:
            return path.as_posix()              # another drive

    def cast(self, told):
        out = dict(version=1)
        out |= {key: self.seen('places', told[key]) for key in ONE if key in told}
        out |= {key: [one | dict(body=self.seen('people', body(one['body']))) for one in told[key]] for key in MANY if key in told}
        if 'land' in told:
            out['land'] = [self.seen('places', name) for name in told['land']]
        return out

    def args(self, args):
        out = []
        for arg in args:
            token = TOKEN.fullmatch(arg)
            if not token:
                out.append(arg)
                continue
            kind, name = token.groups()
            if kind == 'body':
                out.append(self.seen('people', body(name)))
                continue
            place = self.places['places'][name]
            scene = self.seen('places', place['plants' if kind == 'plants' else 'scene'])
            out += ['--place', name, scene, f"{place['cast']}.json"] if kind == 'place' else [scene]
        return out

    def write(self, program=None, say=print):
        if self.missing:
            raise SystemExit('missing:\n  '+'\n  '.join(self.missing))
        for name, path in self.fixtures.items():
            file = self.target/name
            if not file.is_file() or file.read_bytes() != path.read_bytes():
                file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, file)
        self.game.mkdir(parents=True, exist_ok=True)
        for name, told in [*((f'game/{n}.json', c) for n, c in self.casts.items()), ('play.json', self.play)]:
            text, file = json.dumps(told, ensure_ascii=False, indent=1)+'\n', self.target/name
            if not file.is_file() or file.read_text(encoding='utf8') != text:
                file.write_text(text, encoding='utf8', newline='\n')
        if program:
            shutil.copy2(program, self.target/PROGRAM)
            if (beside := Path(program).with_name('fg-sync')).is_dir():
                shutil.copytree(beside, self.target/'fg-sync', dirs_exist_ok=True)
        say(f'{len(self.casts)} casts and {len(self.fixtures)} fixtures in {self.target}')

    def crowds(self, say=print):
        """Let the game write down the near forms of whoever fills a street."""
        for name in self.people['crowds']:
            subprocess.run([self.target/PROGRAM, f'{name}.json', '--pack-crowd'], cwd=self.game, check=True)
            say(f'{name}.crowd')

    def check(self):
        """How a play folder that exists differs from this, one line for each difference."""
        if not (self.target/'play.json').is_file():
            return [f'{self.target} has no play.json']
        there, out = load(self.target/'play.json'), [f'{name} is nowhere' for name in self.missing]
        game = whole(self.target/there.get('folder', 'game'))
        if same(game) != same(self.game):
            out.append(f"play.json: the game runs in {there.get('folder')}, here in game")

        def real(name):
            """The same file under any name, and everything else as it is."""
            return same(game/name) if isinstance(name, str) and re.search(r'[\\/]|\.json$', name) else name

        def both(where, mine, other):
            mine, other = list(map(real, mine)), list(map(real, other))
            if mine != other:
                out.extend([f'{where}: only here {Path(x).name if os.path.isabs(x) else x}' for x in mine if x not in other]
                           + [f'{where}: only there {Path(x).name if os.path.isabs(x) else x}' for x in other if x not in mine]
                           or [f'{where}: another order, or something twice'])
        out += [f'play.json: {key} is set there, and the program finds its folder without it' for key in there.get('env', {})]
        both('play.json', self.play['village'], there['village'])
        mine, other = ({d['name']: d['args'] for d in told.get('demos', [])} for told in (self.play, there))
        both('demos', mine, other)
        for name in mine.keys() & other.keys():
            both(f'demo {name}', mine[name], other[name])
        for name, cast in self.casts.items():
            if not (game/f'{name}.json').is_file():
                out.append(f'{name}.json is not there')
                continue
            old = load(game/f'{name}.json')
            for key in (*ONE, 'land'):
                a, b = ([x] if isinstance(x, str) else x for x in (cast.get(key, []), old.get(key) or []))
                both(f'{name}.json {key}', a, b)
            for key in MANY:
                a, b = ([(one['who'], real(one['body']), one.get('doubles') or []) for one in told.get(key, [])] for told in (cast, old))
                both(f'{name}.json {key}', [x[0] for x in a], [x[0] for x in b])
                for who, mine_, doubles in a:
                    for _, his, others in (x for x in b if x[0] == who):
                        out += [f'{name}.json: {who} has another body'] if mine_ != his else []
                        out += [f'{name}.json: others look like {who}'] if doubles != others else []
            if name in self.people['crowds'] and not (game/f'{name}.crowd').is_file():
                out.append(f'{name}.crowd is not there')
        has = {p.relative_to(game).as_posix() for p in game.rglob('*') if p.is_file()}
        has = {f'game/{p}' for p in has if not STALE.search(p)}
        for name, path in self.fixtures.items():
            if name not in has:
                out.append(f'{name} is not there')
            elif (game.parent/name).read_bytes() != path.read_bytes():
                out.append(f'{name} has other bytes')
        ours = {*self.fixtures, *(f'game/{n}.{end}' for n in self.casts for end in ('json', 'crowd'))}
        out += [f'{name} is only there' for name in sorted(has-ours)]
        return out+([] if (self.target/PROGRAM).is_file() else [f'{PROGRAM} is not there'])


def records(lists=HERE, root=ROOT):
    """For whom the commands are on record: all of them, only the last ones, or none. And the programs that are missing."""
    people, places = load(Path(lists)/'people.json'), load(Path(lists)/'places.json')
    bodies, sources = people['bodies'], people['sources']
    used = {one['body'] for cast in people['casts'].values() for key in MANY for one in cast.get(key, [])}
    lost = {}

    def whole_way(one):
        if not one.get('made') or 'open' in one:
            return False
        if (name := one.get('from')) is None:
            # It begins with an export, and that needs a design that the public generator knows.
            return 'preset' in one or not {'seed', 'source'} & one.keys()
        return whole_way(sources.get(name) or bodies.get(name.removeprefix('PEOPLE/')) or {})

    def named(who, one):
        for command in one.get('made') or []:
            for program in re.findall(r'tools/[\w/.-]+\.(?:py|mjs|ps1)', command):
                if not (Path(root)/program).is_file():
                    lost.setdefault(program, set()).add(who)
    for who, one in [*bodies.items(), *sources.items(), *places['places'].items(), *places['additions'].items()]:
        named(who, one)
    some = sorted(who for who in used if bodies[who].get('made'))
    every = sorted(who for who in some if whole_way(bodies[who]))
    ground = {**places['places'], **places['additions']}
    return dict(people=len(used), last=some, every=every, none=sorted(used-set(some)), places=len(ground), ground=sorted(n for n, p in ground.items() if p.get('made')), lost=lost)


def main():
    it = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    it.add_argument('folders', nargs='*', metavar='FOLDER')
    it.add_argument('--also', nargs='+', default=[])
    it.add_argument('--program')
    it.add_argument('--crowds', action='store_true')
    it.add_argument('--without-demos', action='store_true')
    it.add_argument('--check', action='store_true')
    it.add_argument('--records', action='store_true')
    a = it.parse_args()
    if a.records:
        r = records()
        print(f"{r['people']} bodies: for {len(r['last'])} the last commands are on record, for {len(r['every'])} all of them. Nothing for: {', '.join(r['none'])}")
        print(f"{r['places']} places and pieces of land: {len(r['ground'])} on record")
        for program, who in sorted(r['lost'].items()):
            print(f'not in this repository: {program}, for {len(who)}')
        return
    if len(a.folders) != 3:
        it.error('PEOPLE_FOLDER, PLACES_FOLDER and TARGET')
    play = Play(*a.folders, also=a.also, demos=not a.without_demos)
    if a.check:
        lines = play.check()
        print('\n'.join(lines) or 'no difference')
        sys.exit(bool(lines))
    if a.crowds and not (a.program or (play.target/PROGRAM).is_file()):
        it.error('--crowds needs the game, see --program')
    play.write(a.program)
    if a.crowds:
        play.crowds()


if __name__ == '__main__':
    main()
