"""Location fields and documented corrections for the public release."""
from pathlib import Path
from openpyxl import Workbook, load_workbook
from defusedxml.ElementTree import fromstring
from records import K, key
import re

WITHHELD = frozenset({'Nuclear_Power_Plant'})
COUNTRY_CORRECTIONS = {('Harbor', '18'): 'Denmark'}
MIXED_CLASS = 'Helipad'
PRIVATE_SAMPLE = '34'


def withheld(class_name, sample):
    return class_name in WITHHELD or (class_name == MIXED_CLASS and sample == PRIVATE_SAMPLE)


def adjusted_resource(source, entry, target, copy):
    """Produce the release-only Harbor workbook and the filtered Helipad aggregates."""
    path = Path(entry['path'])
    if path.as_posix() == f'{MIXED_CLASS}/{MIXED_CLASS}.kml':
        original = (source / path).read_bytes()
        marker = f'<name>{MIXED_CLASS}{PRIVATE_SAMPLE}</name>'.encode()
        marks = re.findall(rb'<Placemark\b[^>]*>.*?</Placemark>', original, re.S)
        excluded = [block for block in marks if marker in block]
        if len(excluded) != 1:
            raise ValueError('Expected exactly one excluded placemark in class KML')
        result = original.replace(excluded[0], b'', 1)
        before = list(fromstring(original, forbid_dtd=True).iter(K+'Placemark'))
        after = list(fromstring(result, forbid_dtd=True).iter(K+'Placemark'))
        if len(after) != len(before)-1 or any(m.findtext(K+'name') == f'{MIXED_CLASS}{PRIVATE_SAMPLE}' for m in after):
            raise ValueError('Unexpected filtered class KML contents')
        if copy:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result)
        if target.read_bytes() != result:
            raise ValueError('Filtered class KML failed verification')
        return True
    if path.as_posix() not in {'Helipad/Helipad.xlsx','Harbor/Harbor.xlsx'}:
        return False
    cls = path.parts[0]
    source_book = load_workbook(source/path, keep_links=False)
    try:
        matched = 0
        for sheet in source_book:
            for cells in sheet.iter_rows():
                if len(cells) < 2:
                    continue
                sample = key(cells[0].value, cls)
                if cls == MIXED_CLASS and sample == PRIVATE_SAMPLE:
                    for cell in cells:
                        cell.value = None
                        cell.comment = None
                        cell.hyperlink = None
                    matched += 1
                if (cls, sample) in COUNTRY_CORRECTIONS:
                    cells[1].value = COUNTRY_CORRECTIONS[cls,sample]
                    matched += 1
        if matched != 1:
            raise ValueError(f'Expected exactly one adjusted workbook row in {path}')
        if copy:
            target.parent.mkdir(parents=True, exist_ok=True)
            if cls == MIXED_CLASS:
                filtered = Workbook()
                filtered.remove(filtered.active)
                for original_sheet in source_book:
                    output_sheet = filtered.create_sheet(original_sheet.title)
                    for row in original_sheet.iter_rows():
                        for cell in row:
                            output = output_sheet.cell(row=cell.row, column=cell.column, value=cell.value)
                            output.number_format = cell.number_format
                filtered.save(target)
                filtered.close()
            else:
                source_book.save(target)
        with_book = load_workbook(target, read_only=True, keep_links=False)
        try:
            if source_book.sheetnames != with_book.sheetnames:
                raise ValueError(f'Adjusted workbook sheet mismatch in {path}')
            for sheet in source_book:
                if list(sheet.values) != list(with_book[sheet.title].values):
                    raise ValueError(f'Adjusted workbook values failed verification in {path}')
        finally:
            with_book.close()
    finally:
        source_book.close()
    return True
