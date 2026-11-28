"""Repeat a stable saved real hour and verify byte-identical history."""
import hashlib, pathlib, subprocess, sys, os
from datetime import timedelta
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from src.utils import now, parse_time, read_csv, read_json, write_json
from src.storage import Storage

root=pathlib.Path(__file__).resolve().parents[1]
storage=Storage(root/'data')
clock=now()
rows=storage.recent(clock-timedelta(hours=70))
hour=min(parse_time(r['timestamp']).replace(minute=0,second=0,microsecond=0) for r in rows
         if parse_time(r['timestamp'])<clock-timedelta(hours=2))
def hashes():
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in storage.paths()}
before=hashes()
command=[sys.executable,str(root/'main.py'),'--start',hour.isoformat(),'--end',(hour+timedelta(minutes=55)).isoformat()]
env=os.environ.copy()
if env.get('PYTHONPATH'):
    env['PYTHONPATH']=os.pathsep.join(str(pathlib.Path(p).resolve()) for p in env['PYTHONPATH'].split(os.pathsep) if p)
r=subprocess.run(command,cwd=root,env=env)
assert r.returncode==0
after=hashes()
q=read_json(root/'data/quality/latest.json')
assert before==after,'History changed during fixed-window replay'
assert q['new_records']==0 and q['duplicate_records']>0
write_json(root/'docs/idempotence_validation.json',dict(checked_at=now().isoformat(),hour=hour.isoformat(),
    history_byte_identical=before==after,history_hashes=after,new_records=q['new_records'],duplicate_records=q['duplicate_records'],
    api_failed_attempts=q['api_failed_attempts']))
print('REPLAY VERIFIED:',q['duplicate_records'],'duplicates; byte-identical history')
