import json
from collections import defaultdict
from .utils import FIELDS, STATION_FIELDS, read_csv, write_csv, parse_time

class Storage:
    def __init__(self,root,shard_bytes=40*1024*1024):
        self.root=root
        self.shard_bytes=shard_bytes
        (root/'processed').mkdir(parents=True,exist_ok=True)
        for path in (root/'processed').glob('taichung_air_*.csv'):
            if (path.parent/path.stem[-7:]).exists():
                self.split_month(path,read_csv(path))

    def split_month(self,path,rows):
        shards=defaultdict(list)
        for r in rows:
            shards[r['timestamp'][:13]].append(r)
        for hour,records in shards.items():
            target=path.parent/path.stem[-7:]/f'taichung_air_{hour}.csv'
            merged={(r['station_id'],r['timestamp']):r for r in read_csv(target)}
            # Prefer newer shard values on resumed migration.
            for r in records:
                merged.setdefault((r['station_id'],r['timestamp']),r)
            write_csv(target,sorted(merged.values(),key=lambda r:(r['timestamp'],r['station_id'])))
        path.unlink()

    def save_stations(self,stations):
        previous={r['station_id']:r for r in read_csv(self.root/'stations.csv')}
        previous.update({s['station_id']:s for s in stations})
        write_csv(self.root/'stations.csv',[previous[k] for k in sorted(previous)],STATION_FIELDS)

    def save(self,rows):
        groups=defaultdict(list)
        for r in rows:
            month=r['timestamp'][:7]
            folder=self.root/'processed'/month
            path=folder/f'taichung_air_{r["timestamp"][:13]}.csv' if folder.exists() else self.root/'processed'/f'taichung_air_{month}.csv'
            groups[path].append(r)
        added=duplicates=0
        revisions=[]
        for path,incoming in sorted(groups.items()):
            previous=read_csv(path)
            index={(r['station_id'],r['timestamp']):r for r in previous}
            changed=False
            for row in incoming:
                r={k:'' if row.get(k) is None else str(row.get(k,'')) for k in FIELDS}
                key=(r['station_id'],r['timestamp'])
                if key not in index:
                    index[key]=r
                    added+=1
                    changed=True
                else:
                    duplicates+=1
                    old=index[key]
                    # Recover missing values only. Preserve competing nonempty readings.
                    fill={k:r[k] for k in ('pm25','aqi','pm10','o3') if old[k]=='' and r[k]!=''}
                    conflict=any(old[k] and r[k] and float(old[k])!=float(r[k]) for k in ('pm25','aqi','pm10','o3'))
                    if fill or conflict:
                        revisions.append(dict(station_id=r['station_id'],timestamp=r['timestamp'],
                            observed_at=r['collected_at'],action='fill_missing' if fill else 'conflict_first_value_preserved',
                            original=json.dumps(old,ensure_ascii=False),incoming=json.dumps(r,ensure_ascii=False)))
                    if fill:
                        old.update(fill)
                        changed=True
            if changed:
                write_csv(path,sorted(index.values(),key=lambda r:(r['timestamp'],r['station_id'])))
                # GitHub blocks individual files >100 MiB. Migrate only after
                # all hourly replacements exist. Replay is safe after a crash.
                if path.parent.name=='processed' and path.stat().st_size>self.shard_bytes:
                    self.split_month(path,index.values())
        if revisions:
            path=self.root/'revisions.csv'
            records=read_csv(path)+revisions
            fields=['station_id','timestamp','observed_at','action','original','incoming']
            write_csv(path,records,fields)
        return dict(added=added,duplicates=duplicates,revisions=len(revisions))

    def latest(self,recent_rows=None):
        if recent_rows is not None and (self.root/'latest.csv').exists():
            latest={r['station_id']:r for r in read_csv(self.root/'latest.csv')}
            for r in recent_rows:
                key=r['station_id']
                if key not in latest or r['timestamp']>=latest[key]['timestamp']:
                    latest[key]=r
            write_csv(self.root/'latest.csv',[latest[k] for k in sorted(latest)])
            return list(latest.values())
        # Full rebuild when the cache is missing or explicitly requested.
        known={s['station_id'] for s in read_csv(self.root/'stations.csv')}
        latest={}
        for path in self.paths(reverse=True):
            for r in read_csv(path):
                key=r['station_id']
                if key not in latest or r['timestamp']>latest[key]['timestamp']:
                    latest[key]=r
            if known <= latest.keys():
                break
        write_csv(self.root/'latest.csv',[latest[k] for k in sorted(latest)])
        return list(latest.values())

    def recent(self,start):
        rows=[]
        for p in self.paths():
            if p.name[len('taichung_air_'):][:7] >= start.strftime('%Y-%m'):
                if p.parent.name!='processed' and parse_time(p.stem[len('taichung_air_'):])<start.replace(minute=0,second=0,microsecond=0):
                    continue
                rows.extend(r for r in read_csv(p) if parse_time(r['timestamp'])>=start)
        return rows

    def paths(self,reverse=False):
        return sorted((self.root/'processed').rglob('taichung_air_*.csv'),
                      key=lambda p:p.name,reverse=reverse)

    def save_flags(self,issues):
        grouped=defaultdict(list)
        for r in issues:
            if r.get('station_id') and r.get('timestamp'):
                grouped[r['timestamp'][:10]].append(r)
        for day,records in grouped.items():
            path=self.root/'flags'/f'flags_{day}.csv'
            merged={(r['station_id'],r['timestamp'],r['reason'],r.get('raw_token','')):r for r in read_csv(path)+records}
            write_csv(path,[merged[k] for k in sorted(merged)],['station_id','timestamp','reason','raw_token'])
