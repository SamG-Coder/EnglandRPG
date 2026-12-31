"""Have Codex make takes of the recipe with the Sound plugin of OpenAI.

An optional authoring step that needs Codex, signed in, with that plugin. Each
take is submitted once and counts against the allowance of the account. The
links to the finished files are signed. They go straight to the helper of the
plugin that saves them, and are neither printed nor kept.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ASK = """Use the Sound plugin. Call generate_audio exactly once for each entry of this JSON, with exactly
these arguments, one after the other. Poll get_audio_result only while a take is pending, as the tool
says. Never submit a take twice, never rephrase one, and never retry one that is blocked or has failed.
Run no shell commands and save nothing yourself, as the caller takes the files from the results. At the
end answer with one line for each entry: its name and done, blocked or failed.

"""


def arguments(take):
    given = {'seconds': take['seconds'], 'caption': {'description': take['description']}, 'seed': take['seed']}
    if hits := take.get('hits'):
        starts = [hits['first'] + i * hits['every'] for i in range(hits['count'])]
        given['sections'] = [{'start': round(t, 2), 'end': round(t + .8 * hits['every'], 2),
                              'description': hits['text']} for t in starts]
    return given


def links(result):
    """Every finished recording in the answer of a tool."""
    if isinstance(result, dict):
        if result.get('type') == 'resource_link' and result.get('mimeType') == 'audio/wav':
            yield result
        result = result.values()
    if not isinstance(result, str) and hasattr(result, '__iter__'):
        for part in result:
            yield from links(part)


def save(link, helper, path):
    done = subprocess.run([sys.executable, '-I', str(helper)], cwd=path.parent, input=json.dumps(link) + '\n',
                          capture_output=True, encoding='utf-8')
    if done.returncode:
        raise RuntimeError(f'Could not save {path.name}')
    said = done.stdout.strip().splitlines()[-1]
    Path(json.loads(said) if said.startswith('"') else said).rename(path)
    print(f'{path.stem}: {path.stat().st_size} bytes', flush=True)


def saver():
    """The plugin's own way to save a file behind a link."""
    scripts = Path.home() / '.codex/plugins/cache/openai-curated-remote/audiogen'
    return max(scripts.glob('*/skills/generate-audio/scripts/save_track.py'))


def run(folder, text, heard):
    """Has a request done in a folder without a file being written there. `heard`
    gets what each tool was given and what it answered."""
    command = [shutil.which('codex'), 'exec', '--ephemeral', '--no-read-memories', '--skip-git-repo-check',
               '--sandbox', 'read-only', '--json', '--cd', str(folder), '-']
    codex = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             encoding='utf-8')
    codex.stdin.write(text)
    codex.stdin.close()
    for line in codex.stdout:
        event = json.loads(line)
        item = event.get('item') or {}
        if event.get('type') in ('error', 'turn.failed'):
            told = event.get('message') or (event.get('error') or {}).get('message', '')
            print('stopped:', re.sub(r'\S*(://|sediment)\S*', '', told)[:200], flush=True)
        if item.get('result') is not None:
            given = item.get('arguments') or {}
            given = json.loads(given) if isinstance(given, str) else given
            heard(given if isinstance(given, dict) else {}, item['result'])
    return codex.wait()


def listen(folder, text):
    """The answer of somebody who can hear to a request about the files of a
    folder made for it. He has a copy of them there and nothing else."""
    said = Path(folder) / 'said.txt'
    subprocess.run([shutil.which('codex'), 'exec', '--ephemeral', '--no-read-memories', '--skip-git-repo-check',
                    '--sandbox', 'workspace-write', '--cd', str(folder), '-o', str(said), '-'], input=text,
                   encoding='utf-8', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return said.read_text(encoding='utf-8').strip() if said.exists() else 'nothing said'


def ask(takes, output):
    helper = saver()
    output.mkdir(parents=True, exist_ok=True)
    if there := [name for name in takes if (output / f'{name}.wav').exists()]:
        raise FileExistsError(f'Use a fresh folder for {", ".join(there)}')
    wanted = {name: arguments(take) for name, take in takes.items()}

    def heard(given, result):
        name = next((name for name, take in takes.items() if take['seed'] == given.get('seed')), None)
        for link in links(result) if name else ():
            if not (output / f'{name}.wav').exists():
                save(link, helper, output / f'{name}.wav')

    run(output, ASK + json.dumps(wanted, indent=1), heard)
    if missing := [name for name in takes if not (output / f'{name}.wav').exists()]:
        raise SystemExit(f'Not made: {", ".join(missing)}')


if __name__ == '__main__':
    sources = json.loads(Path(__file__).with_name('takes.json').read_text(encoding='utf-8'))['sound']['sources']
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--only', nargs='+', choices=sources, required=True)
    args = parser.parse_args()
    ask({name: sources[name] for name in args.only}, args.output)
