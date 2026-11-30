"""Package only approved release entries, then stream and verify each archive."""
import shutil
import zipfile
from pathlib import Path
from inventory import sha, dump, ROOT
from verify_checksums import safe, files, manifest, hash_stream


def seal(root, allow, hashes=None):
    names=set(files(root)) - {'checksums.sha256'}
    if names != allow:
        raise ValueError('Unexpected or missing staged entries: ' + repr(sorted(names ^ allow)))
    hashes = hashes or {}
    dest = root / 'checksums.sha256'
    with dest.open('w',encoding='utf-8',newline='\n') as out:
        for name in sorted(allow):
            h = hashes[name] if name in hashes else sha(root/name)
            out.write(f'{h}  {name}\n')


def check_zip(path,root):
    data=(root/'checksums.sha256').read_bytes()
    expected=manifest(data.decode('utf-8'))
    expected['checksums.sha256']=sha(root/'checksums.sha256')
    with zipfile.ZipFile(path) as z:
        members=z.infolist()
        wanted={root.name+'/'+n:n for n in expected}
        if len(members)!=len(wanted) or {safe(i.filename) for i in members} != set(wanted):
            raise ValueError('Unexpected or missing archive entry')
        for member in members:
            with z.open(member) as stream:
                if hash_stream(stream)!=expected[wanted[member.filename]]:
                    raise ValueError('Archive content mismatch: '+member.filename)
    return len(expected)


def make_zip(root,path):
    stage=path.with_suffix('.partial')
    with zipfile.ZipFile(stage,'w',allowZip64=True,compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for name in files(root):
            method=zipfile.ZIP_STORED if Path(name).suffix.lower() in {'.jpg','.jpeg','.png','.xlsx'} else zipfile.ZIP_DEFLATED
            info=zipfile.ZipInfo.from_file(root/name,root.name+'/'+name)
            info.compress_type=method
            with (root/name).open('rb') as src, z.open(info,'w') as dst:
                shutil.copyfileobj(src,dst,length=1024*1024)
    count=check_zip(stage,root)
    h=sha(stage)
    stage.replace(path)
    path.with_name(path.name+'.sha256').write_text(f'{h}  {path.name}\n',encoding='utf-8')
    return dict(filename=path.name,bytes=path.stat().st_size,sha256=h,verified_entries=count)


def packages(output,release,allowed,measured,summary):
    zipdir=output/'dist'
    zipdir.mkdir(exist_ok=True)
    seal(release,allowed,{r['destination']:r['copied_sha256'] for r in measured if r.get('copied_sha256')})
    suffix='-DRAFT' if summary['validation_status']!='passed' else ''
    full=make_zip(release,zipdir/(ROOT+suffix+'.zip'))
    git=output/'github'/'ISL-RS50'
    git.mkdir(parents=True,exist_ok=True)
    image_paths={r['destination'] for r in measured}
    small=allowed-image_paths
    for name in sorted(small):
        dst=git/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(release/name,dst)
    (git/'.gitignore').write_text('/location_field_review.csv\n*.zip\n*.zip.sha256\n/classes/*/images/\n/dist/\n/qa/\n/ISL_RS50_release_build*/\n__pycache__/\n*.py[cod]\n.DS_Store\nThumbs.db\n~$*\n',encoding='utf-8')
    with (git/'README.md').open('a',encoding='utf-8') as out:
        out.write(f"""
## Dataset Download

Download the ISL-RS50 dataset ZIP from Google Drive and extract it. The archive contains all 2,000 original images and the released metadata. Image paths in the metadata are relative to the extracted dataset folder. Use the SHA-256 below to verify the download.

| Version | Full archive | Exact bytes | SHA-256 |
|---|---|---:|---|
| 1.0.0 | `{full['filename']}` | {full['bytes']} | `{full['sha256']}` |
""")
    small.add('.gitignore')
    seal(git,small)
    github=make_zip(git,zipdir/('ISL-RS50-GitHub-v1.0.0'+suffix+'.zip'))
    result=dict(full=full,github=github,full_release_bytes=sum((release/n).stat().st_size for n in files(release)),
                full_release_files=len(allowed)+1)
    dump(output/'qa'/'archives.json',result)
    return result
