"""End-to-end pipeline test with a clearly synthetic API, all files in tmp_path."""
import argparse
import shutil
from pathlib import Path
import main
from src.utils import parse_time, read_csv, read_json

def test_exact_time_range_then_idempotent_rerun(tmp_path,monkeypatch):
    clock=parse_time('2026-11-29T11:00')
    monkeypatch.setattr(main,'now',lambda:clock)
    class SyntheticClient:
        requests=0
        failed_attempts=0
        def __init__(self,*a):
            pass
        def stations(self,source):
            return [dict(_id='16',name='SYNTHETIC_TEST_STATION',lon=120.6465,lat=24.1788)]
        def observations(self,*a,**k):
            return {'status':'success','data':{'10':'a|b|c|d|e|f|10|11|12|13|14|15'}}
    monkeypatch.setattr(main,'AirClient',SyntheticClient)
    source=Path(main.ROOT)/'data/boundaries/taichung_districts.geojson'
    target=tmp_path/'data/boundaries/taichung_districts.geojson'
    target.parent.mkdir(parents=True)
    shutil.copyfile(source,target)
    from test_scheduler import config
    c=config()
    c['sources']=['government']
    args=argparse.Namespace(start='2026-11-29T10:15',end='2026-11-29T10:30',backfill_hours=None)
    assert main.collect(c,args,root=tmp_path)==0
    path=tmp_path/'data/processed/taichung_air_2026-11.csv'
    rows=read_csv(path)
    assert [r['timestamp'][14:16] for r in rows]==['15','20','25','30']
    before=path.read_bytes()
    assert main.collect(c,args,root=tmp_path)==0
    assert path.read_bytes()==before
    q=read_json(tmp_path/'data/quality/latest.json')
    assert q['new_records']==0 and q['duplicate_records']==4
    assert len(q['stations_by_district'])==29
