"""Reproducible read-only HTTP inspection (without browser dependencies)."""
import argparse
from pathlib import Path
import yaml
from .collector import AirClient
from .utils import now, write_json

def main():
    root=Path(__file__).resolve().parents[1]
    cfg=yaml.safe_load((root/'config.yaml').read_text(encoding='utf8'))
    c=AirClient(cfg['http'],root/'data/raw')
    results={}
    hour=now().replace(minute=0,second=0,microsecond=0)
    for source in cfg['sources']:
        records=c.stations(source)
        observations=c.observations(source,hour,current=True)
        results[source]=dict(station_count=len(records),station_sample=records[:1],
            status=observations.get('status'),response_keys=list(observations),
            packed_sample=list(observations.get('data',{}).items())[:2])
    write_json(root/'docs/api_probe.json',dict(checked_at=now().isoformat(),results=results))
    print(results)

if __name__=='__main__':
    main()
