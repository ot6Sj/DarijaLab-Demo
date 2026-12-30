import csv,io,json
from pathlib import Path
from fastapi import FastAPI,Request,Response
from fastapi.responses import FileResponse,JSONResponse
from studio.storage import Store,FILES,statistics

HERE=Path(__file__).parent
def create(folder):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    db=Store(folder)

    @app.middleware('http')
    async def local(request:Request,call_next):
        h=request.headers
        if request.method=='POST' and h.get('x-studio')!='local':
            return Response(status_code=403)
        if int(h.get('content-length','0'))>6_000_000:return Response(status_code=413)
        result=await call_next(request)
        result.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
            'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"})
        return result
    @app.exception_handler(ValueError)
    async def error(request,exc):return JSONResponse({'detail':str(exc)},status_code=409)
    @app.get('/')
    def page():return FileResponse(HERE/'index.html')
    @app.get('/app.js')
    def js():return FileResponse(HERE/'app.js',media_type='text/javascript')
    @app.get('/style.css')
    def css():return FileResponse(HERE/'style.css',media_type='text/css')
    @app.get('/api/{group}')
    def load(group:str):return db.load(group)
    @app.post('/save')
    def save(q:dict):return {'rev':db.update(q)}
    @app.post('/backup')
    def backup():return {'file':db.backup()}
    @app.post('/freeze')
    def freeze(q:dict):return db.freeze(q['group'],q.get('confirmation'))
    @app.get('/stats/{group}')
    def stats(group:str):return statistics(db.load(group)['items'])
    @app.get('/export/{group}/{name}')
    def download(group:str,name:str):
        from studio.storage import export
        with db.db() as c:content=export(list(db.rows(c,group,True)),group,name)
        return Response(content,media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="{name}"'})
    @app.post('/import')
    def add(q:dict):
        s=q['text'].lstrip('\ufeff')
        if q['csv']:
            try:
                dialect=csv.Sniffer().sniff(s[:4096],delimiters=',;\t')
            except csv.Error:dialect=csv.excel
            records=csv.DictReader(io.StringIO(s),dialect=dialect)
            key=next((k for k in records.fieldnames or [] if k.strip().lower() in ('sentence','original_sentence','phrase','text','texte','message')),None)
            if not key:raise ValueError('Colonne attendue « phrase », « sentence », « texte » ou « message ».')
            lines=[r[key] or '' for r in records]
        else:lines=s.splitlines()
        if len(lines)>5000:raise ValueError('Maximum de 5 000 lignes par import.')
        return db.add(lines)
    return app