"""Create factual public documentation and a separate local publication checklist."""
from pathlib import Path
from inventory import ROOT
from records import GEO, PREFIXES

EXAMPLE = '''import json
from pathlib import Path
from PIL import Image

root = Path.cwd()  # extracted ISL-RS50-v1.0.0 directory
with (root / "metadata.jsonl").open(encoding="utf-8") as records:
    sample = json.loads(next(records))
with Image.open(root / sample["image_path"]) as image:
    image.load()
    print(sample["class_name"], image.size)
'''

DESCRIPTIONS = {
'image_id':('string','Original stem, or class/stem when a stem occurs in multiple classes.'),
'original_image_stem':('string','Exact source filename without extension.'),
'sample_id':('integer or string','Unmodified workbook Sample cell. Text identifiers keep leading zeros.'),
'class_id':('integer','Zero-based index in the class mapping.'),
'class_name':('string','Exact source class directory name.'),
'location_metadata_withheld':('boolean','True when exact location and virtual-view details are withheld for this sample. Country may be provided.'),
'image_path':('string','Path to original image bytes in the extracted full dataset.'),
'xlsx_path':('string','Path to class workbook.'),
'class_kml_path':('string','Path to class-level KML.'),
'individual_kml_path':('string','Path to original individual KML, retaining its relative path below kml/.'),
'xlsx_sheet':('string','Exact Excel worksheet name.'),
'xlsx_row':('integer','One-based Excel row number, including headers.'),
'country':('string','Country from the workbook. Harbor 18 records the verified country Denmark.'),
'location_name':('string','Source Location cell or verified public facility-wide name when location detail is withheld.'),
'location_region':('string','Broad administrative area for a reviewed public name.'),
'location_reference_url':('string','Official source for the reviewed public name and region.'),
'latitude_deg':('number','Latitude in decimal degrees from Latitude(deg).'),
'longitude_deg':('number','Longitude in decimal degrees from Longitude(deg).'),
'heading_deg_raw':('number','Signed Heading value in degrees from the workbook.'),
'heading_deg_360':('number','Workbook heading modulo 360, in degrees.'),
'reported_altitude_m':('number','Numerical Altitude(m) cell in metres. Its physical meaning is unconfirmed.'),
'width_px':('integer','Decoded image width in pixels.'),
'height_px':('integer','Decoded image height in pixels.'),
'image_format':('string','File format identified by Pillow.'),
'image_mode':('string','Pixel mode identified by Pillow.'),
'file_size_bytes':('integer','Original image file length in bytes.'),
'sha256':('string','Lowercase SHA-256 of the original image bytes.'),
'validation_flags':('array of strings','Per-image findings such as coordinate, circular heading, range differences, duplicate bytes or association errors. Dataset-level findings are summarized separately.')}
for prefix,meaning in zip(PREFIXES,['class-level','individual']):
    DESCRIPTIONS[prefix+'_placemark_name']=('string',f'Exact Placemark name in the {meaning} KML.')
    for field in GEO:
        geom,quantity,unit=field.split('_',2)
        kind='Point geometry' if geom=='point' else 'LookAt virtual view target'
        text=(f'Explicit altitudeMode or gx:altitudeMode on {kind}.'
              if unit=='mode' else f'{kind} {quantity}, in '+('metres.' if unit=='m' else 'degrees.'))
        DESCRIPTIONS[prefix+'_'+field]=('string' if unit=='mode' else 'number',meaning.capitalize()+' KML. '+text)


def write_docs(release, summary, stats, fields):
    classes = [r['class_name'] for r in stats]
    s = summary['actual']
    table = '\n'.join(f"| {r['class_id']} | {r['class_name']} | {r['images']} | {'partial' if r['class_name']=='Helipad' else 'withheld' if r['location_metadata_withheld'] else 'included'} |" for r in stats)
    dims = ', '.join(f'{n} images at {d.replace("x"," × ")} pixels' for d,n in s['dimension_distribution'].items())
    docs = {}
    docs['README.md'] = f"""# ISL-RS50 — A 4K Benchmark for Remote Sensing Scene Classification

ISL-RS50 contains **2,000 Google Earth images across 50 scene classes**, with **40 images per class** at **3840 × 2160 pixels**. The dataset was designed to test whether models can distinguish visually similar scenes and recognize the same scene type across different geographic settings.

## Dataset contributions

- **13 additional scene classes.** Compared with the remote sensing benchmarks reviewed in the ESIF paper, ISL-RS50 expands category coverage with **Amusement Park, Cemetery, Dam, Football Field, Helipad, Landfill, Marina, Nuclear Power Plant, Power Station, Recycling Center, Solar Power Plant, Wastewater Treatment Plant, and Zoo**.
- **Fine-grained scene distinctions.** ISL-RS50 assigns separate labels to related scenes such as **Harbor, Port, and Marina** and **Bridge, Overpass, and Viaduct**. These categories share visual features, so distinguishing them often requires recognizing how objects are arranged and how they relate to their surroundings.
- **Geographic diversity within classes.** Images were selected from multiple countries and regions to capture differences in layout, appearance, and surrounding land cover within the same scene type. The ESIF paper reports **62 countries in the original collection**.
- **4K imagery with balanced class sizes.** Each class contains 40 images. The 4K image dimensions preserve small visual features alongside broader scene context, while the limited number of examples per class makes it possible to study learning under limited supervision.
- **Image-level geographic metadata.** Version 1.0.0 provides one metadata record per image, with scene class and country labels for all **2,000 images**. Precise location and viewing metadata are available for **1,959 images** and withheld for **41**.

## Paper

ISL-RS50 was introduced in *Frequency and Texture Aware Multi-Domain Feature Fusion for Remote Sensing Scene Classification* by Russo Ashraf and Kang-Hyun Jo. The paper describes the dataset design and evaluates CNN- and Transformer-based classifiers on ISL-RS50.

## Dataset examples

![Representative images across the 50 ISL-RS50 classes](figures/isl-rs50-samples.png)

## Citation

![ESIF architecture overview](figures/esif-architecture.png)

If you use ISL-RS50, please cite Russo Ashraf and Kang-Hyun Jo, “Frequency and Texture Aware Multi-Domain Feature Fusion for Remote Sensing Scene Classification,” *IEEE Access*, vol. 13, pp. 16380–16393, 2025. [Published paper](https://doi.org/10.1109/ACCESS.2024.3522899)

```bibtex
@article{{ashraf2025islrs50,
  author = {{Ashraf, Russo and Jo, Kang-Hyun}},
  title = {{Frequency and Texture Aware Multi-Domain Feature Fusion for Remote Sensing Scene Classification}},
  journal = {{IEEE Access}},
  year = {{2025}},
  volume = {{13}},
  pages = {{16380--16393}},
  doi = {{10.1109/ACCESS.2024.3522899}}
}}
```

## Licensing and attribution

The original release scripts are available under the MIT License. The dataset was assembled for research using Google Earth imagery, which is subject to the applicable Google and imagery-provider terms. [Code license](scripts/LICENSE) · [Dataset terms](DATA_LICENSE.md) · [Attribution](THIRD_PARTY_NOTICES.md)

## Files and location coverage

- `classes/<Class>/images/` contains the original images with their source filenames.
- `classes/<Class>/` contains released class workbooks and class KMLs. Additional KML copies beside a class file resolve its original relative style references where possible.
- `individual_kml/<Class>/` contains the released individual KMLs.
- `metadata.csv` and `metadata.jsonl` contain the per-image records. `METADATA_SCHEMA.md` defines their fields and encodings.
- `class_mapping.csv` and `class_names.txt` list the labels. `class_statistics.csv` gives the dataset and class counts in one row.
- `checksums.sha256` covers this package. From its root, run `python -B scripts/verify_checksums.py .`.

The release includes {s['released_workbooks']} class workbooks, {s['released_class_kml']} class KMLs and {s['released_individual_kml']:,} individual KMLs, plus {s['companion_copies']} supporting copies. Exact scene coordinates and capture settings are withheld for {summary['rows_with_location_withheld']} images. These rows retain country, source row references and available KML altitude modes or zero altitudes. The metadata includes verified facility-wide names and broad regions for {summary['reviewed_public_facility_names']} permanently shut-down civilian sites. The Nuclear_Power_Plant class workbook and KMLs are omitted. The released Helipad class workbook and KML omit one sample location, and its individual KML is omitted. Harbor 18 is recorded as Denmark in the released workbook and metadata. The source workbook was also corrected to Denmark. [Helsingør harbor authority information](https://mst.dk/erhverv/kyster-og-klimatilpasning/hav-og-anlaeg/vedligehold-af-havneanlaeg-sluser-daemning-og-sejlloeb/havneanlaeg)

Open an included class KML in a KML-compatible viewer to browse its placemarks. Individual KMLs open separately. Some styles reference external icons. Point geometry gives a location. LookAt describes a virtual viewing position relative to its target. An unresolved source style may affect the marker's appearance.

## Load an image

Run from the extracted full dataset directory.

```python
{EXAMPLE.rstrip()}
```

For image-only scene classification, use image pixels as inputs and the class ID as the target. Filenames, directories and location fields can reveal labels. No official train/validation/test split accompanies this release. Group repeated sites and overlapping scenes before choosing a future split.

## Rebuild from originals

Use Python 3.10 or later and install `requirements.txt`. Supply the original collection as SOURCE and a separate, empty sibling directory as BUILD. The source-aware validator checks the full local build. The standalone checksum verifier also works after extraction.

```sh
python -B scripts/release.py inventory --source SOURCE --output BUILD
python -B scripts/release.py build --source SOURCE --output BUILD
python -B scripts/release.py validate --source SOURCE --output BUILD
```

## Classes

| ID | Class | Images | Location metadata |
|---:|---|---:|---|
{table}
"""
    lines=['# Metadata schema','',
        'CSV uses UTF-8, a header row and standard CSV quoting. JSONL uses UTF-8 and one JSON object per line. Paths are relative to the extracted full release and use forward slashes. JSON null corresponds to an empty CSV cell. Numeric values are finite. Booleans are lowercase true/false in both encodings. Arrays use compact JSON inside CSV cells. JSONL retains typed identifiers. Import CSV identifier and text columns as text in spreadsheet software. Formula-like text beginning with =, +, -, @, an apostrophe or control whitespace receives an extra leading apostrophe in CSV only. Use JSONL for the original text.','',
        'Class IDs use Python’s locale-independent Unicode code point order on the exact directory names. The source class lists contain spelling variants and legacy entries without explicit IDs. Samples sort numerically within class. Matching requires a unique numeric token within the same class and checks all filename and placemark identities. Space, underscore, hyphen and letter case variations in the class prefix can match. The original stems, workbook cells and released placemark names retain the source spellings. Ambiguities are reported.','',
        '| Field | JSON type when present | Definition |','|---|---|---|']
    for field in fields:
        typ,desc=DESCRIPTIONS[field]
        lines.append(f'| `{field}` | {typ} | {desc} |')
    lines.extend(['','A missing altitude ordinate or mode stays null. For Point and LookAt, the KML default altitude mode is clampToGround. Camera coordinates, when present, describe the virtual eye and are never substituted for Point coordinates. LookAt range measures viewing distance in metres. Heading and tilt describe the virtual view. [KML reference](https://developers.google.com/kml/documentation/kmlreference#lookat)',
        '', 'Coordinates are compared componentwise at 0.000001° absolute tolerance. Decimal precision describes recorded values. Positional accuracy and image footprints are unknown. Headings use shortest angular differences with the same numerical tolerance in degrees. The two range-minus-reported-altitude differences are evaluated independently at 0.000001 m to exclude numerical noise. The local QA report retains signed differences. A null value may indicate a missing source value or a publication omission. For rows flagged as withheld, exact coordinates, site names where restricted, and capture settings are omitted. An explicit Point altitude mode is blank when the source KML supplies only the default. Source row and sheet references describe the original workbook, including when the original is omitted. Filtered Helipad workbook rows preserve original row numbering.'])
    docs['METADATA_SCHEMA.md']='\n'.join(lines)+'\n'
    docs['DATASET_CARD.md']=f"""# ISL-RS50 dataset card

The collection has {s['images']:,} original scene images and {s['classes']} directory-derived classes, with {min(r['images'] for r in stats)}–{max(r['images'] for r in stats)} images per class. Image dimensions measured in this build are {dims}. Each metadata row traces a class label to its original filename. Published location fields cover {s['rows_with_location_metadata']:,} images. The source workbooks contain {s['source_country_labels']} distinct, exact Country strings. The released subset contains {s['released_country_labels']}. Counts use the supplied labels, including spelling or whitespace variants.

Use the collection for image-based scene classification. Forty examples per class constrain coverage and evaluation. Geographic coverage reflects the contributed scenes. The dataset was assembled from Google Earth imagery. Provider identities for individual scenes, collection dates, sampling design, sensors, acquisition geometry, ground sampling distance and quantitative positional accuracy remain unconfirmed. Point placemarks cannot establish georeferenced image footprints. The spreadsheet altitude and KML view range are separate observations. LookAt heading, tilt and range cannot establish physical sensor heading, altitude or spatial resolution.

The original collection provides no designated evaluation split. Exact byte duplicates are checked during the build. Visually similar imagery and overlapping sites can still occur. Review site overlap before splitting. Local validation assigns differences to their source fields and preserves the supplied values. See `dataset_summary.json` for issue counts and `README.md` for location availability.
"""
    docs['DATA_LICENSE.md'] = """# Dataset terms

ISL-RS50 was assembled from Google Earth imagery for remote-sensing scene classification research. Google and the relevant imagery providers retain their rights. This release assigns no third-party imagery license. Consult the relevant terms and use the required attribution when using or redistributing imagery. [Google Maps and Google Earth guidelines](https://about.google/brand-resource-center/products-and-services/geo-guidelines/)

The MIT license covers the original release scripts. [Code license](scripts/LICENSE)
"""
    docs['THIRD_PARTY_NOTICES.md'] = """# Imagery and figure attribution

The imagery source is Google Earth. Individual scenes may contain imagery from different providers. The source collection does not carry a verified provider-by-scene attribution register. Some KML styles reference Google-hosted pushpin icons.

The README figures were rendered from the authors' supplied PDFs. They illustrate the dataset and ESIF architecture described in the paper by Russo Ashraf and Kang-Hyun Jo. Dataset previews contain Google Earth imagery. [Published paper](https://doi.org/10.1109/ACCESS.2024.3522899)
"""
    docs['CHANGELOG.md'] = """# Changelog

## 1.0.0

Organized 2,000 original images by class, linked workbook and KML metadata, verified the release files and archives, and documented the paper citation, Google Earth imagery source and MIT license for the release scripts.
"""
    docs['CITATION.cff'] = """cff-version: 1.2.0
message: "If you use ISL-RS50, please cite the following paper."
title: ISL-RS50
type: dataset
version: 1.0.0
authors:
  - family-names: Ashraf
    given-names: Russo
  - family-names: Jo
    given-names: Kang-Hyun
preferred-citation:
  type: article
  title: Frequency and Texture Aware Multi-Domain Feature Fusion for Remote Sensing Scene Classification
  authors:
    - family-names: Ashraf
      given-names: Russo
    - family-names: Jo
      given-names: Kang-Hyun
  journal: IEEE Access
  volume: 13
  start: 16380
  end: 16393
  year: 2025
  doi: 10.1109/ACCESS.2024.3522899
"""
    for name,content in docs.items():
        (release/name).write_text(content,encoding='utf-8')
    return set(docs)
