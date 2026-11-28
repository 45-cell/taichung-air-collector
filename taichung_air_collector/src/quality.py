from collections import Counter
from datetime import timedelta
from .data_processor import number
from .utils import parse_time

def valid_pm25(r):
    try:
        v=number(r.get('pm25'))
        return v is not None and v>=0
    except (ValueError,TypeError):
        return False

def report(stations,rows,latest,stats,issues,client,districts,collected_at,source_status,gaps):
    times=[r['timestamp'] for r in rows]
    pm25=sum(valid_pm25(r) for r in rows)
    return dict(collected_at=collected_at.isoformat(),
        discovered_stations=len(stations),stations_by_type=dict(Counter(s['tier'] for s in stations)),
        stations_by_district={d:sum(s['district']==d for s in stations) for d in districts.names},
        stations_by_district_and_type={d:dict(Counter(s['tier'] for s in stations if s['district']==d)) for d in districts.names},
        stations_with_observations=len({r['station_id'] for r in rows}),
        pm25_valid_records=pm25,missing_pm25_records=sum(r.get('pm25') in (None,'') for r in rows),
        missing_pollutant_cells={k:sum(r.get(k) in (None,'') for r in rows) for k in ('aqi','pm25','pm10','o3')},
        invalid_pm25_records=len(rows)-pm25-sum(r.get('pm25') in (None,'') for r in rows),
        duplicate_records=stats['duplicates'],new_records=stats['added'],revisions=stats['revisions'],
        stale_observations=sum(parse_time(r['timestamp'])<collected_at-timedelta(hours=3) for r in rows),
        stale_latest_stations=sum(parse_time(r['timestamp'])<collected_at-timedelta(hours=3) for r in latest),
        earliest_observation=min(times,default=None),latest_observation=max(times,default=None),
        api_failed_attempts=client.failed_attempts,api_requests=client.requests,
        source_status=source_status,gap_blocks_remaining=gaps,anomaly_count=len(issues),
        timestamp_semantics='API five-minute time slot label (national usually hourly); not raw instrument timestamp',
        count_scope='Records returned and decoded in this run, before deduplication; latest is all saved observations',
        excluded_sources={'nongovernmental':'Frontend restricted to logged-in government users; not requested'})
