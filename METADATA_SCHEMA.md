# Metadata schema

CSV uses UTF-8, a header row and standard CSV quoting. JSONL uses UTF-8 and one JSON object per line. Paths are relative to the extracted full release and use forward slashes. JSON null corresponds to an empty CSV cell. Numeric values are finite. Booleans are lowercase true/false in both encodings. Arrays use compact JSON inside CSV cells. JSONL retains typed identifiers. Import CSV identifier and text columns as text in spreadsheet software. Formula-like text beginning with =, +, -, @, an apostrophe or control whitespace receives an extra leading apostrophe in CSV only. Use JSONL for the original text.

Class IDs use Python’s locale-independent Unicode code point order on the exact directory names. The source class lists contain spelling variants and legacy entries without explicit IDs. Samples sort numerically within class. Matching requires a unique numeric token within the same class and checks all filename and placemark identities. Space, underscore, hyphen and letter case variations in the class prefix can match. The original stems, workbook cells and released placemark names retain the source spellings. Ambiguities are reported.

| Field | JSON type when present | Definition |
|---|---|---|
| `image_id` | string | Original stem, or class/stem when a stem occurs in multiple classes. |
| `original_image_stem` | string | Exact source filename without extension. |
| `sample_id` | integer or string | Unmodified workbook Sample cell. Text identifiers keep leading zeros. |
| `class_id` | integer | Zero-based index in the class mapping. |
| `class_name` | string | Exact source class directory name. |
| `location_metadata_withheld` | boolean | True when exact location and virtual-view details are withheld for this sample. Country may be provided. |
| `image_path` | string | Path to original image bytes in the extracted full dataset. |
| `xlsx_path` | string | Path to class workbook. |
| `class_kml_path` | string | Path to class-level KML. |
| `individual_kml_path` | string | Path to original individual KML, retaining its relative path below kml/. |
| `xlsx_sheet` | string | Exact Excel worksheet name. |
| `xlsx_row` | integer | One-based Excel row number, including headers. |
| `class_kml_placemark_name` | string | Exact Placemark name in the class-level KML. |
| `individual_kml_placemark_name` | string | Exact Placemark name in the individual KML. |
| `country` | string | Country from the workbook. Harbor 18 records the verified country Denmark. |
| `location_name` | string | Source Location cell or verified public facility-wide name when location detail is withheld. |
| `location_region` | string | Broad administrative area for a reviewed public name. |
| `location_reference_url` | string | Official source for the reviewed public name and region. |
| `latitude_deg` | number | Latitude in decimal degrees from Latitude(deg). |
| `longitude_deg` | number | Longitude in decimal degrees from Longitude(deg). |
| `heading_deg_raw` | number | Signed Heading value in degrees from the workbook. |
| `heading_deg_360` | number | Workbook heading modulo 360, in degrees. |
| `reported_altitude_m` | number | Numerical Altitude(m) cell in metres. Its physical meaning is unconfirmed. |
| `class_kml_point_longitude_deg` | number | Class-level KML. Point geometry longitude, in degrees. |
| `class_kml_point_latitude_deg` | number | Class-level KML. Point geometry latitude, in degrees. |
| `class_kml_point_altitude_m` | number | Class-level KML. Point geometry altitude, in metres. |
| `class_kml_point_altitude_mode` | string | Class-level KML. Explicit altitudeMode or gx:altitudeMode on Point geometry. |
| `class_kml_lookat_longitude_deg` | number | Class-level KML. LookAt virtual view target longitude, in degrees. |
| `class_kml_lookat_latitude_deg` | number | Class-level KML. LookAt virtual view target latitude, in degrees. |
| `class_kml_lookat_altitude_m` | number | Class-level KML. LookAt virtual view target altitude, in metres. |
| `class_kml_lookat_range_m` | number | Class-level KML. LookAt virtual view target range, in metres. |
| `class_kml_lookat_heading_deg` | number | Class-level KML. LookAt virtual view target heading, in degrees. |
| `class_kml_lookat_tilt_deg` | number | Class-level KML. LookAt virtual view target tilt, in degrees. |
| `class_kml_lookat_altitude_mode` | string | Class-level KML. Explicit altitudeMode or gx:altitudeMode on LookAt virtual view target. |
| `individual_kml_point_longitude_deg` | number | Individual KML. Point geometry longitude, in degrees. |
| `individual_kml_point_latitude_deg` | number | Individual KML. Point geometry latitude, in degrees. |
| `individual_kml_point_altitude_m` | number | Individual KML. Point geometry altitude, in metres. |
| `individual_kml_point_altitude_mode` | string | Individual KML. Explicit altitudeMode or gx:altitudeMode on Point geometry. |
| `individual_kml_lookat_longitude_deg` | number | Individual KML. LookAt virtual view target longitude, in degrees. |
| `individual_kml_lookat_latitude_deg` | number | Individual KML. LookAt virtual view target latitude, in degrees. |
| `individual_kml_lookat_altitude_m` | number | Individual KML. LookAt virtual view target altitude, in metres. |
| `individual_kml_lookat_range_m` | number | Individual KML. LookAt virtual view target range, in metres. |
| `individual_kml_lookat_heading_deg` | number | Individual KML. LookAt virtual view target heading, in degrees. |
| `individual_kml_lookat_tilt_deg` | number | Individual KML. LookAt virtual view target tilt, in degrees. |
| `individual_kml_lookat_altitude_mode` | string | Individual KML. Explicit altitudeMode or gx:altitudeMode on LookAt virtual view target. |
| `width_px` | integer | Decoded image width in pixels. |
| `height_px` | integer | Decoded image height in pixels. |
| `image_format` | string | File format identified by Pillow. |
| `image_mode` | string | Pixel mode identified by Pillow. |
| `file_size_bytes` | integer | Original image file length in bytes. |
| `sha256` | string | Lowercase SHA-256 of the original image bytes. |
| `validation_flags` | array of strings | Per-image findings such as coordinate, circular heading, range differences, duplicate bytes or association errors. Dataset-level findings are summarized separately. |

A missing altitude ordinate or mode stays null. For Point and LookAt, the KML default altitude mode is clampToGround. Camera coordinates, when present, describe the virtual eye and are never substituted for Point coordinates. LookAt range measures viewing distance in metres. Heading and tilt describe the virtual view. [KML reference](https://developers.google.com/kml/documentation/kmlreference#lookat)

Coordinates are compared componentwise at 0.000001° absolute tolerance. Decimal precision describes recorded values. Positional accuracy and image footprints are unknown. Headings use shortest angular differences with the same numerical tolerance in degrees. The two range-minus-reported-altitude differences are evaluated independently at 0.000001 m to exclude numerical noise. The local QA report retains signed differences. The location_field_review.csv ledger lists field disposition for the 41 reviewed samples. withheld means a source value was intentionally omitted. missing_in_source means the source supplies no value. not_added means the release adds no supplemental value. released means the value appears in the metadata. Coordinates and capture settings remain omitted for reviewed entries. Source row and sheet references describe the original workbook, including when the original is omitted. Filtered Helipad workbook rows preserve original row numbering.
