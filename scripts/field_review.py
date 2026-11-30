"""Publish low-risk fields and account for omissions in the public metadata."""
from inventory import table

# Facility-wide labels and broad administrative regions from public operators and regulators.
PUBLIC_NAMES = {
    'Nuclear_Power_Plant16': ('Isar Nuclear Power Plant', 'Bavaria',
        'https://www.stmuv.bayern.de/themen/reaktorsicherheit/stilllegung_abbau/in_stilllegung_abbau.htm'),
    'Nuclear_Power_Plant20': ('Dungeness B Power Station', 'England',
        'https://www.edfenergy.com/energy/power-stations/dungeness-b'),
    'Nuclear_Power_Plant34': ('Gentilly-2 Nuclear Generating Station', 'Quebec',
        'https://www.cnsc-ccsn.gc.ca/eng/resources/maps-of-nuclear-facilities/iemp/gentilly/'),
    'Nuclear_Power_Plant38': ('Emsland Nuclear Power Plant', 'Lower Saxony',
        'https://www.umwelt.niedersachsen.de/startseite/themen/atomaufsicht_strahlenschutz/kerntechnische_anlagen/kernkraftwerk_emsland/sachstandsinformation-kernkraftwerk-emsland-kke-184346.html'),
    'Nuclear_Power_Plant39': ('Biblis Nuclear Power Plant', 'Hesse',
        'https://www.nuklearesicherheit.de/en/nuclear-facilities/nuclear-power-plants-in-germany/unit-b-biblis-nuclear-power-plant/'),
}
PUBLIC_SITE_FIELDS = ('location_name', 'location_region', 'location_reference_url')
REVIEW_NAME = 'location_field_review.csv'
REVIEW_FIELDS = ['sample_id', 'image_id', 'field', 'status', 'reason']


def safe_sample_fields(row, workbook, maps, geo_fields):
    """Set reviewed values and return a public ledger without withheld values."""
    image_id = row['image_id']
    row['country'] = workbook.get('country')
    for field in ('xlsx_sheet','xlsx_row'):
        row[field] = workbook.get(field)
    if image_id in PUBLIC_NAMES:
        row.update(zip(PUBLIC_SITE_FIELDS, PUBLIC_NAMES[image_id]))

    source = {field: workbook.get(field) for field in
              ('country','location_name','latitude_deg','longitude_deg','heading_deg_raw',
               'reported_altitude_m','xlsx_sheet','xlsx_row')}
    source['heading_deg_360'] = source['heading_deg_raw']
    for prefix, mark in maps.items():
        for field in geo_fields:
            key = prefix + '_' + field
            original = mark.get(field)
            source[key] = original
            if field.endswith('_altitude_mode') or (field in ('point_altitude_m','lookat_altitude_m') and original == 0):
                row[key] = original
        name_key = prefix + '_placemark_name'
        source[name_key] = mark.get('name')
        if mark.get('name') == image_id:
            row[name_key] = image_id
        source[prefix + '_path'] = True
    source['xlsx_path'] = True
    source['location_region'] = row['location_region']
    source['location_reference_url'] = row['location_reference_url']

    ledger = []
    for field, original in source.items():
        if row[field] is not None:
            status = 'released'
            reason = 'Public reference verifies facility-wide name and broad region' if field in PUBLIC_SITE_FIELDS else 'Source value retained'
        elif field in ('location_region','location_reference_url'):
            status = 'not_added'
            reason = 'No public region or reference added to this release row'
        elif original is None:
            status = 'missing_in_source'
            reason = 'Source has no value for this field'
        else:
            status = 'withheld'
            if field.endswith('_path'):
                reason = 'Original resource contains exact positions or viewing details for this sample'
            elif field == 'location_name':
                reason = ('Identifies the specific military medical landing site in the image'
                          if row['class_name']=='Helipad' else
                          'Links the image to a specific reactor site outside the reviewed shut-down facility group')
            elif field.endswith('_placemark_name'):
                reason = 'Source placemark name identifies more than the image ID'
            elif field.endswith(('_longitude_deg','_latitude_deg')) or field in ('latitude_deg','longitude_deg'):
                reason = 'Geolocates the specific image or virtual-view target'
            elif field == 'reported_altitude_m':
                reason = 'Workbook value closely tracks KML viewing distance for this collection'
            else:
                reason = 'Helps reconstruct the camera view of the specific site'
        ledger.append(dict(sample_id=row['sample_id'], image_id=image_id, field=field, status=status, reason=reason))
    return ledger


def write_review(path, rows):
    table(path, rows, REVIEW_FIELDS)


def allowed_fields(row):
    generic = {'country','xlsx_sheet','xlsx_row','class_kml_placemark_name','individual_kml_placemark_name'}
    generic.update(k for k in row if k.endswith('_altitude_mode'))
    generic.update(k for k,v in row.items() if v == 0 and k.endswith(('_point_altitude_m','_lookat_altitude_m')))
    if row['image_id'] in PUBLIC_NAMES:
        generic.update(PUBLIC_SITE_FIELDS)
    return generic
