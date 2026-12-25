"""Open survey data for Benidorm (ICV, CC BY 4.0; Catastro INSPIRE; OpenStreetMap).  usage: python -I download.py RAWDIR"""
import os,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
out=sys.argv[1]; W='https://terramapas.icv.gva.es/'
def info(layer,x,y):
    u=f'{W}{layer}?SERVICE=WMS&REQUEST=GetFeatureInfo&VERSION=1.3.0&CRS=EPSG:25830&BBOX={x-50},{y-50},{x+50},{y+50}&WIDTH=100&HEIGHT=100&I=50&J=50&LAYERS=distribucion_descargas&QUERY_LAYERS=distribucion_descargas&STYLES=&FORMAT=image/png&INFO_FORMAT=text/html'
    for k in range(4):
        r=subprocess.run(['curl','-sS','-f','-m','60',u],capture_output=True,text=True)
        if r.returncode==0: return set(re.findall(r'https://descargas[^"\' <>]*',r.stdout))
    print('NO ANSWER',layer,x,y,flush=True); return set()
Q=[('0202_2024CVAL0025',x,y) for x in range(744900,755200,700) for y in range(4263900,4274200,700)]+[(l,x,y) for l in('030401_2016PALI0100_hojas','030201_2016PALI0100_hojas') for x in(744900,750000,755100) for y in(4263900,4269000,4274100)]+[('0301_2016PALI0005_hojas',x,y) for x in range(745000,756000,2000) for y in range(4263000,4276000,2000)]
with ThreadPoolExecutor(12) as ex: U=sorted({u for s in ex.map(lambda q:info(*q),Q) for u in s if not u.endswith('.ecw')},key=lambda u:('ortofoto' in u,u))
print(len(U),'files'); print('\n'.join(U),flush=True)
def get(u):
    f=f'{out}/{os.path.basename(u)}'
    if os.path.exists(f+'.ok'): return
    for k in range(6):
        r=subprocess.run(['curl','-sS','-f','-C','-','--connect-timeout','20','--speed-limit','2000','--speed-time','40','-o',f,u],capture_output=True,text=True)
        if r.returncode==0 or '416' in r.stderr: open(f+'.ok','w').close(); print('ok',os.path.basename(f),os.path.getsize(f)//1000000,'MB',flush=True); return
    print('FAILED',u,r.stderr.strip(),flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(get,U))
print('ALL DONE',flush=True)
