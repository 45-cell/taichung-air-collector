import argparse
import logging
import sys
import time
from datetime import timedelta
from pathlib import Path

import yaml

from src.collector import AirClient, APIError
from src.data_processor import unpack, hourly_means
from src.quality import report, valid_pm25
from src.station_manager import Districts, normalize_stations
from src.storage import Storage
from src.utils import now, parse_time, read_json, write_json, write_csv, run_lock, setup_logging

ROOT=Path(__file__).resolve().parent

def hours_between(start,end):
    h=start.replace(minute=0,second=0,microsecond=0)
    while h<=end:
        yield h
        h+=timedelta(hours=1)

def plan_blocks(config,stations,stored,state,clock,start=None,end=None,backfill=None,apply_limit=True):
    hcfg=config['history']
    oldest=clock.replace(minute=0,second=0,microsecond=0)-timedelta(hours=hcfg['available_hours']-1)
    end=end or clock
    if end>clock or (start and start<oldest) or (start and start>end):
        raise ValueError('時間範圍必須位於可取得的最近72個小時時槽內，且 start <= end <= now')
    explicit=start is not None or backfill is not None
    if backfill is not None and not 1<=backfill<=hcfg['available_hours']:
        raise ValueError('backfill-hours 必須介於 1 與 available_hours')
    first=not bool(state.get('initialized'))
    start=start or max(oldest,clock.replace(minute=0,second=0,microsecond=0)-timedelta(
        hours=(backfill or (hcfg['initial_hours'] if first else hcfg['repair_hours']))-1))
    valid=set((r['station_id'],r['timestamp']) for r in stored if valid_pm25(r))
    grouped={source:[s for s in stations if s['source_type']==source] for source in config['sources']}
    candidates=[]
    for hour in hours_between(start,end):
        for source,ss in grouped.items():
            if not ss:
                continue
            count=1 if source=='national' else 12
            expected=[(s['station_id'],(hour+timedelta(minutes=i*5)).isoformat())
                      for s in ss for i in range(count) if hour+timedelta(minutes=i*5)<=clock]
            missing=sum(k not in valid for k in expected)
            recent=hour>=clock-timedelta(hours=hcfg['refresh_recent_hours'])
            if not (explicit or missing or recent):
                continue
            key=source+'|'+hour.isoformat()
            last=state.get('attempts',{}).get(key)
            if not explicit and not recent and last and parse_time(last)>clock-timedelta(hours=hcfg['gap_retry_hours']):
                continue
            candidates.append((hour,source,missing))
    # Refresh recent data first; then prefer least-recently attempted gaps,
    # with expiring hours first. Permanent school no_data cannot starve old gaps.
    def priority(block):
        hour,source,missing=block
        if hour>=clock-timedelta(hours=hcfg['refresh_recent_hours']):
            return (0,-hour.timestamp(),source)
        last=state.get('attempts',{}).get(source+'|'+hour.isoformat())
        return (1,parse_time(last).timestamp() if last else 0,hour.timestamp(),source)
    candidates.sort(key=priority)
    if explicit or not apply_limit:
        return candidates,0
    limit=hcfg['max_blocks_per_run']
    return candidates[:limit],len(candidates[limit:])

def prune(root,config):
    clock=now().timestamp()
    raw=root/'data/raw'
    raw.mkdir(parents=True,exist_ok=True)
    for p in raw.glob('*'):
        if p.is_file() and p.name!='.gitkeep' and clock-p.stat().st_mtime>config['retention']['raw_days']*86400:
            p.unlink()
    bundles={}
    for p in raw.glob('*'):
        if p.is_file() and p.name!='.gitkeep':
            bundles.setdefault(p.name.split('.',1)[0],[]).append(p)
    groups=sorted(bundles.values(),key=lambda group:min(p.stat().st_mtime for p in group))
    size=sum(p.stat().st_size for group in groups for p in group)
    for group in groups:
        if size<=config['retention']['raw_max_mb']*1024*1024:
            break
        for p in group:
            size-=p.stat().st_size
            p.unlink()
    for p in (root/'data/quality').glob('run_*.json'):
        if clock-p.stat().st_mtime>config['retention']['report_days']*86400:
            p.unlink()

def collect(config,args,root=ROOT):
    clock=now()
    data=root/'data'
    storage=Storage(data)
    state=read_json(data/'state.json',{'attempts':{}})
    client=AirClient(config['http'],data/'raw')
    districts=Districts(data/'boundaries/taichung_districts.geojson')
    stations=[]
    issues=[]
    status={}
    failed=False
    for source in config['sources']:
        try:
            raw=client.stations(source)
            ss,anomalies=normalize_stations(raw,source,districts)
            stations.extend(ss)
            issues.extend(anomalies)
            status[source]=dict(discovered_global=len(raw),discovered_taichung=len(ss),blocks=0,no_data_blocks=0,errors=0)
        except (APIError,ValueError) as e:
            failed=True
            logging.exception('Station discovery failed: %s',source)
            status[source]={'error':str(e)}
    storage.save_stations(stations)
    window=clock.replace(minute=0,second=0,microsecond=0)-timedelta(hours=config['history']['available_hours']-1)
    stored=storage.recent(window)
    start=parse_time(args.start) if args.start else None
    end=parse_time(args.end) if args.end else None
    blocks,deferred=plan_blocks(config,stations,stored,state,clock,start,end,args.backfill_hours)
    rows=[]
    for hour,source,missing in blocks:
        try:
            payload=client.observations(source,hour,current=hour==clock.replace(minute=0,second=0,microsecond=0))
            received_at=now()
            decoded,anomalies=unpack(payload,[s for s in stations if s['source_type']==source],hour,received_at,districts,config['quality']['high_pm25'])
            if start:
                decoded=[r for r in decoded if start<=parse_time(r['timestamp'])<=(end or clock)]
            rows.extend(decoded)
            issues.extend(dict(source=source,**r) for r in anomalies)
            status[source]['blocks']+=1
            status[source]['no_data_blocks']+=int(payload['status']=='no_data' or not payload.get('data'))
            state['attempts'][source+'|'+hour.isoformat()]=clock.isoformat()
            logging.info('%s %s observations=%d missing_slots_before=%d',source,hour.isoformat(),len(decoded),missing)
        except (APIError,ValueError) as e:
            failed=True
            status[source]['errors']+=1
            issues.append(dict(source=source,hour=hour.isoformat(),reason=str(e)))
            logging.exception('Observation failed: %s %s',source,hour)
    stats=storage.save(rows)
    recent=storage.recent(window)
    latest=storage.latest(recent)
    # Rebuild only touched monthly means, using every saved slot in each month.
    days={r['timestamp'][:10] for r in rows}
    for day in days:
        day_rows=storage.recent(parse_time(day))
        write_csv(data/'hourly'/f'pm25_hourly_{day}.csv',hourly_means(r for r in day_rows if r['timestamp'][:10]==day),
            ['station_id','hour','pm25_mean','valid_samples','unit','method'])
    remaining,_=plan_blocks(config,stations,recent,{'initialized':True,'attempts':{}},clock,apply_limit=False)
    quality=report(stations,rows,latest,stats,issues,client,districts,clock,status,sum(n>0 for h,s,n in remaining))
    quality['missing_station_slots_in_repair_window']=sum(n for h,s,n in remaining)
    quality['missing_slots_note']='Assumes 5-minute slots for micro/school and 1-hour slots for national; absence is not a fabricated record'
    storage.save_flags(issues)
    observed={r['station_id'] for r in latest}
    valid={r['station_id'] for r in latest if valid_pm25(r)}
    quality['stations_without_observations']=len({s['station_id'] for s in stations}- {r['station_id'] for r in rows})
    quality['latest_stations_with_valid_pm25']=len(valid)
    distribution=[]
    for district in districts.names:
        ss=[s for s in stations if s['district']==district]
        distribution.append(dict(district=district,total=len(ss),government_micro=sum(s['tier']=='government_micro' for s in ss),
            school=sum(s['tier']=='school' for s in ss),national=sum(s['tier']=='national' for s in ss),
            stations_with_saved_observations=sum(s['station_id'] in observed for s in ss),
            stations_with_valid_latest_pm25=sum(s['station_id'] in valid for s in ss)))
    write_csv(data/'station_distribution.csv',distribution,
        ['district','total','government_micro','school','national','stations_with_saved_observations','stations_with_valid_latest_pm25'])
    quality['stale_observations']=sum(parse_time(r['timestamp'])<clock-timedelta(hours=config['quality']['stale_hours']) for r in rows)
    quality['stale_latest_stations']=sum(parse_time(r['timestamp'])<clock-timedelta(hours=config['quality']['stale_hours']) for r in latest)
    quality['deferred_blocks']=deferred
    quality['run_status']='partial_failure' if failed else 'completed'
    quality['anomalies']=issues
    write_json(data/'quality/latest.json',quality)
    write_json(data/'quality'/('run_'+clock.strftime('%Y%m%dT%H%M%S')+'.json'),quality)
    state['attempts']={k:v for k,v in state['attempts'].items() if parse_time(k.split('|',1)[1])>=window}
    state['initialized']=True
    state['last_run']=clock.isoformat()
    # Persist checkpoint after CSVs; a crash before this only causes safe replay.
    write_json(data/'state.json',state)
    prune(root,config)
    logging.info('Done discovered=%s added=%s duplicates=%s failures=%s',len(stations),stats['added'],stats['duplicates'],client.failed_attempts)
    print(f"stations={len(stations)} added={stats['added']} duplicates={stats['duplicates']} pm25_valid={quality['pm25_valid_records']}")
    return 1 if failed or not stations else 0

def main():
    p=argparse.ArgumentParser(description='臺中市 aiR 空氣網公開資料蒐集器')
    p.add_argument('--config',type=Path,default=ROOT/'config.yaml')
    p.add_argument('--start',help='ISO 8601; 無時區視為 Asia/Taipei')
    p.add_argument('--end')
    p.add_argument('--backfill-hours',type=int)
    p.add_argument('--daemon',action='store_true',help='本機依 interval_minutes 重複執行')
    args=p.parse_args()
    config=yaml.safe_load(args.config.read_text(encoding='utf8'))
    if config.get('timezone')!='Asia/Taipei' or config['interval_minutes']<=0:
        p.error('timezone must be Asia/Taipei; interval_minutes must be positive')
    if not set(config['sources'])<= {'government','national','school'}:
        p.error('Only verified public sources are supported')
    if args.end and not args.start:
        p.error('--end requires --start')
    if args.start and args.backfill_hours:
        p.error('--start and --backfill-hours are mutually exclusive')
    setup_logging(ROOT)
    while True:
        try:
            with run_lock(ROOT/'data/.collector.lock'):
                code=collect(config,args)
        except Exception:
            logging.exception('Collection aborted; previously saved history retained')
            code=1
        if not args.daemon:
            return code
        time.sleep(config['interval_minutes']*60)

if __name__=='__main__':
    sys.exit(main())
