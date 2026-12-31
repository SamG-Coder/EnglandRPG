"""Packs the takes of the display for the game: one channel, Vorbis. pack.py LIBRARY.json TO"""
import json
import subprocess
import sys
from pathlib import Path

library, to = Path(sys.argv[1]), Path(sys.argv[2])
KINDS = {'lift', 'tail', 'whistle', 'boom', 'report', 'crackle', 'sizzle', 'fountain', 'falls', 'bell'}
takes = []
to.mkdir(parents=True, exist_ok=True)
for it in json.loads(library.read_text(encoding='utf-8'))['files']:
    if it['kind'] not in KINDS:
        continue
    file = library.parent/it['file']
    dry = file.parent/'dry'/file.name
    out = to/(file.stem+'.ogg')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(dry if dry.exists() else file), '-ac', '1', '-ar', '48000', '-map_metadata', '-1', '-c:a', 'libvorbis', '-q:a', '4', str(out)], check=True)
    takes.append(dict(kind=it['kind'], size=it['size'], file=out.name))
(to/'takes.json').write_text(json.dumps(takes, indent=1)+'\n', encoding='utf-8', newline='\n')
print(len(takes), 'takes', sum(p.stat().st_size for p in to.iterdir())//1024, 'KiB')
