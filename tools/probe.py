import sys, json, datetime, time
from urllib.parse import urlencode
from discover import fetch, OUT

now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).replace(minute=0, second=0,microsecond=0)
tasks = [('school_stations','get_json',{'url':'http://10.0.18.30/api/v1/device/956'}),
         ('school_current','get_school_data',dict(time=now.strftime('%Y-%m-%d %H:%M'),type='school',save='N')),
         ('robots','../robots.txt',{})]
for typ in ('government','national','school'):
    for age in (1,71):
        tasks.append((f'{typ}_{age}h','get_school_data' if typ=='school' else 'get_device_data',
                      dict(time=(now-datetime.timedelta(hours=age)).strftime('%Y-%m-%d %H:%M'),type=typ,**({'save':'Y'} if typ=='school' else {}))))
for name,endpoint,params in tasks:
    try:
        s=fetch('https://wot.moenv.gov.tw/Layer/'+endpoint+'?'+urlencode(params),name+'.json')
        d=json.loads(s)
        print(name, str(d)[:1500],flush=True)
    except Exception as e:
        print(name,type(e).__name__,str(e),flush=True)
    time.sleep(1)
