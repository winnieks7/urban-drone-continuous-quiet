# Continuous quiet in urban drone delivery

Code, data and figures for **Beyond cumulative noise exposure: Scheduling continuous quiet in urban drone delivery**, by **Shuxin Jin and Di Wang**.

The model jointly chooses routes and departure times to provide recurring continuous quiet at protected receivers, subject to fleet, peak-noise and cumulative-exposure constraints. Comparisons retain accepted-order identities to measure the service cost of quiet and distinguish fleet expansion from source-noise reduction.

## Download the submission version

[Release v1.0.0](https://github.com/winnieks7/urban-drone-continuous-quiet/releases/tag/v1.0.0) contains:

- **Code_and_Data.zip**: the complete executable package, processed Shanghai inputs, original solver outcomes, schedules and bounds, all 18 WAV files, numerical results for Shanghai/Salford/Bristol, final plotting scripts and source/licence documentation.
- **Figures.zip**: final PDF, SVG and PNG exports of Figures 1–8, B1 and S1–S4.
- **SHA256SUMS.txt**: checksums of both downloadable archives.

Download and extract **Code_and_Data.zip** to run the commands below. The GitHub source tree exposes code and compact tables for inspection; large input files and complete experimental records are in the release attachment. Alternatively, clone this repository, check out tag `v1.0.0`, and run `python download_data.py` to populate the checkout from that attachment.

## Quick start

The solver and plotting/acoustic environments are separate. Install the matching requirements file in a fresh virtual environment. Dependency installation requires Internet access; the reproduction commands use local data after extracting the complete package.

```sh
python3.12 -m venv .venv-solver
.venv-solver/bin/python -m pip install -r requirements-solver.txt
.venv-solver/bin/python reproduce.py verify
.venv-solver/bin/python reproduce.py tables --out ../quiet-tables
.venv-solver/bin/python run_validation.py tables --out ../quiet-parameters
.venv-solver/bin/python reconstruct_restorations.py --out ../quiet-restorations
.venv-solver/bin/python reproduce.py smoke --out ../quiet-example --group 0 --quiet 180 --seconds 30

python3.11 -m venv .venv-figures
.venv-figures/bin/python -m pip install -r requirements-figures.txt
.venv-figures/bin/python reproduce.py figures --out ../quiet-figures

python3.11 -m venv .venv-acoustics
.venv-acoustics/bin/python -m pip install -r requirements-acoustics.txt
.venv-acoustics/bin/python run_validation.py acoustics --out ../quiet-acoustics
```

Use a **new output directory outside the package** for each command. The complete package needs approximately 0.4 GB before temporary copies and outputs; allow at least 2 GB of working space. On Windows, replace the virtual environment's `bin/python` path with `Scripts/python.exe`.

## What the commands reproduce

| Command | Output |
|---|---|
| `reproduce.py verify` | SHA-256 verification of the complete package |
| `reproduce.py tables` | 23 reaggregated study CSVs and two runtime datasets, compared with archived values |
| `run_validation.py tables` | All 390 parameter settings and their aggregate/resource-case tables |
| `reconstruct_restorations.py` | Initial/extended restoration counts, including all ten 600 s nominal searches |
| `reproduce.py smoke` | A fresh single-group MILP solve and independent geometry/schedule check |
| `reproduce.py figures` | Figures 1–8 and B1 in PDF, SVG and PNG, from processed inputs |
| `run_validation.py acoustics` | Reprocessing of all 18 original WAV recordings; channel metrics and curves |
| `run_validation.py parameters` | A fresh complete parameter experiment and enumeration checks; potentially lengthy |

Table reconstruction uses the stored schedules and optimization bounds; it does not rerun the full historical optimization campaign. The executable workflow covers **Shanghai**. Salford and Bristol numerical results are included, while their full experiment pipelines are outside this package. The 36 Shanghai groups include paired depot alternatives, not independent field trials. All outcomes, including excluded and unresolved settings, are retained. Fresh time-limited solves can return different witnesses or unresolved cases; they do not overwrite the manuscript results.

The plot entry point uses final panel layouts and current figure numbering. Exact manuscript exports are in Figures.zip; regenerated PDFs may differ in font embedding or metadata across platforms. Older plotting scripts inside archive/ preserve the experiment history and are not the release-level entry point. Historical metadata can contain original local paths; the supported commands above use package-relative paths.

## Data, software and attribution

- [DATA_GUIDE.md](DATA_GUIDE.md) maps manuscript comparisons to numerical files.
- [DATA_SOURCES.md](DATA_SOURCES.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) identify reused datasets and licences. Recordings and CMAB retain CC BY 4.0; LaDe retains Apache 2.0; covered OSM databases retain ODbL 1.0; Natural Earth is public domain.
- [LICENSE](LICENSE) applies MIT terms to original research software and its documentation, without relicensing third-party data.
- [VALIDATION.md](VALIDATION.md) records the release checks and tested software.
- [CITATION.cff](CITATION.cff) supplies versioned citation metadata.

The unused GADM-derived context file from an early map draft is excluded. Current municipality and district boundaries use OpenStreetMap.

The research was supported by the Shandong Provincial Natural Science Foundation, China (ZR2024QG174), and the National Natural Science Foundation of China (71874069).

Correspondence: Di Wang, cea_wangd@ujn.edu.cn.
