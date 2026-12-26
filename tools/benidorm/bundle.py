"""Flat copy of the page (no shared parent folder), for hosting.  usage: python -I bundle.py WEB OUT      WEB = the folder holding lib/, shaders.js, style.css and benidorm/"""
import sys,re,os,shutil
web,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True); rd=lambda p:open(f'{web}/{p}').read()
def wr(n,s): open(f'{out}/{n}','w').write(s)
def sub(s,*L):
    for a,b in L: assert a in s,a; s=s.replace(a,b)
    return s
s=rd('shaders.js'); wr('base.js',sub(s,("import {rockShadowGLSL} from './rocks.js';","const rockShadowGLSL='';")))
wr('shaders.js',sub(rd('benidorm/shaders.js'),("'../shaders.js'","'./base.js'")))
wr('main.js',sub(rd('benidorm/main.js'),("'../lib/three.module.min.js'","'./three.module.min.js'")))
for n in('tiles.js','trees.js','modes.js','vehicles.js','cars.js','carlook.js','device.js','net.js'): shutil.copy(f'{web}/benidorm/{n}',out)
shutil.copy(f'{web}/lib/three.module.min.js',out); shutil.copy(f'{web}/style.css',out)
h=re.sub(r'\n  <a class="other".*?</a>','',sub(rd('benidorm/index.html'),('../style.css','style.css')))
D='Paraglide, drive, crash, walk or fly between the towers of the real Benidorm in your browser: surveyed terrain, 7,500 buildings and 420,000 trees.'
h=h.replace('<title>Benidorm flyover</title>',f'<title>Benidorm flyover</title>\n<meta name="description" content="{D}">'); wr('index.html',h); print(sorted(os.listdir(out)))
