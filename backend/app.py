import json,os
from functools import lru_cache
from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field,ConfigDict
from backend.service import prepare,analyze,direct,registry,kind,A
from src.ml import ROOT
from starlette.exceptions import HTTPException as StarletteError
from starlette.middleware.gzip import GZipMiddleware

app=FastAPI(debug=False,docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(GZipMiddleware,minimum_size=1500)
studio=os.getenv("DEMO_STUDIO")=="1"
if studio:
    from studio.server import create
    app.mount('/studio',create(ROOT/'runtime'/'studio'))

@app.middleware('http')
async def guard(req:Request,call_next):
    h=req.headers
    origin=h.get('origin')
    host=h.get('host','').lower()
    if origin and origin not in ('http://'+host,'https://'+host):
        return JSONResponse({'detail':'Origine refusée.'},403)
    if req.url.path.startswith('/studio') and host.split(':')[0] not in ('localhost','127.0.0.1'):
        return JSONResponse({},403)
    if req.method=='POST':
        size=h.get('content-length','')
        limit=6000000 if req.url.path.startswith('/studio/') else 150000
        if not h.get('content-type','').startswith('application/json') or not size.isdigit() or int(size)>limit:
            return JSONResponse({'detail':'Requête trop volumineuse ou format incorrect.'},413)
    resp=await call_next(req)
    if req.url.path.startswith(('/api','/studio')):resp.headers['Cache-Control']='no-store'
    resp.headers['X-Content-Type-Options']='nosniff'
    resp.headers['Referrer-Policy']='no-referrer'
    resp.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    return resp
@app.exception_handler(RequestValidationError)
async def invalid(req,err):
    return JSONResponse({'detail':'Vérifiez la saisie (1 à 2 000 caractères) et le modèle.'},422)

class Text(BaseModel):
    model_config=ConfigDict(extra='forbid')
    text:str=Field(min_length=1,max_length=2000)
class Query(Text):
    model:str='E1V5'
class Detail(Query):
    index:int=Field(ge=0)
class Boundary(Text):
    model:str='E8V5'
class Comparison(Text):
    models:list[str]=Field(min_length=1,max_length=18)
class Batch(BaseModel):
    model:str='E1V5'
    lines:list[str]=Field(min_length=1,max_length=16)

@app.get('/api/health')
def health():return dict(name='DarijaLab',status='ok',studio='/studio/' if studio else None,models=len(registry))
@app.get('/api/models')
def models():return {k:v for k,v in registry.items() if kind(k)!='E8'}
@app.post('/api/tokenize')
def tokenize(q:Text):
    _, matches = prepare(q.text)
    return [dict(i=i, word=m[0], start=m.start(), end=m.end()) for i,m in enumerate(matches)]

@app.post('/api/analyze')
def predict(q:Query):return analyze(q.text,q.model)
@app.post('/api/normalize')
def normalize(q:Text):return analyze(q.text,'E0')['tokens']
@app.post('/api/compare')
def compare(q:Comparison):return [analyze(q.text,k) for k in dict.fromkeys(q.models)]
@app.post('/api/explain')
def explain(q:Detail):return analyze(q.text,q.model,q.index)
@app.post('/api/switches')
def switches(q:Boundary):return direct(q.text,q.model)
@app.post('/api/corpus/analyze')
def corpus(q:Batch):
    if any(len(t)>2000 for t in q.lines):raise HTTPException(422,'Ligne trop longue.')
    return [analyze(t,q.model) for t in q.lines]


@app.get('/api/research/metrics')
@lru_cache
def metrics():return json.loads((ROOT/'data/metrics.json').read_bytes())
@app.get('/api/research/models')
def experiments():return metrics()['models']
@app.get('/api/research/datasets')
def datasets():return metrics()['datasets']
@app.get('/api/figure/{n}')
def figure(n:int):
    if not 1<=n<=16:raise HTTPException(404)
    return FileResponse(ROOT/'assets/figures'/f'{n:02}.png')

dist=ROOT/'frontend/dist'
class SPA(StaticFiles):
    async def get_response(self,path,scope):
        path=path.replace(chr(92),'/').lstrip('/')
        if path.split('/')[0] in ('api','studio'):raise HTTPException(404)
        try:return await super().get_response(path,scope)
        except StarletteError as e:
            if e.status_code!=404 or '.' in path or path.startswith('assets/'):raise
            return await super().get_response('index.html',scope)
app.mount('/',SPA(directory=dist,html=True),name='client')
