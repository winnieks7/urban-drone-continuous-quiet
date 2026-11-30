"""Derive geographic context from frozen selection inputs and sourced vector data."""
from pathlib import Path
import csv,hashlib,json,zipfile
import fiona
from pyproj import Transformer
from shapely.geometry import shape,box,mapping,Point
from shapely.ops import transform,unary_union
from shapely import make_valid
BASE=Path(__file__).resolve().parent;CITY=BASE.parent

def save(name,obj): (BASE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    audit=json.loads((CITY/'china_scene/order_audit.json').read_text())
    rows=list(csv.DictReader((CITY/'china_scene/inputs/all_2km_tile_counts.csv').open()))
    eligible=[{k:int(float(v)) for k,v in r.items()} for r in rows if int(r['orders'])>=500 and float(r['days_with_12_orders'])>=12]
    eligible.sort(key=lambda r:(r['orders'],r['tile_x'],r['tile_y']))
    assert len(eligible)==audit['eligible_tiles']==234
    to_utm=Transformer.from_crs(4326,32651,always_xy=True)
    to_ll=Transformer.from_crs(32651,4326,always_xy=True)
    tiles=[]
    for code,rec in zip(['L','M','H'],audit['pilot_regions']):
        rank=int(rec['selection_quantile']*(len(eligible)-1))
        row=eligible[rank]
        assert row['tile_x']==rec['tile_x'] and row['tile_y']==rec['tile_y'] and row['orders']==rec['orders']
        x,y=row['tile_x']*2000,row['tile_y']*2000
        p=box(x,y,x+2000,y+2000);centre=list(to_ll.transform(x+1000,y+1000))
        tiles.append(dict(code=code,name=rec['name'],rank_zero_based=rank,selection_quantile=rec['selection_quantile'],orders=rec['orders'],origin_utm_m=[x,y],centre_lonlat=centre,geometry=mapping(p)))
    selected={(r['tile_x'],r['tile_y']):code for code,r in zip(['L','M','H'],audit['pilot_regions'])}
    features=[]
    for rank,r in enumerate(eligible):
        x,y=r['tile_x']*2000,r['tile_y']*2000
        features.append(dict(type='Feature',properties={**r,'rank_zero_based':rank,'selected_code':selected.get((r['tile_x'],r['tile_y']), '')},geometry=mapping(box(x,y,x+2000,y+2000))))
    save('source_data/eligible_cells_utm.geojson',dict(type='FeatureCollection',coordinate_reference='EPSG:32651; metres',features=features))
    save('source_data/selected_tiles.json',tiles)
    with (BASE/'source_data/selected_tile_centres.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['code','tile','selection_quantile','records','easting_m','northing_m','longitude_deg','latitude_deg'])
        for t in tiles:w.writerow([t['code'],t['name'],t['selection_quantile'],t['orders'],t['origin_utm_m'][0]+1000,t['origin_utm_m'][1]+1000,*t['centre_lonlat']])
    z=zipfile.ZipFile(BASE/'raw/gadm41_CHN_1.json.zip');g=json.loads(z.read('gadm41_CHN_1.json'))
    sh=[f for f in g['features'] if f['properties']['NAME_1']=='Shanghai'];assert len(sh)==1
    municipality=transform(to_utm.transform,make_valid(shape(sh[0]['geometry'])))
    region=box(120.4,30.1,122.6,32.2)
    land=unary_union([make_valid(shape(f['geometry'])).intersection(region) for f in g['features'] if shape(f['geometry']).intersects(region)])
    context=dict(shanghai=mapping(municipality),land=mapping(transform(to_utm.transform,land)),coordinate_reference='EPSG:32651',source='GADM 4.1; academic use; local derived working file, no public raw-data redistribution')
    save('source_data/city_context_utm.json',context)
    z=zipfile.ZipFile(BASE/'raw/ne_10m_land.zip')
    reader=fiona.open('zip://'+str(BASE/'raw/ne_10m_land.zip'))
    crop=box(90,5,145,60)
    shapes=[]
    for rec in reader:
        poly=shape(rec['geometry'])
        if poly.intersects(crop):
            q=make_valid(poly).intersection(crop)
            if not q.is_empty:shapes.append(q)
    reader.close()
    save('source_data/regional_land_wgs84.json',mapping(unary_union(shapes)))
    checks=[]
    for t in tiles:
        p=shape(t['geometry']);assert p.area==4000000
        assert municipality.covers(p),t['code']
        checks.append(dict(code=t['code'],area_m2=p.area,centre_lonlat=t['centre_lonlat'],fully_inside_gadm_shanghai=True))
    allgeom=unary_union([shape(f['geometry']) for f in features])
    save('qa/data_checks.json',dict(passed=True,eligible_grid_cells=len(eligible),selection_rule_reproduced=True,selected_tile_checks=checks,eligible_bounds_utm=list(allgeom.bounds),municipal_bounds_utm=list(municipality.bounds),municipal_context_only=True,source_rows_used=len(rows),new_optimization_calls=0))
    sources=[dict(source='Natural Earth 1:10m land',version='5.1.1',role='Regional locator only',license='Public domain',license_url='https://www.naturalearthdata.com/about/terms-of-use/',citation_url='https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/'),dict(source='GADM',version='4.1',role='Shanghai municipality and adjacent land context',license='Academic and non-commercial use; publishing academic article maps permitted; raw/derived geometry not offered for public redistribution',license_url='https://gadm.org/license.html',citation_url='https://gadm.org/download_country.html'),dict(source='geoBoundaries CHN ADM1',role='Candidate evaluated but not used in final maps because the municipality geometry is coarse',license='Public Domain per downloaded provider metadata')]
    save('SOURCE_PROVENANCE.json',dict(sources=sources,downloads=json.loads((BASE/'raw/download_manifest.json').read_text()),raw_hashes={p.name:sha(p) for p in sorted((BASE/'raw').iterdir()) if p.is_file()},working_parcel_crs_assumption='WGS84 for LaDe tile assignment; not independently confirmed',tile_projection='EPSG:32651',boundaries_do_not_change_the_experiment=True))
    print(json.dumps({'passed':True,'eligible_cells':len(eligible),'tile_checks':checks,'eligible_bounds':allgeom.bounds,'city_bounds':municipality.bounds}))
if __name__=='__main__':main()
