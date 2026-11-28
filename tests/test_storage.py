from src.storage import Storage
from src.utils import read_csv, FIELDS, parse_time, run_lock
import pytest

def test_append_idempotence_and_utf8(tmp_path,row,station):
    s=Storage(tmp_path)
    s.save_stations([station])
    assert s.save([row,row])==dict(added=1,duplicates=1,revisions=0)
    path=tmp_path/'processed/taichung_air_2026-11.csv'
    before=path.read_bytes()
    assert s.save([row])['added']==0
    assert before==path.read_bytes()
    assert list(read_csv(path)[0])==FIELDS
    s.save([dict(row,timestamp='2026-12-01T00:00:00+08:00')])
    assert len(s.paths())==2
    assert s.latest()[0]['timestamp'].startswith('2026-12')
    assert path.read_bytes()==before

def test_missing_fill_and_conflict_audit(tmp_path,row):
    s=Storage(tmp_path)
    s.save([dict(row,pm25=None)])
    assert read_csv(s.paths()[0])[0]['pm25']==''
    s.save([row])
    assert read_csv(s.paths()[0])[0]['pm25']=='16'
    s.save([dict(row,pm25=99)])
    assert read_csv(s.paths()[0])[0]['pm25']=='16'
    assert len(read_csv(tmp_path/'revisions.csv'))==2

def test_shard_migration_and_replay(tmp_path,row):
    s=Storage(tmp_path,shard_bytes=1)
    s.save([row,dict(row,timestamp='2026-11-28T11:00:00+08:00')])
    assert not (tmp_path/'processed/taichung_air_2026-11.csv').exists()
    assert len(s.paths())==2
    assert s.save([row])['added']==0
    assert len(s.recent(parse_time('2026-11-01')))==2

def test_os_lock(tmp_path):
    with run_lock(tmp_path/'lock'):
        with pytest.raises(OSError):
            with run_lock(tmp_path/'lock'):
                pass
