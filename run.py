"""Un seul processus CPU. Le mode public ne monte jamais le studio."""
import os
import threading
import time
import webbrowser

def main():
    import uvicorn
    host=os.getenv('HOST','127.0.0.1')
    port=int(os.getenv('PORT','8765'))
    if not 1<=port<=65535:
        raise SystemExit('PORT doit être compris entre 1 et 65535.')
    local=host in ('127.0.0.1','localhost')
    if not local:
        os.environ['DEMO_STUDIO']='0'
    elif 'DEMO_STUDIO' not in os.environ:
        os.environ['DEMO_STUDIO']='1'
    from backend.app import app
    config=uvicorn.Config(app,host=host,port=port,workers=1,access_log=False,
        proxy_headers=False,log_level='warning',server_header=False,ws='none',
        limit_concurrency=48,timeout_keep_alive=5)
    server=uvicorn.Server(config)
    def open_when_ready():
        while not server.started:
            time.sleep(.1)
        webbrowser.open(f'http://{host}:{port}/')
    if local and os.environ.get('OPEN_BROWSER','1')=='1':
        threading.Thread(target=open_when_ready,daemon=True).start()
    print(f'DarijaLab · http://{host}:{port}/ · Ctrl+C pour arrêter',flush=True)
    server.run()

if __name__=='__main__':
    main()
