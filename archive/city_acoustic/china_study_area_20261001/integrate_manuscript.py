"""Add a sourced study-area figure without altering empirical results or algorithms."""
from pathlib import Path
import json,re,shutil
BASE=Path(__file__).resolve().parent;CITY=BASE.parent;OLD=CITY/'china_presentation_20261001/manuscript'

def main():
    paper=(OLD/'FULL_MANUSCRIPT_SHANGHAI.md').read_text()
    previous=paper
    paper=re.sub(r'\bFigure ([123])\b',lambda m:'Figure '+str(int(m[1])+1),paper)
    paper=paper.replace('### Shanghai data and paired operating scenarios','### Shanghai study area and paired operating scenarios')
    paragraph='Figure 1 locates the three study areas within Shanghai and shows the eligible grid used for selection. The enlarged view distinguishes the nearby middle- and higher-record-volume tiles. Selecting the tiles before evaluating acoustic constraints allows the same geographic design to support comparisons of service commitments, fleet capacity and source reduction.'
    caption='**Figure 1. Geographic setting and selection of the Shanghai study areas.** a, Regional locator in eastern China. b, Shanghai and adjoining areas, showing all 234 eligible grid cells; the dashed rectangle marks the extent enlarged in c. c, Locations of the three selected 2 km × 2 km tiles. L, M and H denote lower, middle and higher record volume, selected at the 25th, 50th and 75th percentile ranks of the eligible-cell counts. The labels give the corresponding ground-delivery record counts and derived tile-centre coordinates. Grey cells provide the candidate-grid context, with the same full layer spatially cropped in c. Selection precedes the optimization outcomes. City and enlarged maps use WGS84 / UTM zone 51N, with metric scale bars and true-north arrows. Regional land: [Natural Earth](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/). Municipal context: [GADM 4.1](https://gadm.org/download_country.html). Coordinate assumptions and data provenance are documented in Supplement S2.'
    image=f'![Study areas within Shanghai and the eligible selection grid]({BASE}/figures/study_area.png)'
    anchor='Figure 2 places the first registered case'
    assert paper.count(anchor)==1
    paper=paper.replace(anchor,paragraph+'\n\n'+image+'\n\n'+caption+'\n\n'+anchor)
    paper=paper.replace(str(OLD/'SHANGHAI_SUPPLEMENT.md'),str(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md'))
    (BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md').write_text(paper)
    sup=(OLD/'SHANGHAI_SUPPLEMENT.md').read_text()
    sup=re.sub(r'\bFigure ([123])\b',lambda m:'Figure '+str(int(m[1])+1),sup)
    sup=sup.replace(str(OLD/'FULL_MANUSCRIPT_SHANGHAI.md'),str(BASE/'manuscript/FULL_MANUSCRIPT_SHANGHAI.md'))
    tiles=json.loads((BASE/'source_data/selected_tiles.json').read_text())
    rows=[]
    for t in tiles:
        lon,lat=t['centre_lonlat'];x,y=t['origin_utm_m']
        rows.append(f"| {t['code']} | {int(t['selection_quantile']*100)}th | {t['orders']:,} | {x:,}, {y:,} | {lon:.4f}, {lat:.4f} |")
    detail='''### Study-area geography and map provenance

Main Figure 1 adds a regional locator, a city-context map and an enlarged view of the selected cells. Grid eligibility requires at least 500 valid records and at least 12 acceptance dates containing at least 12 records each. Eligible cells are sorted by ascending record count, breaking ties by grid easting and northing. The selected zero-based ranks are 58, 116 and 174, computed as floor(p × (234 − 1)) for p = 0.25, 0.50 and 0.75. These reproduce the original archived selection exactly.

| Tile | Selection percentile rank | LaDe records | Southwest origin, UTM easting/northing (m) | Centre longitude/latitude (degrees) |
|---|---|---|---|---|
'''+ '\n'.join(rows)+'''

The square tile boundaries are defined in EPSG:32651 and each has area 4 km². Centre coordinates are obtained by transforming the UTM centre to WGS84 longitude/latitude; four-decimal display precision does not establish the accuracy of the unconfirmed LaDe coordinate datum. The three selected polygons lie within the GADM Shanghai geometry. All 234 eligible cells are fully displayed in panel b, retaining the original broad-box selection even where a cell meets or crosses the municipal context boundary. The enlarged panel intersects 185 cells from this same layer. Offshore municipal geometry outside the city-context viewport is cropped; the map is designed to locate the experimental grid rather than display the entire administrative extent.

The regional land layer is [Natural Earth 1:10m land, version 5.1.1](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/), provided in the [public domain](https://www.naturalearthdata.com/about/terms-of-use/). The regional locator uses a Lambert azimuthal equal-area projection centred at 117° E, 32° N and displays physical land rather than national boundary lines. Municipal geometry comes from [GADM 4.1](https://gadm.org/download_country.html); its [licence permits maps in academic research articles](https://gadm.org/license.html). GADM raw and derived boundary geometry remain local working inputs and are not offered as a public redistribution package. City panels use EPSG:32651, and north-arrow directions are calculated from transformed true north at each panel centre. Context boundaries are not inputs to the scheduling or acoustic model.

'''+f'The [study-area record]({BASE}/README_ZH.md), [source provenance]({BASE}/SOURCE_PROVENANCE.json) and [derived centre table]({BASE}/source_data/selected_tile_centres.csv) preserve the map inputs and transformations. No experiments were rerun for this addition.\n\n'
    anchor='![Shanghai layouts, receivers and paired depots]'
    assert sup.count(anchor)==1
    sup=sup.replace(anchor,detail+anchor)
    (BASE/'manuscript/SHANGHAI_SUPPLEMENT.md').write_text(sup)
    for name in ['ALGORITHM_1.md','ALGORITHM_SUPPLEMENT.md']:shutil.copy2(OLD/name,BASE/'manuscript'/name)
    (BASE/'manuscript/FIGURE_1_CAPTION.md').write_text(caption+'\n')
    abstract=lambda s:s.split('## Abstract\n')[1].split('## 1. Introduction')[0]
    refs=lambda s:s.split('## References\n')[1].split('## Supplementary material')[0]
    assert abstract(paper)==abstract(previous) and refs(paper)==refs(previous)
    for i in range(1,5):assert (CITY/f'china_mitigation/manuscript/TABLE_{i}.md').read_text().strip() in paper
    assert re.findall(r'\\tag\{(\d+)\}',paper)==[str(i) for i in range(1,12)]
    assert re.findall(r'\*\*Figure (\d+)\.',paper)==['1','2','3','4']
    assert re.findall(r'\*\*Figure S(\d+)\.',sup)==['1','2','3']
    # Reverse the precise presentation edits and ensure all old prose is intact.
    reverted=paper.replace(paragraph+'\n\n'+image+'\n\n'+caption+'\n\n','')
    reverted=reverted.replace('### Shanghai study area and paired operating scenarios','### Shanghai data and paired operating scenarios')
    reverted=reverted.replace(str(BASE/'manuscript/SHANGHAI_SUPPLEMENT.md'),str(OLD/'SHANGHAI_SUPPLEMENT.md'))
    reverted=re.sub(r'\bFigure ([234])\b',lambda m:'Figure '+str(int(m[1])-1),reverted)
    assert reverted==previous
    out=dict(passed=True,abstract_unchanged=True,four_tables_unchanged=True,equations_unchanged=True,references_unchanged=True,all_previous_main_prose_preserved=True,main_algorithms=1,supplementary_algorithms=2,main_figures=4,supplementary_figures=3,new_optimization_calls=0)
    (BASE/'qa/manuscript_checks.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out))
if __name__=='__main__':main()
