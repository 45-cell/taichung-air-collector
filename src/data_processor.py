import math
import re
from datetime import timedelta
from .utils import FIELDS, parse_time

def number(value, hexadecimal=False):
    if value is None or str(value).strip() in ('','-','NA','N/A','null'):
        return None
    value = int(str(value),16) if hexadecimal else float(value)
    if not math.isfinite(value):
        raise ValueError('nonfinite_value')
    return value

def unpack(payload, stations, hour, collected_at, districts, high_pm25=300):
    """Decode the website's 5-minute slots; timestamp is its slot label."""
    rows, issues = [], []
    index = {s['source_id']:s for s in stations}
    if payload.get('status') == 'no_data':
        return rows, [dict(reason='api_no_data',hour=hour.isoformat())]
    for hex_id, packed in payload.get('data',{}).items():
        try:
            s = index.get(str(int(hex_id,16)))
        except ValueError:
            issues.append(dict(reason='invalid_hex_station_id',id=hex_id))
            continue
        if s is None:
            continue
        if not isinstance(packed,str) or len(packed.split('|')) > 12:
            raise ValueError('Packed schema changed: expected <=12 time slots')
        for i, token in enumerate(packed.split('|')):
            timestamp = hour+timedelta(minutes=i*5)
            # An empty slot is absence, not an observation with a manufactured time.
            if not token or timestamp > collected_at:
                continue
            parts = token.split(',')
            r = {k:s.get(k,'') for k in FIELDS}
            r.update(timestamp=timestamp.isoformat(),collected_at=collected_at.isoformat())
            reasons=[]
            try:
                if parts[0] and s['source_type'] != 'school' and not re.fullmatch(r'-?[0-9a-fA-F]+',parts[0]):
                    raise ValueError('invalid_hex_value')
                r['pm25'] = number(parts[0],hexadecimal=s['source_type']!='school')
            except (TypeError,ValueError) as e:
                r['pm25']=None
                reasons.append(str(e))
            if r['pm25'] is None:
                reasons.append('missing_pm25')
            elif r['pm25'] < 0:
                reasons.append('negative_pm25_preserved')
            elif r['pm25'] > high_pm25:
                reasons.append('high_pm25_preserved')
            if len(parts)==2:
                reasons.append('source_quality_flag:'+parts[1])
            elif len(parts)==3:
                try:
                    # Website decodes optional fields as [latitude, longitude].
                    lat,lon=float(parts[1]),float(parts[2])
                    district=districts.locate(lon,lat)
                    if not district:
                        issues.append(dict(station_id=r['station_id'],timestamp=r['timestamp'],reason='observation_outside_taichung'))
                        continue
                    r.update(lon=lon,lat=lat,district=district)
                except ValueError:
                    reasons.append('invalid_observation_coordinates')
            elif len(parts)>3:
                reasons.append('unknown_packed_fields')
            if reasons:
                issues.append(dict(station_id=r['station_id'],timestamp=r['timestamp'],reason=';'.join(reasons),raw_token=token))
            rows.append(r)
    return rows,issues

def hourly_means(rows):
    """Arithmetic mean of distinct, nonnegative available slots; no interpolation."""
    groups={}
    seen=set()
    for r in rows:
        key=(r['station_id'],r['timestamp'])
        if key in seen:
            continue
        seen.add(key)
        hour=parse_time(r['timestamp']).replace(minute=0,second=0,microsecond=0).isoformat()
        group=groups.setdefault((r['station_id'],hour),[])
        try:
            v=number(r['pm25'])
            if v is not None and v>=0:
                group.append(v)
        except (ValueError,TypeError):
            pass
    return [dict(station_id=k[0],hour=k[1],pm25_mean=sum(v)/len(v) if v else None,
                 valid_samples=len(v),unit='μg/m³',method='arithmetic_mean_of_available_api_slots')
            for k,v in sorted(groups.items())]
