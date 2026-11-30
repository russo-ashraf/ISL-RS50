"""Reconcile measured records and verify resources at their extracted relative paths."""
import json
import re
import shutil
from collections import defaultdict, Counter
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, unquote
from openpyxl import load_workbook

from inventory import WITHHELD, sha, dump
from field_review import PUBLIC_SITE_FIELDS, REVIEW_NAME, safe_sample_fields, write_review
from release_scope import adjusted_resource, withheld, COUNTRY_CORRECTIONS
from records import GEO, PREFIXES, HEADERS, workbook, parse_kml, indexed, key, check_values

FIELDS = ['image_id','original_image_stem','sample_id','class_id','class_name','location_metadata_withheld',
          'image_path','xlsx_path','class_kml_path','individual_kml_path','xlsx_sheet','xlsx_row',
          'class_kml_placemark_name','individual_kml_placemark_name','country',*PUBLIC_SITE_FIELDS,'latitude_deg',
          'longitude_deg','heading_deg_raw','heading_deg_360','reported_altitude_m',
          *(p + '_' + k for p in PREFIXES for k in GEO),'width_px','height_px','image_format','image_mode',
          'file_size_bytes','sha256','validation_flags']


def csv_value(val):
    if val is None:
        return ''
    if isinstance(val, (list,dict,bool)):
        return json.dumps(val, ensure_ascii=False, separators=(',',':'))
    if isinstance(val, str) and (val.lstrip().startswith(('=', '+', '-', '@', "'")) or val.startswith(('\t','\r','\n'))):
        return "'" + val
    return str(val)


class Audit:
    def __init__(self):
        self.issues = []
        self.checks = []
        self.dependencies = []
        self.external = Counter()
        self.deltas = {}
        self.exclusions = []
        self.escaped = []
        self.flags = defaultdict(set)

    def issue(self, severity, code, ref):
        self.issues.append(dict(severity=severity, code=code, item=ref))
        self.flags[ref].add(code)

    def transfer(self, source, rel, release, dest, copy):
        path = release / dest
        if copy and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / rel, path)
        wanted = sha(source / rel)
        actual = sha(path) if path.is_file() else None
        self.checks.append(dict(source=rel, destination=dest, sha256=wanted, staged_sha256=actual))
        if wanted != actual:
            self.issue('error','resource_hash_mismatch',dest)


def check_refs(audit, source, release, entries, parsed, copy):
    names = defaultdict(list)
    for rel in parsed:
        names[Path(rel).name].append(rel)
    extras = []
    for rel, (_, _, refs, style_refs) in parsed.items():
        entry = entries[rel]
        for ref in sorted(set(refs)):
            url = urlsplit(ref)
            if url.scheme in ('https','http') and url.netloc:
                audit.external[url.netloc] += 1
                continue
            part = unquote(url.path)
            if url.scheme or url.netloc or '\\' in part or PurePosixPath(part).is_absolute() or '..' in PurePosixPath(part).parts:
                audit.issue('error','unsafe_resource_reference',rel + ' -> ' + ref)
                continue
            if part:
                target = (Path(rel).parent / part).as_posix()
                if target not in entries:
                    possible = [p for p in names.get(Path(part).name,[]) if Path(p).parts[0] == Path(rel).parts[0]]
                    if len(possible) != 1:
                        audit.issue('error','unresolved_resource',rel + ' -> ' + ref)
                        continue
                    target = possible[0]
            else:
                target = rel
            if url.fragment and target in parsed and unquote(url.fragment) not in parsed[target][1]:
                # A missing style changes marker rendering without changing its geometry.
                style_reference = ref in style_refs
                audit.issue('warning' if style_reference else 'error',
                            'missing_kml_fragment', rel + ' -> ' + ref)
            if part and entry['destination']:
                dest = (Path(entry['destination']).parent / part).as_posix()
                if dest != entries[target]['destination']:
                    extras.append((target,dest))
                audit.dependencies.append(dict(referrer=rel, reference=ref, source=target, destination=dest))
    for target,dest in sorted(set(extras)):
        audit.transfer(source,target,release,dest,copy)
    return {dest for _,dest in extras}


def assemble(classes, files, measured, source, release, qa, copy):
    audit = Audit()
    entries = {f['path']:f for f in files}
    parsed = {}
    reserved = {}
    for f in files:
        rel, dest, kind = f['path'],f['destination'],f['kind']
        if dest:
            if dest.casefold() in reserved:
                raise ValueError('Output path collision: ' + dest)
            reserved[dest.casefold()] = rel
        if kind == 'unsafe_entry':
            audit.issue('error',kind,rel)
        if kind in ('class_kml','individual_kml'):
            parsed[rel] = parse_kml(source / rel, audit.issue)
        if dest and kind != 'image':
            if adjusted_resource(source, f, release / dest, copy):
                audit.checks.append(dict(source=rel, destination=dest, sha256=sha(release / dest),
                                         staged_sha256=sha(release / dest), method='adjusted_release_copy'))
            else:
                audit.transfer(source,rel,release,dest,copy)
        if not dest and kind != 'unclassified':
            audit.exclusions.append({'path':rel,'reason':kind if kind in ('project_note','temporary','unsafe_entry') else 'location_withheld'})
    extras = check_refs(audit,source,release,entries,parsed,copy)
    # Flag meaningful files only after local KML dependency resolution.
    deps = {d['source'] for d in audit.dependencies}
    for f in files:
        if f['kind'] == 'unclassified' and f['path'] not in deps:
            audit.issue('error','unclassified_source_file',f['path'])
    fragment_findings = [i for i in audit.issues if i['code']=='missing_kml_fragment']
    ms = {r['path']:r for r in measured}
    counts = Counter(Path(p).stem for p in ms)
    duplicates = defaultdict(list)
    rows, stats, countries = [], [], Counter()
    field_review = []
    if len(classes) != 50:
        audit.issue('error','unexpected_class_count','dataset')
    for cid, cls in enumerate(classes):
        def report(level, code, trace):
            audit.issue(level,code,cls + '/' + str(trace))
        group = [f for f in files if Path(f['path']).parts[0] == cls]
        by_kind = defaultdict(list)
        for f in group:
            by_kind[f['kind']].append(f)
        books, maps, images = (by_kind[k] for k in ('workbook','class_kml','image'))
        for kind, collection, needed in [('workbook',books,1),('class_kml',maps,1),('image',images,40),
                                          ('individual_kml',by_kind['individual_kml'],40)]:
            if len(collection) != needed:
                report('error','unexpected_' + kind + '_count',str(len(collection)))
        book_rows = [(b,row) for b in books for row in workbook(source / b['path'],report)]
        class_marks = [(f,r) for f in maps for r in parsed[f['path']][0]]
        singles = []
        for f in by_kind['individual_kml']:
            marks = parsed[f['path']][0]
            if len(marks) != 1:
                report('error','individual_placemark_count',f['path'])
                continue
            name_key = key(marks[0]['name'],cls)
            file_key = key(Path(f['path']).stem,cls)
            if file_key is not None and file_key != name_key:
                report('error','individual_name_conflict',f['path'])
                continue
            singles.append((f,marks[0]))
        def mark_key(pair):
            return key(pair[1]['name'],cls), pair[0]['path'] + '#' + str(pair[1]['name'])
        sources = {
            'workbook':indexed(book_rows,lambda x:(key(x[1].get('sample_id'),cls),str(x[1]['xlsx_row'])),'workbook',report),
            'class_kml':indexed(class_marks,mark_key,'class_kml',report),
            'individual_kml':indexed(singles,mark_key,'individual_kml',report)}
        by_image = indexed(images,lambda x:(key(Path(x['path']).stem,cls),x['path']),'image',report)
        for label, idx in sources.items():
            for k in sorted(set(idx)-set(by_image)):
                report('error','orphan_' + label,k)
        dims = Counter()
        for f in sorted(images,key=lambda e:(int(key(Path(e['path']).stem,cls) or '0'),e['path'])):
            rel = f['path']
            stem = Path(rel).stem
            tag = key(stem,cls)
            row = dict.fromkeys(FIELDS)
            info = ms[rel]
            image_id = stem if counts[stem] == 1 else cls + '/' + stem
            row.update(image_id=image_id,original_image_stem=stem,class_id=cid,class_name=cls,
                       image_path=f['destination'],file_size_bytes=info['bytes'],sha256=info['sha256'],
                       location_metadata_withheld=withheld(cls, tag))
            for field in ('width_px','height_px','image_format','image_mode'):
                row[field] = info.get(field)
            for issue in info['flags']:
                audit.issue('error',issue,rel)
            dims[f"{row['width_px']}x{row['height_px']}"] += 1
            duplicates[info['sha256']].append((row,rel))
            br, marks = {}, {}
            for label, idx in sources.items():
                candidates = idx.get(tag,[])
                if len(candidates) != 1 or len(by_image.get(tag,[])) != 1:
                    audit.issue('error','nonunique_or_missing_' + label,rel)
                    continue
                entry, record = candidates[0]
                if label == 'workbook':
                    br = record
                    row['sample_id'] = record.get('sample_id')
                    if not row['location_metadata_withheld']:
                        row.update(record)
                        row['xlsx_path'] = entry['destination']
                        h = row['heading_deg_raw']
                        row['heading_deg_360'] = h % 360 if h is not None else None
                else:
                    marks[label] = record
                    if not row['location_metadata_withheld']:
                        row[label + '_path'] = entry['destination']
                        row[label + '_placemark_name'] = record['name']
                        for field in GEO:
                            row[label + '_' + field] = record[field]
            if row['location_metadata_withheld']:
                field_review.extend(safe_sample_fields(row, br, marks, GEO))
            if (cls, tag) in COUNTRY_CORRECTIONS:
                row['country'] = COUNTRY_CORRECTIONS[cls, tag]
            if br.get('country') is not None:
                countries[br['country']] += 1
            for label, idx in sources.items():
                candidates = idx.get(tag, [])
                if label != 'workbook' and len(candidates) == 1:
                    kml_path = candidates[0][0]['path']
                    if any(i['item'].startswith(kml_path + ' -> ') and i['code']=='missing_kml_fragment'
                           and (label=='individual_kml' or Path(i['item'].split(' -> ')[1].split('#')[0]).stem==stem)
                           for i in fragment_findings):
                        audit.flags[rel].add('missing_kml_fragment')
            comparison = check_values(br,marks,audit.issue,rel)
            audit.deltas[rel] = comparison
            rows.append(row)
        stats.append(dict(class_id=cid,class_name=cls,images=len(images),workbook_files=len(books),
                   workbook_records=len(book_rows),class_kml_files=len(maps),class_kml_placemarks=len(class_marks),
                   individual_kml_files=len(by_kind['individual_kml']),individual_kml_placemarks=sum(len(parsed[f['path']][0]) for f in by_kind['individual_kml']),
                   released_workbooks=sum(bool(f['destination']) for f in books),released_class_kml=sum(bool(f['destination']) for f in maps),
                   released_individual_kml=sum(bool(f['destination']) for f in by_kind['individual_kml']),
                   image_bytes=sum(f['bytes'] for f in images),source_class_bytes=sum(f['bytes'] for f in group),
                   dimension_distribution=json.dumps(dict(dims),sort_keys=True),location_metadata_withheld=cls in WITHHELD or cls == 'Helipad'))
    dup_report = []
    for h,group in duplicates.items():
        if len(group)>1:
            dup_report.append(dict(sha256=h,image_ids=[r['image_id'] for r,_ in group]))
            for r,rel in group:
                audit.issue('warning','duplicate_image_bytes',rel)
    for row in rows:
        rel = row['class_name'] + '/' + Path(row['image_path']).name
        row['validation_flags'] = sorted(audit.flags[rel])
        for field,val in row.items():
            if isinstance(val,str) and csv_value(val) != val:
                audit.escaped.append(dict(image_id=row['image_id'],field=field))
    write_review(qa/REVIEW_NAME,field_review)
    dump(qa/'duplicate_images.json',dup_report)
    dump(qa/'source_comparisons.json',audit.deltas)
    dump(qa/'source_exclusions.json', audit.exclusions)
    dump(qa/'kml_dependencies.json',dict(local=audit.dependencies,external_hosts=dict(audit.external)))
    dump(qa/'copy_checks.json',audit.checks)
    dump(qa/'csv_escaped_cells.json',audit.escaped)
    return audit, rows, stats, countries, extras
