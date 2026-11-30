"""Inventory originals and verify untouched image copies. Never write to the source."""
import csv
import hashlib
import io
import json
import os
import re
import shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = 'ISL-RS50-v1.0.0'
from release_scope import WITHHELD, withheld
IMAGE_TYPES = {'.jpg', '.jpeg', '.png'}
NOTES = {'Classes.txt', 'Classes - Copy.txt', 'Countries.txt', 'cX- Copy.xlsx'}


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(chunk)
    return h.hexdigest()


def sha(path):
    with path.open('rb') as stream:
        return digest(stream)


def table(path, rows, fields=None):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def inventory(source):
    items = []
    directories = []
    for base, dirs, files in os.walk(source, followlinks=False):
        dirs.sort()
        base = Path(base)
        for name in list(dirs):
            p = base / name
            if p.is_symlink():
                dirs.remove(name)
                files.append(name)
            elif base == source:
                directories.append(name)
        for name in sorted(files):
            f = base / name
            rel = f.relative_to(source)
            parts = rel.parts
            kind, dest = 'unclassified', None
            if f.is_symlink() or not f.is_file():
                kind = 'unsafe_entry'
            elif name.startswith('~$') or name in {'.DS_Store', 'Thumbs.db', 'desktop.ini'}:
                kind = 'temporary'
            elif len(parts) == 1 and name in NOTES:
                kind = 'project_note'
            elif len(parts) == 2 and f.suffix.lower() in IMAGE_TYPES:
                kind, dest = 'image', f'classes/{parts[0]}/images/{name}'
            elif len(parts) == 2 and f.suffix.lower() in {'.xlsx', '.kml'}:
                kind = 'workbook' if f.suffix.lower() == '.xlsx' else 'class_kml'
                dest = f'classes/{parts[0]}/{name}'
            elif len(parts) >= 3 and parts[1].casefold() == 'kml' and f.suffix.lower() == '.kml':
                kind, dest = 'individual_kml', (Path('individual_kml', parts[0], *parts[2:])).as_posix()
            if kind != 'image' and (parts[0] in WITHHELD or
                                    (kind == 'individual_kml' and withheld(parts[0], f.stem.removeprefix(parts[0])))):
                dest = None
            items.append(dict(path=rel.as_posix(), kind=kind, destination=dest, bytes=f.lstat().st_size,
                              mtime_ns=f.lstat().st_mtime_ns))
    return sorted(directories), items


def prepare(source, output):
    if source == output or source in output.parents or output in source.parents:
        raise ValueError('Source and output must be separate trees')
    if source.is_symlink() or output.is_symlink():
        raise ValueError('Unexpected root symlink')
    classes, files = inventory(source)
    signature = hashlib.sha256(json.dumps([classes, files], sort_keys=True).encode()).hexdigest()
    qa = output / 'qa'
    config = {'source': str(source), 'inventory_sha256': signature}
    if output.exists() and any(output.iterdir()):
        cfg = qa / 'configuration.json'
        if not cfg.is_file() or json.loads(cfg.read_text()) != config:
            raise ValueError('Choose an empty sibling output or an output with matching source inventory')
    qa.mkdir(parents=True, exist_ok=True)
    dump(qa / 'configuration.json', config)
    needed = int(sum(x['bytes'] for x in files) * 2.2) + (256 << 20)
    free = shutil.disk_usage(output).free
    dump(qa / 'inventory.json', dict(source=str(source), classes=classes, files=files,
         required_free_bytes=needed, free_bytes=free))
    if free < needed:
        raise OSError('Insufficient space for release and ZIP with headroom')
    return classes, files


def jpeg_metadata(data):
    """Walk every JPEG segment, including segments after entropy-coded scans."""
    if not data.startswith(b'\xff\xd8'):
        return ['not_jpeg']
    offset, evidence = 2, []
    scan_marker = re.compile(b'\xff+(?![\xff\x00])[^\xd0-\xd7\xff\x00]')
    while offset < len(data):
        if data[offset] != 255:
            return evidence + ['invalid_marker']
        while offset < len(data) and data[offset] == 255:
            offset += 1
        marker = data[offset]
        offset += 1
        if marker == 217:
            return evidence + (['trailing_payload'] if offset != len(data) else [])
        length = int.from_bytes(data[offset:offset + 2], 'big')
        if length < 2 or offset + length > len(data):
            return evidence + ['invalid_length']
        payload = data[offset + 2:offset + length]
        if 224 <= marker <= 239 or marker == 254:
            if marker == 224 and len(payload) == 14 and payload.startswith(b'JFIF\x00') and payload[-2:] == b'\x00\x00':
                evidence.append('JFIF_basic')
            else:
                evidence.append(f'additional_marker_{marker:02x}')
        offset += length
        if marker == 218:
            match = scan_marker.search(data, offset)
            if not match:
                return evidence + ['missing_end']
            offset = match.start()
    return evidence + ['missing_end']


def image_check(item, source, release, copy):
    src = source / item['path']
    target = release / item['destination']
    data = src.read_bytes()
    result = dict(path=item['path'], destination=item['destination'], bytes=len(data),
                  sha256=hashlib.sha256(data).hexdigest(), flags=[])
    markers = jpeg_metadata(data)
    result['metadata_segments'] = markers
    cls = Path(item['path']).parts[0]
    if withheld(cls, src.stem.removeprefix(cls)) and (set(markers) - {'JFIF_basic'} or
                           not re.fullmatch(re.escape(cls) + r'[0-9]+', src.stem, re.I)):
        result['flags'].append('sensitive_image_review_required')
        return result
    if copy and not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as out:
            out.write(data)
    try:
        staged = target.read_bytes()
        result['copied_sha256'] = hashlib.sha256(staged).hexdigest()
        if result['copied_sha256'] != result['sha256']:
            result['flags'].append('image_hash_mismatch')
        with Image.open(io.BytesIO(staged)) as im:
            im.load()
            result.update(width_px=im.width, height_px=im.height, image_format=im.format, image_mode=im.mode)
            if im.size != (3840, 2160):
                result['flags'].append('unexpected_dimensions')
    except (ValueError, OSError) as exc:
        result['flags'].append('image_read_failed')
        result['detail'] = str(exc)
    return result


def images(files, source, release, qa, copy):
    items = [f for f in files if f['kind'] == 'image']
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda f: image_check(f, source, release, copy), items))
    dump(qa / 'image_checks.json', results)
    print('Image checks:', len(results), 'flagged:', sum(bool(r['flags']) for r in results), flush=True)
    return results
