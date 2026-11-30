"""Read original workbook cells and namespace-qualified KML. No network access."""
import math
import re
from collections import Counter, defaultdict
from urllib.parse import urlsplit, unquote

from defusedxml import ElementTree as ET
from openpyxl import load_workbook

K = '{http://www.opengis.net/kml/2.2}'
GX = '{http://www.google.com/kml/ext/2.2}'
ATOM = '{http://www.w3.org/2005/Atom}'
HEADERS = {'Sample': 'sample_id', 'Country': 'country', 'Latitude(deg)': 'latitude_deg',
           'Longitude(deg)': 'longitude_deg', 'Heading': 'heading_deg_raw',
           'Altitude(m)': 'reported_altitude_m', 'Location': 'location_name'}
GEO = ['point_longitude_deg', 'point_latitude_deg', 'point_altitude_m', 'point_altitude_mode',
       'lookat_longitude_deg', 'lookat_latitude_deg', 'lookat_altitude_m', 'lookat_range_m',
       'lookat_heading_deg', 'lookat_tilt_deg', 'lookat_altitude_mode']
PREFIXES = ['class_kml', 'individual_kml']


def number(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def key(raw, cls):
    """Match exact numeric tokens within class. Normalize spaces/underscores/hyphens in the class prefix only."""
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw)
    if re.fullmatch('[0-9]+', text):
        return text
    fold = lambda s: re.sub(r'[ _-]', '', s).casefold()
    prefix = r'[ _-]*'.join(re.escape(ch) for ch in fold(cls))
    match = re.fullmatch(prefix + r'[ _-]*([0-9]+)', text.casefold())
    if match:
        return match.group(1)
    return None


def circular(a, b):
    return abs((a - b + 180) % 360 - 180)


def workbook(path, report):
    rows = []
    cached = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    raw = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        for sheet in raw:
            mapping = None
            for n, (cells, values) in enumerate(zip(sheet.rows, cached[sheet.title].values), 1):
                if all(c.value is None for c in cells):
                    continue
                ref = f'{path.name}:{sheet.title}!{n}'
                for c, v in zip(cells, values):
                    if c.data_type == 'f' and v is None:
                        report('error', 'uncached_formula', ref)
                labels = [str(v).strip() if v is not None else '' for v in values]
                if set(labels) & {'Sample', 'Latitude(deg)', 'Longitude(deg)'}:
                    if mapping is not None:
                        report('error', 'repeated_header', ref)
                    if any(c > 1 for k, c in Counter(labels).items() if k):
                        report('error', 'duplicate_header_cells', ref)
                    if set(labels) - {''} != set(HEADERS):
                        report('error', 'unexpected_schema', ref)
                    mapping = {i: HEADERS[h] for i, h in enumerate(labels) if h in HEADERS}
                    continue
                if mapping is None or any(v is not None and i not in mapping for i, v in enumerate(values)):
                    report('error', 'uninterpreted_row', ref)
                if not mapping:
                    continue
                row = {field: values[i] for i, field in mapping.items()}
                row.update(xlsx_sheet=sheet.title, xlsx_row=n)
                for k in ('latitude_deg', 'longitude_deg', 'heading_deg_raw', 'reported_altitude_m'):
                    row[k] = number(row.get(k))
                    if row[k] is None:
                        report('error', 'missing_or_invalid_' + k, ref)
                for k in ('location_name', 'country', 'sample_id'):
                    if row.get(k) is None:
                        report('error', 'missing_' + k, ref)
                rows.append(row)
    finally:
        cached.close()
        raw.close()
    return rows


def mode(node, report, ref):
    modes = node.findall(K + 'altitudeMode') + node.findall(GX + 'altitudeMode')
    if len(modes) > 1:
        report('error', 'ambiguous_altitude_mode', ref)
        return None
    return modes[0].text if modes else None


def parse_kml(path, report):
    root = ET.parse(path, forbid_dtd=True, forbid_entities=True, forbid_external=True).getroot()
    refs, ids, records = [], set(), []
    if root.tag != K + 'kml':
        report('error', 'unsupported_kml_namespace', path.name)
    style_refs = set()
    non_style_refs = set()
    for elem in root.iter():
        if 'id' in elem.attrib:
            ids.add(elem.attrib['id'])
        if elem.tag in {K + t for t in ('href', 'styleUrl', 'sourceHref', 'targetHref')}:
            refs.append(elem.text or '')
            (style_refs if elem.tag == K + 'styleUrl' else non_style_refs).add(elem.text or '')
        if elem.tag == ATOM + 'link':
            refs.append(elem.get('href', ''))
    for p in root.iter(K + 'Placemark'):
        name = p.findtext(K + 'name')
        ref = f'{path.name}#{name}'
        rec = dict.fromkeys(GEO)
        rec['name'] = name
        points, views = p.findall(K + 'Point'), p.findall(K + 'LookAt')
        if p.find(K + 'Camera') is not None:
            report('warning', 'camera_view_without_equivalence', ref)
        if len(points) != 1 or any(p.find(K + t) is not None for t in ('MultiGeometry','Polygon','LineString','Model')):
            report('error', 'ambiguous_or_unsupported_geometry', ref)
        else:
            node = points[0]
            fields = (node.findtext(K + 'coordinates') or '').strip().split(',')
            if len(fields) not in (2, 3) or any(number(v) is None for v in fields):
                report('error', 'invalid_point', ref)
            else:
                for field, value in zip(GEO[:3], fields):
                    rec[field] = number(value)
            rec['point_altitude_mode'] = mode(node, report, ref)
        if len(views) > 1 or (views and p.find(K + 'Camera') is not None):
            report('error', 'ambiguous_view', ref)
        elif views:
            node = views[0]
            for field, unit in [('latitude','deg'),('longitude','deg'),('altitude','m'),('range','m'),('heading','deg'),('tilt','deg')]:
                raw = node.findtext(K + field)
                v = number(raw)
                if v is None and (raw is not None or field == 'range'):
                    report('error', 'invalid_view_' + field, ref)
                rec[f'lookat_{field}_{unit}'] = v
            rec['lookat_altitude_mode'] = mode(node, report, ref)
        records.append(rec)
    return records, ids, refs, style_refs - non_style_refs


def indexed(items, get_key, tag, report):
    matches = defaultdict(list)
    for item in items:
        k, trace = get_key(item)
        if k is None:
            report('error', 'unmatched_' + tag, trace)
        else:
            matches[k].append(item)
            if len(matches[k]) > 1:
                report('error', 'ambiguous_' + tag, trace)
    return matches


def check_values(row, points, report, trace):
    """Compare distinct sources, retaining signed deltas only in local QA."""
    comparison = {}
    places = {'workbook': (row.get('latitude_deg'), row.get('longitude_deg'))}
    headings = {'workbook': row.get('heading_deg_raw')}
    for source, mark in points.items():
        for kind in ('point','lookat'):
            places[source + '_' + kind] = tuple(mark.get(f'{kind}_{axis}_deg') for axis in ('latitude','longitude'))
        headings[source] = mark.get('lookat_heading_deg')
        altitude, distance = row.get('reported_altitude_m'), mark.get('lookat_range_m')
        if altitude is not None and distance is not None:
            delta = distance - altitude
            comparison[source + '_range_minus_reported_m'] = delta
            if abs(delta) > 1e-6:
                report('warning', source + '_range_differs', trace)
    for label, (lat, lon) in places.items():
        if (lat is not None and abs(lat) > 90) or (lon is not None and abs(lon) > 180):
            report('error', 'invalid_' + label + '_coordinate_bounds', trace)
    from itertools import combinations
    for (first,a),(last,b) in combinations(places.items(),2):
        if None in a or None in b:
            continue
        delta = max(abs(a[0]-b[0]),abs(a[1]-b[1]))
        comparison[first + '__' + last + '_max_deg'] = delta
        if delta > 1e-6:
            report('warning', first + '__' + last + '_coordinate_difference', trace)
    for (first,a),(last,b) in combinations(headings.items(),2):
        if a is not None and b is not None:
            delta = circular(a,b)
            comparison[first + '__' + last + '_heading_deg'] = delta
            if delta > 1e-6:
                report('warning', first + '__' + last + '_heading_difference', trace)
    return comparison
