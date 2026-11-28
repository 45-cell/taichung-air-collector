import io
import json
import urllib.error
import pytest
from src.collector import AirClient, APIError

CONFIG=dict(timeout_seconds=1,attempts=3,interval_seconds=0,backoff_seconds=0,max_retry_after_seconds=120)

class Response(io.BytesIO):
    status=200
    headers={}

def test_429_retry_and_raw_provenance(tmp_path):
    calls=[]
    sleeps=[]
    def opener(req,timeout):
        calls.append(req)
        if len(calls)==1:
            raise urllib.error.HTTPError(req.full_url,429,'rate limit',{'Retry-After':'2'},None)
        return Response(b'{"status":"success","data":{}}')
    c=AirClient(CONFIG,tmp_path,opener,sleeps.append)
    assert c.get('get_device_data',{'type':'government'})['status']=='success'
    assert c.failed_attempts==1 and c.requests==2
    assert max(sleeps)>=2
    meta=json.loads(next(tmp_path.glob('*.meta.json')).read_text())
    assert meta['method']=='GET' and len(meta['sha256'])==64
    assert '%3A' not in calls[0].full_url

@pytest.mark.parametrize('status',[500,503])
def test_server_retry_exhaustion(tmp_path,status):
    def opener(req,timeout):
        raise urllib.error.HTTPError(req.full_url,status,'test failure',{},None)
    c=AirClient(CONFIG,tmp_path,opener,lambda _:None)
    with pytest.raises(APIError):
        c.get('get_json',{})
    assert c.failed_attempts==3

def test_timeout_retry(tmp_path):
    def opener(req,timeout):
        raise TimeoutError('SYNTHETIC TEST TIMEOUT')
    c=AirClient(CONFIG,tmp_path,opener,lambda _:None)
    with pytest.raises(APIError):
        c.get('get_json',{})
    assert c.failed_attempts==3

def test_403_not_retried(tmp_path):
    def opener(req,timeout):
        raise urllib.error.HTTPError(req.full_url,403,'forbidden',{},None)
    c=AirClient(CONFIG,tmp_path,opener,lambda _:None)
    with pytest.raises(APIError):
        c.get('get_json',{})
    assert c.requests==1

def test_schema_change_not_silently_accepted(tmp_path):
    c=AirClient(CONFIG,tmp_path,lambda *a,**k:Response(b'{"data":[]}'),lambda _:None)
    with pytest.raises(APIError):
        c.stations('government')

def test_long_retry_after_stops_run(tmp_path):
    c=AirClient(CONFIG,tmp_path,sleep=lambda _:None)
    with pytest.raises(APIError):
        c.retry_delay(0,'3600')
