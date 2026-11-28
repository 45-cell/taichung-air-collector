"""All unit-test records are synthetic and are never written to project data/."""
import pytest
from pathlib import Path
from src.station_manager import Districts
from src.utils import FIELDS

@pytest.fixture
def districts():
    return Districts(Path(__file__).resolve().parents[1]/'data/boundaries/taichung_districts.geojson')

@pytest.fixture
def station():
    return dict(station_id='test:government:16',source_id='16',source_type='government',name='SYNTHETIC_TEST_STATION',
                tier='government_micro',scale_level='',agency='TEST ONLY',district='西屯區',lon=120.6465,lat=24.1788)

@pytest.fixture
def row(station):
    r={k:station.get(k,'') for k in FIELDS}
    r.update(pm25=16,timestamp='2026-11-28T10:00:00+08:00',collected_at='2026-11-28T11:00:00+08:00')
    return r
