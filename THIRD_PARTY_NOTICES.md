# Third-party data and attribution

The MIT licence covers original research software and its documentation. It
does not replace the licences of recordings, geographic databases or derived
data listed below. Original file identifiers, checksums and acquisition
metadata are retained in the data package.

| Source | Material supplied | Licence and attribution |
|---|---|---|
| [DroneNoise Database v3](https://doi.org/10.17866/rd.salford.22133411.v3) | 18 unchanged WAV recordings from Matrice 300 flyover events 4 and 5, plus derived acoustic curves | Carlos Ramos Romero, Antonio Jose Torija Martinez, Nathan Green and César Asensio; CC BY 4.0 |
| [CMAB v2](https://doi.org/10.6084/m9.figshare.27992417.v2) | Selected building geometry and height attributes, transformed into local simulation scenes | Attribution to the dataset creators listed in the source record; CC BY 4.0; creator metadata supplied in licenses/source_records.json |
| [LaDe](https://huggingface.co/datasets/Cainiao-AI/LaDe) | Selected delivery locations and temporal patterns used to construct simulated orders; not the complete delivery database | Cainiao-AI; Apache License 2.0; source revision be2cec02775cafc8d52230303f32134382bcc50b |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Road corridors, Shanghai municipality/district boundaries and transformed geographic layers | © OpenStreetMap contributors; Open Database License 1.0; attribution and share-alike conditions continue to apply to covered databases |
| [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) | Regional physical land context, version 5.1.1 | Public domain |

Licence texts and retrieved provider metadata are in licenses/. The files
acoustic_plan.json and acoustic_sources.json identify the individual audio
sources and derived outputs. Geometry has been selected and transformed for
simulation; the included operational records are simulated schedules.

The unused GADM-derived context geometry from an early draft is excluded from
this release. Final Shanghai administrative boundaries use OpenStreetMap.
Historical notes mentioning that draft are provenance records, not additional
redistribution permissions.
