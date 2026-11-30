"""Build and validate the original ISL-RS50 image release with class-level location withholding."""
import argparse
import csv
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
import PIL
import openpyxl
import defusedxml
from inventory import ROOT, WITHHELD, dump, images, prepare, sha, table
from assemble import assemble, csv_value, FIELDS
from field_review import PUBLIC_NAMES, allowed_fields
from documentation import write_docs, EXAMPLE
from archive import packages, check_zip
from verify_checksums import files as regular_files, safe, manifest, verify

SCRIPTS = ['field_review.py','release_scope.py','LICENSE','release.py','inventory.py','records.py','assemble.py','documentation.py','archive.py','verify_checksums.py']
DOCS = {'README.md','METADATA_SCHEMA.md','DATASET_CARD.md','DATA_LICENSE.md','THIRD_PARTY_NOTICES.md','CHANGELOG.md','CITATION.cff'}
FIGURES = {'figures/isl-rs50-samples.png', 'figures/esif-architecture.png'}
TABLES = {'metadata.csv','metadata.jsonl','class_names.txt','class_mapping.csv','class_statistics.csv','dataset_summary.json'}


def text_rows(rows):
    return [{k:csv_value(v) for k,v in r.items()} for r in rows]


def class_totals(stats):
    counts = {row['images'] for row in stats}
    return dict(classes=len(stats), images=sum(row['images'] for row in stats),
                images_per_class=counts.pop() if len(counts)==1 else None)


def write_tables(root,rows,stats):
    table(root/'metadata.csv',text_rows(rows),FIELDS)
    with (root/'metadata.jsonl').open('w',encoding='utf-8',newline='\n') as out:
        for row in rows:
            out.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
    table(root/'class_statistics.csv',[class_totals(stats)])
    (root/'class_names.txt').write_text(''.join(r['class_name']+'\n' for r in stats),encoding='utf-8')
    table(root/'class_mapping.csv',[{k:r[k] for k in ('class_id','class_name')} for r in stats])


def check_tables(root,rows,stats,allowed,audit):
    def problem(code,where):
        audit.issue('error',code,where)
    def read_csv(name):
        with (root/name).open(encoding='utf-8',newline='') as fh:
            return list(csv.DictReader(fh))
    with (root/'metadata.jsonl').open(encoding='utf-8') as fh:
        js=[json.loads(line) for line in fh]
    actual=read_csv('metadata.csv')
    if len(js)!=len(rows) or len(actual)!=len(rows):
        problem('metadata_count_mismatch','dataset')
    seen=set()
    for i,(row,j,c) in enumerate(zip(rows,js,actual),1):
        if json.dumps(j,sort_keys=True)!=json.dumps(row,sort_keys=True) or c!=text_rows([j])[0]:
            problem('metadata_roundtrip_mismatch',str(i))
        if row['image_id'] in seen:
            problem('duplicate_image_id',row['image_id'])
        seen.add(row['image_id'])
        for k in ('image_path','xlsx_path','class_kml_path','individual_kml_path'):
            value=row.get(k)
            if value and (safe(value) not in allowed or not (root/value).is_file() or root not in (root/value).resolve().parents):
                problem('invalid_metadata_path',row['image_id']+'/'+k)
        if row['location_metadata_withheld']:
            retained={'image_id','original_image_stem','sample_id','class_name','class_id','image_path','location_metadata_withheld',
                      'width_px','height_px','image_format','image_mode','file_size_bytes','sha256','validation_flags'}
            retained.update(allowed_fields(row))
            for field in ('class_kml_placemark_name','individual_kml_placemark_name'):
                if row[field] not in (None, row['image_id']):
                    problem('withholding_failed',row['image_id'])
            if any(row[k] is not None for k in set(FIELDS)-retained):
                problem('withholding_failed',row['image_id'])
    if (root/'class_names.txt').read_text('utf-8').splitlines()!=[s['class_name'] for s in stats]:
        problem('class_order_mismatch','class_names.txt')
    mapping=[{k:csv_value(s[k]) for k in ('class_id','class_name')} for s in stats]
    if read_csv('class_mapping.csv')!=mapping or read_csv('class_statistics.csv')!=text_rows([class_totals(stats)]):
        problem('class_table_mismatch','class tables')
    if len(rows)!=2000:
        problem('image_total','dataset')
    if any(i['code']=='withholding_failed' for i in audit.issues):
        raise ValueError('Withholding validation failed')


def summarize(items, rows, stats, countries, audit, extras):
    counts=Counter(f['kind'] for f in items)
    errors=Counter(i['code'] for i in audit.issues if i['severity']=='error')
    warnings=Counter(i['code'] for i in audit.issues if i['severity']=='warning')
    actual=dict(classes=len(stats),images=counts['image'],metadata_records=len(rows),source_workbooks=counts['workbook'],
                workbook_records=sum(s['workbook_records'] for s in stats),source_class_kml=counts['class_kml'],
                source_class_placemarks=sum(s['class_kml_placemarks'] for s in stats),source_individual_kml=counts['individual_kml'],
                source_individual_placemarks=sum(s['individual_kml_placemarks'] for s in stats),
                released_workbooks=sum(s['released_workbooks'] for s in stats),released_class_kml=sum(s['released_class_kml'] for s in stats),
                released_individual_kml=sum(s['released_individual_kml'] for s in stats),
                companion_copies=len(extras),rows_with_location_metadata=sum(bool(r['individual_kml_path']) for r in rows),
                source_country_labels=len(countries),released_country_labels=len({r['country'] for r in rows if r['country'] is not None}),
                image_bytes=sum(r['file_size_bytes'] for r in rows),source_inventory_bytes=sum(f['bytes'] for f in items),
                released_original_bytes=sum(f['bytes'] for f in items if f['destination']),
                dimension_distribution=dict(Counter(f"{r['width_px']}x{r['height_px']}" for r in rows)))
    limits={}
    for values in audit.deltas.values():
        for k,v in values.items():
            prior=limits.setdefault(k,{'compared':0,'minimum':v,'maximum':v})
            prior['compared']+=1
            prior['minimum']=min(prior['minimum'],v)
            prior['maximum']=max(prior['maximum'],v)
    return dict(comparison_statistics=limits,dataset='ISL-RS50',version='1.0.0',expected=dict(classes=50,images_per_class=40,images=2000,width_px=3840,height_px=2160),
            actual=actual,validation_status='draft' if errors else 'passed',technical_errors=sum(errors.values()),
            technical_error_counts=dict(errors),warning_counts=dict(warnings),withheld_classes=sorted(WITHHELD),
            rows_with_location_withheld=sum(r['location_metadata_withheld'] for r in rows),
            reviewed_public_facility_names=sum(r['image_id'] in PUBLIC_NAMES and bool(r['location_name']) for r in rows),
            publication_status='pending',publication_items=['confirm imagery redistribution and required credits','download URL and access check'])


def reports(qa,summary,audit,measured,stats):
    dump(qa/'findings.json',audit.issues)
    dump(qa/'summary.json',summary)
    groups=json.loads((qa/'duplicate_images.json').read_text())
    lines=['# Local validation report','',f"Technical status: {summary['validation_status']}.",'',
        f"Classes: {len(stats)}. Images: {len(measured)}. Fully decoded and byte-identical: {sum(r.get('copied_sha256') == r['sha256'] and bool(r.get('image_format')) for r in measured)}.",
        f"KML, workbook and companion files verified (including documented adjusted copies): {sum(r['sha256'] == r['staged_sha256'] for r in audit.checks)} of {len(audit.checks)}.",
        f"Duplicate image groups: {len(groups)}. CSV text cells escaped: {len(audit.escaped)}.",
        'The audit compared the original location sources of all classes in memory. Source comparisons contain differences only. The metadata tables and shipped sources omit precise location fields from selected rows. Harbor 18 is Denmark in both the source and the release workbook. The per-field review documents the released, withheld and missing values for 41 rows.','',
        '## Technical findings','']
    for i in audit.issues:
        if i['severity']=='error':
            lines.append(f"- {i['code']} — {i['item']}")
    notable = [i for i in audit.issues if i['severity']=='warning' and 'range_differs' not in i['code']]
    lines.extend(['','## Specific record and display warnings',''])
    lines.extend(f"- {i['item']} — {i['code']}" for i in notable)
    lines.extend(['','## Data-quality warnings','','| Code | Occurrences |','|---|---:|'])
    lines.extend(f'| {k} | {v} |' for k,v in sorted(summary['warning_counts'].items()))
    lines.extend(['','See findings.json for the affected items. source_comparisons.json records the per-sample maximum absolute coordinate difference, circular heading difference and signed range-minus-reported difference, with units in each key.','',
        f"All coordinate comparisons used a tolerance of 1e-6 degrees. The largest workbook versus class Point difference was {summary['comparison_statistics']['workbook__class_kml_point_max_deg']['maximum']:.10g} degrees. For each KML source the largest view-range minus reported-altitude difference was {summary['comparison_statistics']['class_kml_range_minus_reported_m']['maximum']:.10g} m. The numerical comparisons and their counts are in summary.json.",'',
        '## Exclusions and provenance','',
        'Eight Office lock files and the four root-level working documents were reviewed. Classes.txt includes an unused section and naming variants. Classes - Copy.txt includes obsolete and repeated names. Countries.txt is a planning list. The root cX- Copy.xlsx is a 40-row sample/country template with blank coordinate and location columns. No formal class-ID mapping, split, authorship, license or imagery attribution was found in the source folder. The paper documents Google Earth as the imagery source. Class IDs follow the exact directory names in Unicode code point order.',
        '','source_exclusions.json inventories exclusions. kml_dependencies.json records local resource destinations and external hosts. Network references were never fetched by the parser. Every original image was scanned across JPEG segments and checked for trailing data. Image content can itself reveal landmarks. This check covers embedded metadata.','',
        '## Publication information','','See ../PUBLICATION_CHECKLIST.md before distribution.'])
    (qa/'VALIDATION_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def requirements():
    return f'Pillow=={PIL.__version__}\nopenpyxl=={openpyxl.__version__}\ndefusedxml=={defusedxml.__version__}\n'


def finish(source,output,classes,items,measured,build):
    root=output/ROOT
    qa=output/'qa'
    audit,rows,stats,countries,extras=assemble(classes,items,measured,source,root,qa,build)
    allowed=({f['destination'] for f in items if f['destination']} | extras | DOCS | TABLES | FIGURES |
             {'scripts/'+n for n in SCRIPTS} | {'requirements.txt'})
    if build:
        write_tables(root,rows,stats)
    check_tables(root,rows,stats,allowed,audit)
    summary=summarize(items,rows,stats,countries,audit,extras)
    if build:
        dump(root/'dataset_summary.json',summary)
        write_docs(root,summary,stats,FIELDS)
        (root/'scripts').mkdir(exist_ok=True)
        for name in sorted(FIGURES):
            src = Path(__file__).resolve().parents[1] / name
            dst = root / name
            if src != dst:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        for name in SCRIPTS:
            src=Path(__file__).resolve().parent/name
            dst=root/'scripts'/name
            if src!=dst:
                shutil.copyfile(src,dst)
        (root/'requirements.txt').write_text(requirements(),encoding='utf-8')
        (output/'PUBLICATION_CHECKLIST.md').write_text("""# Owner publication checklist

- [ ] Review the validation report. Bridge2 opens at its correct location in Google Earth. The undefined marker style is a display warning.
- [ ] Verify the imagery providers, required credits and authority to redistribute images, workbooks and KMLs. Record confirmed terms in DATA_LICENSE.md and THIRD_PARTY_NOTICES.md.
- [x] Added the paper citation, Google Earth source attribution, and MIT license for original scripts.
- [ ] Review the documented location omissions and the Harbor 18 country correction.
- [ ] Rebuild and verify the release and checksums after any release-content changes.
- [ ] Upload the full image ZIP to Google Drive and configure intended viewer/download access.
- [ ] Test the URL and actual download while signed out. Verify the downloaded archive SHA-256.
- [ ] Add the verified Google Drive download link to the GitHub README. Refresh its separate manifest and transfer archive if distributing that ZIP.
- [ ] Upload the prepared GitHub contents after the preceding checks.
""",encoding='utf-8')
    elif json.loads((root/'dataset_summary.json').read_text('utf-8')) != summary:
        raise ValueError('Staged dataset summary disagrees with source validation')
    reports(qa,summary,audit,measured,stats)
    previous=Path.cwd()
    try:
        os.chdir(root)
        exec(compile(EXAMPLE,'README example','exec'),{})
    finally:
        os.chdir(previous)
    if any(r['flags'] for r in measured):
        raise ValueError('Inspect flagged image before packaging')
    if build:
        print('Packaging checked release',flush=True)
        result=packages(output,root,allowed,measured,summary)
    else:
        # Hash images against source during decoding; compare every entry to its manifest.
        source_hash={r['destination']:r['copied_sha256'] for r in measured}
        entries=manifest((root/'checksums.sha256').read_text('utf-8'))
        if set(entries)!=allowed or set(regular_files(root))!=allowed|{'checksums.sha256'}:
            raise ValueError('Full-release manifest membership differs')
        for name,h in entries.items():
            if (source_hash[name] if name in source_hash else sha(root/name))!=h:
                raise ValueError('Manifest mismatch: '+name)
        result=json.loads((qa/'archives.json').read_text('utf-8'))
        for tag,folder in [('full',root),('github',output/'github'/'ISL-RS50')]:
            obj=result[tag]
            z=output/'dist'/obj['filename']
            if tag=='github':
                verify(folder)
                small=set(regular_files(folder))-{'checksums.sha256','.gitignore'}
                if small!=allowed-set(source_hash):
                    raise ValueError('GitHub package contains unexpected or missing entries')
            if check_zip(z,folder)!=obj['verified_entries'] or z.stat().st_size!=obj['bytes'] or sha(z)!=obj['sha256']:
                raise ValueError('ZIP verification failed: '+str(z))
            if z.with_name(z.name+'.sha256').read_text('utf-8').split('  ',1)!=[obj['sha256'],z.name+'\n']:
                raise ValueError('ZIP checksum sidecar mismatch')
        dump(qa/'validation_run.json',dict(status=summary['validation_status'],source_checks_repeated=True,
            csv_jsonl_roundtrip=True,readme_example=True,archive_crc_and_sha256=True,archives=result))
    print(json.dumps(result,indent=2),flush=True)
    return 2 if summary['technical_errors'] else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['inventory','build','validate'])
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.source.is_symlink() or args.output.is_symlink():
        raise ValueError('Unexpected root symlink')
    source,output=args.source.resolve(),args.output.resolve()
    if output.parent!=source.parent:
        raise ValueError('Choose a sibling directory for the release build')
    if args.action=='validate' and not (output/'qa'/'configuration.json').is_file():
        raise ValueError('No prior build to validate')
    cls,items=prepare(source,output)
    print('Source inventory:',len(cls),'classes,',len(items),'files',flush=True)
    if args.action=='inventory':
        return 0
    measured=images(items,source,output/ROOT,output/'qa',args.action=='build')
    return finish(source,output,cls,items,measured,args.action=='build')


if __name__=='__main__':
    raise SystemExit(main())
