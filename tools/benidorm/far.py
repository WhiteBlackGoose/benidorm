"""Surroundings to +-41 km: IGN terrain model and the clearest summer Sentinel-2 scenes, on the local grid.  usage: python -I far.py RAWDIR"""
import json,os,subprocess,sys,urllib.request,numpy as np,rasterio
from rasterio.vrt import WarpedVRT
from rasterio.transform import from_origin
from rasterio.enums import Resampling as R
from concurrent.futures import ThreadPoolExecutor
H=40960; OX,OY=750000,4269000; out=sys.argv[1]
def rd(u,res,rs,node=False,bands=1):
    n=int(2*H/res); s0=res/2 if node else 0
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='4',AWS_NO_SIGN_REQUEST='YES'),rasterio.open(u) as s,WarpedVRT(s,crs='EPSG:25830',transform=from_origin(OX-H-s0,OY+H+s0,res,res),width=n,height=n,resampling=rs) as v: return v.read(list(range(1,bands+1)))
def dem():
    # IGN terrain model (5 m), averaged to 16 m nodes by the server; open sea is 0
    n=int(2*H/16); u=f'https://servicios.idee.es/wcs-inspire/mdt?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&COVERAGEID=Elevacion25830_5&FORMAT=image/tiff&SUBSET=x({{}},{{}})&SUBSET=y({{}},{{}})&SCALESIZE=x({n//4}),y({n//4})'; Q=2*H/4
    def part(t):
        i,j=t; x0=OX-H-8+i*Q; y1=OY+H+8-j*Q; f=f'{out}/dem_{i}_{j}.tif'
        for k in range(5):
            if os.path.exists(f) and os.path.getsize(f)>1e6: break
            subprocess.run(['curl','-sS','-f','-m','120','-o',f,u.format(x0,x0+Q,y1-Q,y1)])
        with rasterio.open(f) as s: return s.read(1)
    a=np.zeros((n,n),'f4')
    with ThreadPoolExecutor(4) as ex:
        T=[(i,j) for j in range(4) for i in range(4)]
        for (i,j),x in zip(T,ex.map(part,T)): m=n//4; a[j*m:j*m+m,i*m:i*m+m]=x
    a=np.where((a<0)|(a>3000)|~np.isfinite(a),0,a); np.save(f'{out}/far_dem.npy',a); print('dem',a.shape,(a<=0).mean(),a.min(),a.max(),flush=True)
def s2():
    b={"collections":["sentinel-2-l2a"],"bbox":[-0.62,38.14,0.40,38.94],"datetime":"2025-06-01T00:00:00Z/2025-08-31T00:00:00Z","query":{"eo:cloud_cover":{"lt":6}},"limit":80,"sortby":[{"field":"properties.eo:cloud_cover","direction":"asc"}]}
    F=json.load(urllib.request.urlopen(urllib.request.Request('https://earth-search.aws.element84.com/v1/search',json.dumps(b).encode(),{'content-type':'application/json'}),timeout=60))['features']
    pick={}
    for f in F:
        g=f['id'].split('_')[1]; pick.setdefault(g,[]).append(f)
    for v in pick.values(): v.sort(key=lambda f:abs(int(f['id'].split('_')[2])-20250715))
    print({g:[(f['id'],round(f['properties']['eo:cloud_cover'],2)) for f in v[:3]] for g,v in pick.items()},flush=True)
    U=[f['assets']['visual']['href'] for v in pick.values() for f in v[:2]]
    a=None
    with ThreadPoolExecutor(6) as ex:
        for x in ex.map(lambda u:rd(u,12.8,R.average,False,3),U): a=x if a is None else np.where(a.max(0)>0,a,x)
    np.save(f'{out}/far_rgb.npy',a); print('rgb',a.shape,(a.max(0)==0).mean(),flush=True)
with ThreadPoolExecutor(2) as ex: [f.result() for f in [ex.submit(dem),ex.submit(s2)]]
