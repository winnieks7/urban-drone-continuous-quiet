"""Fetch a bounded OSM snapshot of Shanghai and its district subrelations."""
from pathlib import Path
from datetime import datetime,timezone
import requests,json,hashlib
BASE=Path(__file__).resolve().parent
query='[out:json][timeout:60];relation(913067)->.city;(.city;relation(r.city)["admin_level"="6"];);out geom;'
(BASE/'raw/districts.overpassql').write_text(query+'\n')
headers={'User-Agent':'UrbanQuietResearch/0.3 (bounded academic district map query)','Accept':'application/json'}
metadata=dict(created_utc=datetime.now(timezone.utc).isoformat(),license='ODbL 1.0',license_url='https://www.openstreetmap.org/copyright',attribution='© OpenStreetMap contributors',query=query,attempts=[])
for endpoint in ['https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter']:
    try:
        r=requests.get(endpoint,params={'data':query},headers=headers,timeout=(15,65));r.raise_for_status();obj=r.json()
        assert obj.get('elements') and not obj.get('remark'),obj.get('remark')
        metadata['attempts'].append(dict(endpoint=endpoint,status='success'))
        metadata.update(endpoint=endpoint,bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest(),osm_base_timestamp=obj.get('osm3s',{}).get('timestamp_osm_base'),elements=len(obj['elements']))
        (BASE/'raw/districts_snapshot.json').write_bytes(r.content)
        print([(e['id'],e.get('tags',{}).get('name'),e.get('tags',{}).get('admin_level'),len(e.get('members',[]))) for e in obj['elements']]);break
    except Exception as e:
        metadata['attempts'].append(dict(endpoint=endpoint,status='failed',error=str(e)));print(type(e).__name__,str(e))
(BASE/'raw/districts_metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
assert 'sha256' in metadata,'No district snapshot downloaded'
