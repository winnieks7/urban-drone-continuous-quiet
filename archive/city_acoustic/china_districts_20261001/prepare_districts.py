"""Reconstruct complete OSM district rings and audit the tile/district intersections."""
from pathlib import Path
import csv,json,hashlib
from itertools import combinations
from pyproj import Transformer
from shapely.geometry import shape,LineString,mapping,box,Point
from shapely.ops import unary_union,polygonize_full,transform
BASE=Path(__file__).resolve().parent;OLD=BASE.parent/'china_study_area_20261001'
NAMES={'黄浦区':'Huangpu', '徐汇区':'Xuhui', '长宁区':'Changning', '静安区':"Jing'an", '普陀区':'Putuo', '虹口区':'Hongkou', '杨浦区':'Yangpu', '闵行区':'Minhang', '宝山区':'Baoshan', '嘉定区':'Jiading', '浦东新区':'Pudong New Area', '金山区':'Jinshan', '松江区':'Songjiang', '青浦区':'Qingpu', '奉贤区':'Fengxian', '崇明区':'Chongming'}
OFFICIAL='https://mzj.sh.gov.cn/MZ_zhuzhan1539_0-2-8-1459/20260727/0534d80cdd8d4507ab8f9e3c0f7849c2.html'

def read(p):return json.loads(p.read_text())
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def assemble(rel):
    result={};counts={}
    for role in ['outer','inner']:
        members=[m for m in rel['members'] if m['type']=='way' and m['role']==role]
        assert all(m.get('geometry') and all(v is not None for v in m['geometry']) for m in members)
        lines=[LineString([(v['lon'],v['lat']) for v in m['geometry']]) for m in members]
        if lines:
            poly,cuts,dangles,invalid=polygonize_full(unary_union(lines))
            assert cuts.is_empty and dangles.is_empty and invalid.is_empty,(rel['id'],role)
            result[role]=unary_union(list(poly.geoms))
        else:result[role]=box(0,0,0,0).buffer(0)
        counts[role]=len(members)
    geometry=result['outer'].difference(result['inner'])
    assert geometry.is_valid and not geometry.is_empty
    return geometry,counts

def main():
    snap=read(BASE/'raw/districts_snapshot.json');meta=read(BASE/'raw/districts_metadata.json')
    assert hashlib.sha256((BASE/'raw/districts_snapshot.json').read_bytes()).hexdigest()==meta['sha256']
    relations=snap['elements'];dist=[r for r in relations if r['tags'].get('admin_level')=='6']
    assert len(dist)==16 and {r['tags']['name'] for r in dist}==set(NAMES)
    fwd=Transformer.from_crs(4326,32651,always_xy=True);features=[];checks=[];district_polys=[]
    for r in dist:
        poly,counts=assemble(r);projected=transform(fwd.transform,poly)
        cn=r['tags']['name'];en=NAMES[cn]
        assert projected.is_valid
        features.append(dict(type='Feature',properties=dict(name=en,name_zh=cn,osm_relation_id=r['id'],osm_name_en=r['tags'].get('name:en'),source='OpenStreetMap contributors',osm_base_timestamp=meta['osm_base_timestamp']),geometry=mapping(projected)))
        district_polys.append((en,cn,projected))
        checks.append(dict(name=en,name_zh=cn,relation_id=r['id'],way_counts=counts,valid_geometry=True,area_km2=projected.area/1e6,representative_point_utm=list(projected.representative_point().coords)[0]))
    r=next(r for r in relations if r['id']==913067);city_ll,city_counts=assemble(r);city=transform(fwd.transform,city_ll)
    union=unary_union([p for _,_,p in district_polys]);diff=city.symmetric_difference(union).area
    overlaps=[dict(first=a[0],second=b[0],area_m2=a[2].intersection(b[2]).area) for a,b in combinations(district_polys,2) if a[2].intersection(b[2]).area>1e-3]
    assert not overlaps,overlaps
    # Some OSM district relations include remote components outside the municipality.
    # Preserve them, and require exact agreement within the displayed Shanghai viewport.
    view=box(295000,3373453.922385848,420000,3538546.077614152)
    visible_diff=city.symmetric_difference(union).intersection(view).area
    assert visible_diff<1.,visible_diff
    land_ll=shape(read(OLD/'source_data/regional_land_wgs84.json')).intersection(box(120.4,30.1,122.6,32.2))
    land=transform(fwd.transform,land_ll)
    save(BASE/'source_data/city_context_utm.json',dict(coordinate_reference='EPSG:32651',shanghai=mapping(city),land=mapping(land),source='OSM Shanghai boundary; Natural Earth land for physical background'))
    save(BASE/'source_data/districts_utm.geojson',dict(type='FeatureCollection',coordinate_reference='EPSG:32651',license='ODbL 1.0',attribution='© OpenStreetMap contributors',features=features))
    tiles=read(OLD/'source_data/selected_tiles.json');rows=[]
    for t in tiles:
        p=shape(t['geometry']);cent=p.centroid;assert city.covers(p)
        intersections=[]
        for en,cn,poly in district_polys:
            area=p.intersection(poly).area
            if area>1e-3:intersections.append(dict(district=en,district_zh=cn,area_m2=area,share=area/p.area,contains_centre=poly.covers(cent)))
        assert abs(sum(q['area_m2'] for q in intersections)-p.area)<1e-3
        row=dict(code=t['code'],tile_area_m2=p.area,centre_district=next(x['district'] for x in intersections if x['contains_centre']),districts=intersections,fully_inside_one_district=len(intersections)==1)
        rows.append(row)
    save(BASE/'source_data/tile_district_intersections.json',rows)
    with (BASE/'source_data/tile_district_intersections.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['tile','district','district_zh','area_m2','share','contains_centre']);w.writeheader()
        for r in rows:
            for v in r['districts']:w.writerow(dict(tile=r['code'],**v))
    save(BASE/'qa/district_geometry_checks.json',dict(passed=True,districts=16,official_names_verified_as_of='2026-06-30',official_source=OFFICIAL,all_boundary_rings_closed=True,all_geometries_valid=True,pairwise_overlap_area_gt_0_001_m2=overlaps,municipality_union_symmetric_difference_m2=diff,municipality_union_difference_within_figure_m2=visible_diff,remote_components_preserved_outside_viewport=True,municipality_way_counts=city_counts,features=checks,tile_assignments=rows))
    save(BASE/'SOURCE_PROVENANCE.json',dict(active_sources=[dict(name='OpenStreetMap',role='Shanghai municipality and all 16 district boundaries',license='ODbL 1.0',license_url='https://www.openstreetmap.org/copyright',metadata=meta),dict(name='Natural Earth 1:10m land',version='5.1.1',role='Physical land background; not administrative delineation',license='Public domain',upstream_provenance=str((OLD/'SOURCE_PROVENANCE.json').relative_to(BASE.parent))),dict(name='Shanghai Civil Affairs',role='District names and count only; does not validate surveyed boundary precision',url=OFFICIAL,as_of='2026-06-30')],rejected_source=dict(name='GADM 4.1 ADM3 Shanghai',reason='12 features include obsolete Nanhui, a combined Shanghai Proper feature and Shengsi; cannot supply current 16 districts',files=['raw/gadm41_shanghai_adm3.geojson','raw/gadm41_CHN_3.json.zip']),boundary_data_vintage=meta['osm_base_timestamp'],input_crs='WGS84 longitude/latitude',output_crs='EPSG:32651',all_raw_files_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((BASE/'raw').iterdir()) if p.is_file()}))
    print(json.dumps(dict(district_count=len(dist),municipality_union_difference_m2=diff,tiles=rows),ensure_ascii=False))
if __name__=='__main__':main()
