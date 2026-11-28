from pathlib import Path
import yaml
import pytest
from main import plan_blocks
from src.utils import parse_time

def config():
    return yaml.safe_load((Path(__file__).resolve().parents[1]/'config.yaml').read_text(encoding='utf8'))

def test_backfill_window_limit(station):
    clock=parse_time('2026-11-29T00:00')
    with pytest.raises(ValueError):
        plan_blocks(config(),[station],[],{},clock,backfill=73)
    blocks,deferred=plan_blocks(config(),[station],[],{},clock,backfill=72)
    assert len(blocks)==72 and deferred==0

def test_recent_gaps_retried_and_old_gaps_backoff(station):
    c=config()
    c['history']['repair_hours']=6
    clock=parse_time('2026-11-29T10:00')
    old=clock.replace(hour=5)
    state={'initialized':True,'attempts':{'government|'+old.isoformat():clock.isoformat()}}
    blocks,_=plan_blocks(c,[station],[],state,clock)
    assert not any(h==old for h,s,n in blocks)
    assert any(h==clock for h,s,n in blocks)

def test_workflow_structure():
    path=Path(__file__).resolve().parents[1]/'.github/workflows/collect.yml'
    # BaseLoader preserves YAML 1.2's `on` as a string.
    w=yaml.load(path.read_text(),Loader=yaml.BaseLoader)
    assert w['on']['schedule'][0]['cron']=='17 * * * *'
    assert 'workflow_dispatch' in w['on']
    assert w['permissions']['contents']=='write'
    assert w['concurrency']['cancel-in-progress']=='false'
    text=path.read_text()
    assert 'git diff --cached --quiet' in text and 'git push origin HEAD' in text

def test_expiring_unattempted_gap_is_not_starved(station):
    c=config()
    c['history']['max_blocks_per_run']=5
    clock=parse_time('2026-11-29T10:00')
    blocks,_=plan_blocks(c,[station],[],{'initialized':True,'attempts':{}},clock)
    assert blocks[-1][0]==parse_time('2026-11-26T11:00')
