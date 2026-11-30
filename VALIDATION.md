# Release validation (30 November 2026)

The complete package was tested locally using the documented environments.

| Check | Result |
|---|---|
| Main-study table reconstruction | 23 CSV files and two runtime datasets match archived values |
| Parameter aggregation | All 390 settings and aggregate/resource tables match |
| Audio reconstruction | All 18 WAV files reprocessed; metrics and curves agree within 1e-10 numerical tolerance |
| Extended-budget restorations | All ten extended cases included; reconstructed CSV values match |
| Fresh optimization example | Group 0, 180 s quiet: all six required orders served; optimal solver status; independent geometry check passes |
| Current main/appendix plotting | Figures 1–8 and B1 rebuilt from package-relative inputs |
| Figure 5 plotted data | All 106 interval rows exactly match the manuscript source table |

Optimization/table checks used Python 3.12.14, NumPy 2.5.3 and SciPy 1.18.1.
Figures/audio used Python 3.11.5, NumPy 1.26.4, SciPy 1.17.1 and Matplotlib
3.7.2, with Shapely 2.0.2 and PyProj 3.6.1 for geographic figures. The fresh
single-group example completed in approximately 3.43 s on the local machine;
this is a release check, not an additional manuscript benchmark.

Complete reoptimization of the historical campaign was not repeated for
release. Scientific outcomes and original records were preserved. The main
figure reconstruction uses the final panel arrangements and labels; platform
font rendering and PDF metadata may differ from the exact exports supplied
in Figures.zip. Supplementary figure exports are included in that archive.
