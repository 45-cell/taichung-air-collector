import csv
import io
import json
import logging
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Asia/Taipei')
FIELDS = 'station_id name tier scale_level agency district lon lat aqi pm25 pm10 o3 timestamp collected_at'.split()
STATION_FIELDS = FIELDS[:8] + ['source_type', 'source_id', 'project_type', 'description', 'source_url']

def now():
    return datetime.now(TZ)

def parse_time(value):
    d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    return d.replace(tzinfo=TZ) if d.tzinfo is None else d.astimezone(TZ)

def atomic_bytes(path, body):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == body:
        return False
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return True

def write_json(path, value):
    return atomic_bytes(path, (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode('utf8'))

def read_json(path, default=None):
    return json.loads(Path(path).read_text(encoding='utf8')) if Path(path).exists() else default

def read_csv(path):
    if not Path(path).exists():
        return []
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields=FIELDS):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return atomic_bytes(path, stream.getvalue().encode('utf8'))

def setup_logging(root):
    (root/'logs').mkdir(exist_ok=True)
    handler = RotatingFileHandler(root/'logs/collector.log', maxBytes=2_000_000, backupCount=3, encoding='utf8')
    formatter=logging.Formatter('%(asctime)s+08:00 %(levelname)s %(message)s')
    formatter.converter=lambda seconds:datetime.fromtimestamp(seconds,TZ).timetuple()
    console=logging.StreamHandler()
    for h in (handler,console):
        h.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[handler,console],force=True)

@contextmanager
def run_lock(path):
    """OS lock is released even after process death; no stale PID files."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as f:
        if f.tell() == 0:
            f.write(b'0')
            f.flush()
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == 'nt':
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
