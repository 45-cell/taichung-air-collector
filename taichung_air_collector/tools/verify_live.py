"""Read-only validation of real outputs. Never synthesizes measurements."""
import sys, json, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.utils import read_csv, write_json, FIELDS, parse_time
from src.storage import Storage
from src.station_manager import Districts

root=Path(__file__).resolve().parents[1]
storage=Storage(root/'data')
rows=[r for p in storage.paths() for r in read_csv(p)]
keys=[(r['station_id'],r['timestamp']) for r in rows]
snapshot={r['station_id']+'|'+r['timestamp']:hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest() for r in rows}
path=root/'docs/live_baseline.json'
if sys.argv[-1]=='baseline':
    write_json(path,dict(rows=len(rows),records=snapshot))
    print('baseline',len(rows))
else:
    old=json.loads(path.read_text(encoding='utf8'))
    assert len(keys)==len(set(keys)),'duplicate station + timestamp'
    assert all(snapshot[k]==v for k,v in old['records'].items()),'old records changed'
    assert len(rows)>old['rows'],'history did not grow'
    districts=Districts(root/'data/boundaries/taichung_districts.geojson')
    assert all(districts.locate(r['lon'],r['lat'])==r['district'] for r in rows)
    assert all(list(r)==FIELDS for r in rows)
    assert all(parse_time(r[k]).utcoffset().total_seconds()==28800 for r in rows for k in ('timestamp','collected_at'))
    assert all(r[k]=='' for r in rows for k in ('aqi','pm10','o3'))
    assert any(float(r['pm25'])>=0 for r in rows if r['pm25'])
    latest=read_csv(root/'data/latest.csv')
    assert len(latest)==len({r['station_id'] for r in latest})
    result=dict(checked_at=__import__('src.utils',fromlist=['now']).now().isoformat(),
        baseline_records=old['rows'],total_records=len(rows),new_history_records=len(rows)-old['rows'],
        all_baseline_records_preserved=True,duplicate_keys=0,
        all_coordinates_in_taichung=True,all_times_utc8=True,csv_fields=FIELDS,
        latest_stations=len(latest),pm25_valid_records=sum(r['pm25']!='' and float(r['pm25'])>=0 for r in rows),
        earliest=min(r['timestamp'] for r in rows),latest=max(r['timestamp'] for r in rows))
    write_json(root/'docs/live_validation.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
