"""Somebody who does not know what it is listens to recordings and answers.

    listen.py words FILE...              what is said in each, word for word
    listen.py judge QUESTION.txt FILE... one question about all of them, by their numbers

The files are copied under numbers, so that no name gives anything away. It goes
through ask.py to a model that can hear, and nothing is played aloud.
"""
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ask import listen  # noqa: E402

HEAR = """In this folder are the recordings {names}. Listen to {all}: in Code Mode run
openssl base64 -A -in NAME with tools.exec_command (max_output_tokens 5000000), never print it yourself, and pass the text to
audio({{type:"audio",mimeType:"audio/wav",data}}). Judge by ear alone and measure nothing. If you could not hear them, say only that.

"""


def ask(question, files, folder=None):
    """The answer to a question about these files, which are 1.wav, 2.wav and so on."""
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as at:
        at = Path(at)
        names = [f'{n}.wav' for n in range(1, len(files) + 1)]
        for file, name in zip(files, names):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(file), '-ac', '1', '-ar', '24000', '-map_metadata', '-1',
                            '-c:a', 'pcm_s16le', str(at / name)], check=True)
        text = HEAR.format(names=', '.join(names), all='it' if len(names) == 1 else 'each of them, one after the other') + question
        return listen(at, text)


def words(files, folder=None, at_once=8):
    """What is said in each file, by somebody who has not read it."""
    files = list(files)
    question = ('Write down word for word what is said in each, in English, with its number and nothing else, one line each, such as '
                '"3: Good morrow." Do not mend what sounds wrong or cut off. Write it as you hear it.')
    out = {}

    def some(part):
        answer = ask(question, part, folder)
        found = dict(re.findall(r'^\W*(\d+)(?:\.wav)?\W*:\s*(.*)$', answer, re.M))
        return {file: found.get(str(n), '') for n, file in enumerate(part, 1)}

    with ThreadPoolExecutor(3) as pool:
        for found in pool.map(some, [files[i:i + at_once] for i in range(0, len(files), at_once)]):
            out |= found
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1] == 'words':
        for file, said in words(sys.argv[2:]).items():
            print(f'{Path(file).name}: {said}')
    else:
        print(ask(Path(sys.argv[2]).read_text(encoding='utf-8'), sys.argv[3:]))
