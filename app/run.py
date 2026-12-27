"""Start FinRec and open it in the browser:  python run.py [--port 8000] [--no-browser]"""
import argparse
import threading
import webbrowser

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1", help="keep the default: KAP figures may not be published without MKK's permission")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    o = ap.parse_args()
    try:
        import uvicorn
        from webapp.server import app, index
    except ModuleNotFoundError as e:
        raise SystemExit(f"Missing package: {e.name}. Run: python -m pip install -r requirements.txt")
    index()                                     # load the engine before the first page opens
    url = f"http://localhost:{o.port}"
    print(f"\n  FinRec is running at {url}   (stop with Ctrl+C)\n")
    if not o.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(app, host=o.host, port=o.port, log_level="warning")
