"""Only public endpoints observed in the site's HTML/JavaScript are used."""
import gzip
import hashlib
import json
import logging
import os
import random
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .utils import now, write_json

BASE = 'https://wot.moenv.gov.tw/Layer/'
DEVICE_URLS = {
    'government': 'http://10.0.18.30/api/v1/device/iot?fields=lon,lat,desc,name&display=true',
    'national': 'http://10.0.18.30/api/v1/device/national_hr?fields=lon,lat,desc,name',
    'school': 'http://10.0.18.30/api/v1/device/956',
}

class APIError(RuntimeError):
    pass

class AirClient:
    def __init__(self, config, raw_dir, opener=None, sleep=time.sleep):
        self.config, self.raw_dir = config, raw_dir
        self.sleep = sleep
        self.failed_attempts = 0
        self.requests = 0
        self.last_request = None
        ctx = ssl.create_default_context(cafile=os.getenv('AIR_CA_BUNDLE') or None)
        # Optional compatibility for Python 3.13 + a legacy enterprise CA.
        # CERT_REQUIRED and hostname validation remain enabled.
        if os.getenv('AIR_TLS_LEGACY_CA') == '1':
            ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
        self.opener = opener or urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx)).open

    def retry_delay(self, attempt, retry_after=None):
        delay = self.config['backoff_seconds'] * 2**attempt + random.random()
        if retry_after:
            try:
                delay = max(delay, float(retry_after))
            except ValueError:
                try:
                    delay = max(delay, (parsedate_to_datetime(retry_after)-datetime.now(timezone.utc)).total_seconds())
                except (TypeError, ValueError):
                    pass
        # A longer server pause stops this run; never retry earlier than requested.
        if delay > self.config['max_retry_after_seconds']:
            raise APIError('Retry-After exceeds run budget; retry on next schedule')
        return delay

    def get(self, endpoint, params):
        url = BASE + endpoint + '?' + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={'Accept':'application/json',
                    'User-Agent':'TaichungAirCollector/1.0 (public research; hourly)',
                    'Referer':'https://wot.moenv.gov.tw/'})
        last_error = None
        for attempt in range(self.config['attempts']):
            if self.last_request is not None:
                self.sleep(max(0, self.config['interval_seconds']-(time.monotonic()-self.last_request)))
            self.last_request = time.monotonic()
            self.requests += 1
            try:
                with self.opener(request, timeout=self.config['timeout_seconds']) as r:
                    body = r.read()
                    status = r.status
                    headers = dict(r.headers)
                digest = hashlib.sha256(body).hexdigest()
                self.raw_dir.mkdir(parents=True, exist_ok=True)
                name = now().strftime('%Y%m%dT%H%M%S%f')+'_'+digest[:12]
                (self.raw_dir/(name+'.json.gz')).write_bytes(gzip.compress(body, mtime=0))
                write_json(self.raw_dir/(name+'.meta.json'),dict(url=url,method='GET',
                    collected_at=now().isoformat(),status=status,headers=headers,sha256=digest))
                data = json.loads(body.decode('utf-8-sig'))
                return data
            except (urllib.error.URLError, socket.timeout, TimeoutError, json.JSONDecodeError, UnicodeError) as exc:
                self.failed_attempts += 1
                last_error = exc
                retry_after = None
                if isinstance(exc, urllib.error.HTTPError):
                    if exc.code not in (408,429) and not 500 <= exc.code <= 599:
                        raise APIError(f'HTTP {exc.code}: {endpoint}') from exc
                    retry_after = exc.headers.get('Retry-After')
                logging.warning('Request failed endpoint=%s attempt=%s error=%s',endpoint,attempt+1,type(exc).__name__)
                if attempt+1 < self.config['attempts']:
                    self.sleep(self.retry_delay(attempt,retry_after))
        raise APIError(f'Retries exhausted: {endpoint}: {last_error}')

    def stations(self, source):
        data = self.get('get_json', {'url': DEVICE_URLS[source]})
        if not isinstance(data,list) or any(not isinstance(x,dict) or '_id' not in x for x in data):
            raise APIError('Station schema changed; expected complete JSON array')
        # This API has no pagination, cursor, offset or total-page fields.
        return data

    def observations(self, source, hour, current=False):
        endpoint = 'get_school_data' if source == 'school' else 'get_device_data'
        params = dict(time=hour.strftime('%Y-%m-%d %H:%M'),type=source)
        if source == 'school':
            params['save'] = 'N' if current else 'Y'
        data = self.get(endpoint,params)
        if not isinstance(data,dict) or data.get('status') not in ('success','no_data'):
            raise APIError(f'Observation schema/status changed: {str(data)[:150]}')
        if data.get('status') == 'success' and not isinstance(data.get('data'),dict):
            raise APIError('Expected packed observation dictionary')
        return data
