"""Run the coursework app only on localhost, without the Flask debugger."""
import argparse, socket, sys, webbrowser
from pathlib import Path
from threading import Timer
try:
    from werkzeug.serving import make_server
    from app import app
except ModuleNotFoundError as e:
    if e.name not in {"flask","werkzeug","numpy"}: raise
    raise SystemExit("Установите зависимости: python3 -m pip install -r requirements.txt")


def server(port):
    if port is None:
        with socket.socket() as sock:
            try: sock.bind(("127.0.0.1",5050)); port=5050
            except OSError: port=0
    return make_server("127.0.0.1",port,app,threaded=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--open",action="store_true",help="Открыть в браузере")
    p.add_argument("--port",type=int,default=None)
    args=p.parse_args()
    with server(args.port) as http:
        url=f"http://127.0.0.1:{http.server_port}/"
        print(url,flush=True)
        if args.open:
            t=Timer(.25,webbrowser.open,args=[url]);t.daemon=True;t.start()
        try: http.serve_forever()
        except KeyboardInterrupt: pass
