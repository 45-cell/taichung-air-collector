import urllib.request, ssl, pathlib, zipfile, io, json
import shapefile
from pyproj import Transformer

root=pathlib.Path(__file__).resolve().parents[1]
url='https://www.tgos.tw/tgos/VirtualDir/Product/3fe61d4a-ca23-4f45-8aca-4a536f40f290/%E9%84%89%28%E9%8E%AE%E3%80%81%E5%B8%82%E3%80%81%E5%8D%80%29%E7%95%8C%E7%B7%9A1140318.zip'
c=ssl.create_default_context()
c.verify_flags &= ~ssl.VERIFY_X509_STRICT
b=urllib.request.urlopen(url,context=c,timeout=90).read()
z=zipfile.ZipFile(io.BytesIO(b))
print(z.namelist())
shp=next(x for x in z.namelist() if x.startswith('TOWN_MOI_') and x.lower().endswith('.shp'))
base=shp[:-4]
reader=shapefile.Reader(shp=io.BytesIO(z.read(base+'.shp')),shx=io.BytesIO(z.read(base+'.shx')),dbf=io.BytesIO(z.read(base+'.dbf')),encoding='utf8')
features=[]
transform=Transformer.from_crs('EPSG:3824','EPSG:4326',always_xy=True)
def coordinates(v):
    if isinstance(v[0],(float,int)):
        return list(transform.transform(*v[:2]))
    return [coordinates(x) for x in v]
for sr in reader.iterShapeRecords():
    p=sr.record.as_dict()
    if p.get('COUNTYNAME')=='臺中市':
        g=sr.shape.__geo_interface__
        g['coordinates']=coordinates(g['coordinates'])
        features.append(dict(type='Feature',properties=p,geometry=g))
assert len(features)==29
dest=root/'data/boundaries'; dest.mkdir(parents=True,exist_ok=True)
(dest/'taichung_districts.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=features),ensure_ascii=False),encoding='utf8')
import hashlib
(dest/'source.json').write_text(json.dumps(dict(url=url,dataset='https://data.gov.tw/dataset/7441',license='政府資料開放授權條款第1版',source_crs='EPSG:3824',output_crs='EPSG:4326',zip_sha256=hashlib.sha256(b).hexdigest(),districts=29),ensure_ascii=False,indent=2),encoding='utf8')
print('saved',len(features))
