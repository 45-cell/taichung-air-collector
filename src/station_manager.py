import logging
from shapely.geometry import Point, shape
from .collector import BASE, DEVICE_URLS
from .utils import read_json

class Districts:
    def __init__(self,path):
        features = read_json(path)['features']
        self.polygons = [(f['properties']['TOWNNAME'],shape(f['geometry'])) for f in features]
        self.names = sorted(x[0] for x in self.polygons)
        if len(set(self.names)) != 29:
            raise ValueError('Boundary file must contain all 29 Taichung districts')

    def locate(self,lon,lat):
        try:
            p = Point(float(lon),float(lat))
        except (ValueError,TypeError):
            return None
        matches = [name for name,g in self.polygons if g.covers(p)]
        return sorted(matches)[0] if matches else None

def normalize_stations(records,source,districts):
    result, issues = [], []
    for r in records:
        district = districts.locate(r.get('lon'),r.get('lat'))
        admin = r.get('adminDistinct',{})
        if not district:
            if admin.get('countyName','').replace('台','臺') == '臺中市':
                issues.append(dict(source=source,id=r['_id'],reason='source_taichung_but_coordinates_outside_boundary'))
            continue
        if source == 'school' and r.get('display') is False:
            continue
        agency = {'government':'環境部／空氣網政府感測器', 'national':'環境部',
                  'school':'空氣網校園感測器（原提供者未指明）'}[source]
        project = r.get('projectType','')
        if source == 'school':
            agency = {'sinica_lass':'中研院／教育部／LASS（空氣網轉供）',
                      'airq':'暨南大學／在地空氣品質即時地圖（空氣網轉供）'}.get(project,agency)
        result.append(dict(station_id=f'wot:{source}:{r["_id"]}',
            name=(r.get('desc') if source=='school' else r.get('name')) or str(r['_id']),
            tier={'government':'government_micro','school':'school','national':'national'}[source],
            scale_level='',agency=agency,district=district,lon=float(r['lon']),lat=float(r['lat']),
            source_type=source,source_id=str(r['_id']),project_type=project,
            description=r.get('desc',''),source_url=BASE+'get_json'))
    ids = [r['station_id'] for r in result]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate station IDs in source')
    return result, issues
