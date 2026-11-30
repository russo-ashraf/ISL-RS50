# ISL-RS50 — A 4K Benchmark for Remote Sensing Scene Classification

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
@article{ashraf2025islrs50,
  author = {Ashraf, Russo and Jo, Kang-Hyun},
  title = {Frequency and Texture Aware Multi-Domain Feature Fusion for Remote Sensing Scene Classification},
  journal = {IEEE Access},
  year = {2025},
  volume = {13},
  pages = {16380--16393},
  doi = {10.1109/ACCESS.2024.3522899}
}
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

The release includes 49 class workbooks, 49 class KMLs and 1,959 individual KMLs, plus 4 supporting copies. Exact scene coordinates and capture settings are withheld for 41 images. These rows retain country, source row references and available KML altitude modes or zero altitudes. The metadata includes verified facility-wide names and broad regions for 5 permanently shut-down civilian sites. The Nuclear_Power_Plant class workbook and KMLs are omitted. The released Helipad class workbook and KML omit one sample location, and its individual KML is omitted. Harbor 18 is recorded as Denmark in the released workbook and metadata. The source workbook was also corrected to Denmark. [Helsingør harbor authority information](https://mst.dk/erhverv/kyster-og-klimatilpasning/hav-og-anlaeg/vedligehold-af-havneanlaeg-sluser-daemning-og-sejlloeb/havneanlaeg)

Open an included class KML in a KML-compatible viewer to browse its placemarks. Individual KMLs open separately. Some styles reference external icons. Point geometry gives a location. LookAt describes a virtual viewing position relative to its target. An unresolved source style may affect the marker's appearance.

## Load an image

Run from the extracted full dataset directory.

```python
import json
from pathlib import Path
from PIL import Image

root = Path.cwd()  # extracted ISL-RS50-v1.0.0 directory
with (root / "metadata.jsonl").open(encoding="utf-8") as records:
    sample = json.loads(next(records))
with Image.open(root / sample["image_path"]) as image:
    image.load()
    print(sample["class_name"], image.size)
```

For image-only scene classification, use image pixels as inputs and the class ID as the target. Filenames, directories and location fields can reveal labels. No official train/validation/test split accompanies this release.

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
| 0 | Airport | 40 | included |
| 1 | Amusement_Park | 40 | included |
| 2 | Baseball_Field | 40 | included |
| 3 | Basketball_Court | 40 | included |
| 4 | Beach | 40 | included |
| 5 | Bridge | 40 | included |
| 6 | Cemetery | 40 | included |
| 7 | Chaparral | 40 | included |
| 8 | Church | 40 | included |
| 9 | Commercial_Area | 40 | included |
| 10 | Dam | 40 | included |
| 11 | Dense_Residential | 40 | included |
| 12 | Desert | 40 | included |
| 13 | Farmland | 40 | included |
| 14 | Football_Field | 40 | included |
| 15 | Forest | 40 | included |
| 16 | Freeway | 40 | included |
| 17 | Golf_Course | 40 | included |
| 18 | Ground_Track_Field | 40 | included |
| 19 | Harbor | 40 | included |
| 20 | Helipad | 40 | partial |
| 21 | Industrial_Area | 40 | included |
| 22 | Intersection | 40 | included |
| 23 | Island | 40 | included |
| 24 | Lake | 40 | included |
| 25 | Landfill | 40 | included |
| 26 | Marina | 40 | included |
| 27 | Meadow | 40 | included |
| 28 | Medium_Residential | 40 | included |
| 29 | Mountain | 40 | included |
| 30 | Nuclear_Power_Plant | 40 | withheld |
| 31 | Overpass | 40 | included |
| 32 | Parking_Lot | 40 | included |
| 33 | Port | 40 | included |
| 34 | Power_Station | 40 | included |
| 35 | Railway | 40 | included |
| 36 | Recycling_Center | 40 | included |
| 37 | Resort | 40 | included |
| 38 | River | 40 | included |
| 39 | Roundabout | 40 | included |
| 40 | Runway | 40 | included |
| 41 | School | 40 | included |
| 42 | Solar_Power_Plant | 40 | included |
| 43 | Sparse_Residential | 40 | included |
| 44 | Square | 40 | included |
| 45 | Stadium | 40 | included |
| 46 | Train_Station | 40 | included |
| 47 | Viaduct | 40 | included |
| 48 | Wastewater_Treatment_Plant | 40 | included |
| 49 | Zoo | 40 | included |

## Dataset Download

Download the ISL-RS50 dataset ZIP from [Google Drive](https://drive.google.com/file/d/1E9YxqmEM01E6aq41PsODnRx9yvdJkkCb/view?usp=sharing) and extract it. The archive contains all 2,000 original images and the released metadata. Image paths in the metadata are relative to the extracted dataset folder. Use the SHA-256 below to verify the download.

| Version | Full archive | Exact bytes | SHA-256 |
|---|---|---:|---|
| 1.0.0 | `ISL-RS50-v1.0.0.zip` | 5382138091 | `75d66b6c27c159ad6afbdd0d26d32b0854b01d2ea2582cffdcd9381efb900c98` |
