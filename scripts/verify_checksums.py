"""Verify the complete regular-file set and SHA-256 values of an extracted package."""
import argparse
import hashlib
import re
from pathlib import Path, PurePosixPath, PureWindowsPath


def safe(name):
    p = PurePosixPath(name)
    if (not name or p.is_absolute() or '..' in p.parts or str(p) != name or
            PureWindowsPath(name).drive or '\\' in name or any(ord(c)<32 for c in name)):
        raise ValueError('Unsafe path: ' + name)
    return name


def files(root):
    out = []
    for p in root.rglob('*'):
        if p.relative_to(root).parts[0] == '.git':
            continue
        if p.is_symlink():
            raise ValueError('Unexpected symlink: ' + str(p))
        if p.is_file():
            out.append(safe(p.relative_to(root).as_posix()))
    if len({p.casefold() for p in out}) != len(out):
        raise ValueError('Case-insensitive path collision')
    return sorted(out)


def manifest(data):
    values = {}
    for line in data.splitlines():
        h, sep, name = line.partition('  ')
        if not sep or not re.fullmatch('[0-9a-f]{64}',h) or name in values or name == 'checksums.sha256':
            raise ValueError('Invalid or duplicate checksum entry')
        values[safe(name)] = h
    return values


def hash_stream(stream):
    h = hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b''):
        h.update(block)
    return h.hexdigest()


def verify(root):
    expected = manifest((root/'checksums.sha256').read_text('utf-8'))
    actual = set(files(root)) - {'checksums.sha256'}
    if set(expected) != actual:
        raise ValueError(f'Manifest file set differs: {sorted(set(expected)^actual)}')
    for name,wanted in expected.items():
        with (root/name).open('rb') as stream:
            if hash_stream(stream) != wanted:
                raise ValueError('Checksum differs: ' + name)
    return len(expected)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('root',type=Path)
    print('Verified files:',verify(args.parse_args().root))
