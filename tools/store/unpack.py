"""Bring a package of tools/store/pack.py back, or look whether it is whole.

    python tools/store/unpack.py PACKAGE_FOLDER TARGET [--old OLD_PACKAGE ...] [--threads 4]
    python tools/store/unpack.py PACKAGE_FOLDER [TARGET] --check [--old OLD_PACKAGE ...]

Every file gets its bytes and its date again, true to 100 nanoseconds, for the game knows the near
forms of a crowd by it. Large files that are equal and have the same date become one file with
several names where the drive can do that. A file that is there already, with the right bytes, stays.

With --check nothing is written. Every byte of the package is unpacked and held against the SHA-256
of its block and of its file. If TARGET is there, its files are read and compared as well.

An update (pack.py --since) has only the blocks that the package before it lacks. Name that one with
--old, and those before it, or lay all of them into one folder."""
import argparse
import hashlib
import os
import sys
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import blocks

LINKED = 1 << 16                 # bytes from which equal files share their place on the drive


class Store:
    """The packs of a package and of those before it."""

    def __init__(self, folder, old=()):
        self.told = blocks.read_list(folder)
        self.packs = []
        for name in self.told['packs']:
            if PurePosixPath(name).name != name or '\\' in name or ':' in name:
                raise blocks.Damaged(f'{name} is no name for a pack')
            at = next((p for f in (folder, *old) if (p := Path(f)/'store'/name).is_file()), None)
            if at is None:
                raise blocks.Damaged(f'the pack {name} is missing')
            self.packs.append(at)

    def read(self, number):
        """One block, unpacked and true."""
        digest, pack, at, long, size, kind, width = self.told['blocks'][number]
        with self.packs[pack].open('rb') as file:
            file.seek(at)
            packed = file.read(long)
        where = f'block {number} in {self.packs[pack].name}'
        try:
            data = blocks.undo(kind, width, packed, size)
        except (blocks.Damaged, ValueError) as reason:
            raise blocks.Damaged(f'{where}: {reason}') from reason
        if len(data) != size or blocks.mark(data) != digest:
            raise blocks.Damaged(f'{where} has other bytes than it should')
        return data


def inside(target, name):
    """Where a file goes. None may leave the folder."""
    parts = PurePosixPath(name).parts
    if not parts or name.startswith('/') or any(p == '..' or ':' in p or '\\' in p for p in parts):
        raise blocks.Damaged(f'{name} leads out of the folder')
    return Path(target, *parts)


def contents(pool, store, file, kept):
    """The pieces of a file in their order. Blocks that come again soon are kept for a while."""
    def piece(entry):
        number, low = entry if isinstance(entry, list) else (entry, None)
        data = kept.get(number)
        if data is None:
            data = store.read(number)
        return number, data, data if low is None else blocks.raised(data, low)
    for number, data, out in pool.map(piece, file['blocks'], buffersize=12):
        kept[number] = data
        if len(kept) > 16:
            kept.popitem(last=False)
        yield out


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def holds(path, file):
    return path.is_file() and path.stat().st_size == file['size'] and digest(path) == file['sha256']


def check(package, target=None, old=(), threads=4, say=print):
    """What is wrong with a package, and with the folder that came of it. An empty list if nothing is."""
    began, wrong, read, kept = time.time(), [], 0, OrderedDict()
    store = Store(package, old)
    with ThreadPoolExecutor(threads) as pool:
        for file in store.told['files']:
            all_, size = hashlib.sha256(), 0
            try:
                inside('.', file['path'])
                for data in contents(pool, store, file, kept):
                    all_.update(data)
                    size += len(data)
                if (size, all_.hexdigest()) != (file['size'], file['sha256']):
                    raise blocks.Damaged('its blocks do not make the file')
            except blocks.Damaged as reason:
                wrong.append(f"{file['path']}: {reason}")
            read += size
    say(f"{len(store.told['files'])} files, {read/1e9:.3f} GB unpacked and compared, {len(wrong)} damaged ({time.time()-began:.0f} s)")
    if target and Path(target).is_dir():
        before = len(wrong)
        for file in store.told['files']:
            path = inside(target, file['path'])
            if not holds(path, file):
                wrong.append(f'{path}: missing or changed')
            elif path.stat().st_mtime_ns//100*100 != file['date']:
                wrong.append(f'{path}: another date')
        say(f'{target}: {len(wrong)-before} files are not as they should be')
    return wrong


def unpack(package, target, old=(), threads=4, say=print):
    """All files into a folder."""
    began, kept, known, wrote, linked = time.time(), OrderedDict(), {}, 0, 0
    store = Store(package, old)
    with ThreadPoolExecutor(threads) as pool:
        for file in store.told['files']:
            path, key = inside(target, file['path']), (file['sha256'], file['date'])
            twin = known.get(key) if file['size'] >= LINKED else None
            path.parent.mkdir(parents=True, exist_ok=True)
            if not holds(path, file):
                draft = path.with_name(path.name+'.part')
                draft.unlink(missing_ok=True)
                try:
                    if twin is None:
                        raise OSError
                    os.link(twin, draft)
                    linked += file['size']
                except OSError:
                    all_ = hashlib.sha256()
                    try:
                        with draft.open('wb') as out:
                            for data in contents(pool, store, file, kept):
                                all_.update(data)
                                out.write(data)
                        if all_.hexdigest() != file['sha256']:
                            raise blocks.Damaged('its blocks do not make the file')
                    except blocks.Damaged as reason:
                        draft.unlink()
                        raise blocks.Damaged(f"{file['path']}: {reason}") from None
                    wrote += file['size']
                draft.replace(path)
            os.utime(path, ns=(file['date'], file['date']))
            known.setdefault(key, path)
    say(f"{len(store.told['files'])} files in {target}: {wrote/1e9:.3f} GB written, {linked/1e9:.3f} GB are second names ({time.time()-began:.0f} s)")


def main():
    it = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    it.add_argument('package')
    it.add_argument('target', nargs='?')
    it.add_argument('--check', action='store_true')
    it.add_argument('--old', nargs='+', default=[])
    it.add_argument('--threads', type=int, default=4)
    a = it.parse_args()
    try:
        if a.check:
            wrong = check(a.package, a.target, a.old, a.threads)
            print('\n'.join(wrong))
            sys.exit(bool(wrong))
        if not a.target:
            it.error('where to?')
        unpack(a.package, a.target, a.old, a.threads)
    except (blocks.Damaged, FileNotFoundError) as reason:
        sys.exit(f'damaged: {reason}')


if __name__ == '__main__':
    main()
