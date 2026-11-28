from datetime import timedelta
import pytest
from src.data_processor import unpack, hourly_means, number
from src.station_manager import normalize_stations
from src.utils import parse_time, FIELDS

def test_hex_and_time_slots(station,districts):
    hour=parse_time('2026-11-28T10:00:00+08:00')
    rows,issues=unpack({'status':'success','data':{'10':'10|0||a'}},[station],hour,hour+timedelta(hours=1),districts)
    assert [r['pm25'] for r in rows]==[16,0,10]
    assert rows[-1]['timestamp']=='2026-11-28T10:15:00+08:00'
    assert list(rows[0])==FIELDS
    assert rows[0]['aqi']==rows[0]['pm10']==rows[0]['o3']==''

def test_missing_invalid_and_flags_preserved(station,districts):
    hour=parse_time('2026-11-28T10:00')
    rows,issues=unpack({'status':'success','data':{'10':',E|-a|bogus|12d'}},[station],hour,hour+timedelta(hours=1),districts)
    assert [r['pm25'] for r in rows]==[None,-10,None,301]
    assert len(issues)==4
    assert any('quality_flag' in r['reason'] for r in issues)

def test_school_decimal_and_no_future(station,districts):
    station['source_type']='school'
    hour=parse_time('2026-11-28T10:00')
    rows,_=unpack({'status':'success','data':{'10':'12.75|13.5'}},[station],hour,hour,districts)
    assert len(rows)==1 and rows[0]['pm25']==12.75

def test_no_data(station,districts):
    hour=parse_time('2026-11-28T10:00')
    rows,issues=unpack({'status':'no_data'},[station],hour,hour,districts)
    assert not rows and issues[0]['reason']=='api_no_data'

def test_all_districts_and_outside_filter(districts):
    assert len(districts.names)==29
    assert districts.locate(121.5654,25.0330) is None
    assert districts.locate(120.6465,24.1788)=='西屯區'
    records=[{'_id':'1','name':'SYNTHETIC_IN','lon':120.6465,'lat':24.1788},
             {'_id':'2','name':'SYNTHETIC_OUT','lon':121.5654,'lat':25.0330}]
    stations,_=normalize_stations(records,'government',districts)
    assert len(stations)==1 and stations[0]['tier']=='government_micro'
    school,_=normalize_stations(records,'school',districts)
    assert stations[0]['station_id']!=school[0]['station_id']

def test_utc_to_taipei():
    assert parse_time('2026-11-28T18:00:00Z').isoformat()=='2026-11-29T02:00:00+08:00'

def test_mean_sample_count_and_duplicates(row):
    rows=[row,dict(row),dict(row,timestamp='2026-11-28T10:05:00+08:00',pm25=24),
          dict(row,timestamp='2026-11-28T10:10:00+08:00',pm25=None)]
    result=hourly_means(rows)[0]
    assert result['pm25_mean']==20 and result['valid_samples']==2

@pytest.mark.parametrize('value',[None,'','NA','-'])
def test_missing_is_not_zero(value):
    assert number(value) is None
