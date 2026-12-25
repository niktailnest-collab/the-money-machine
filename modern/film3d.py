"""Film a stepped 3D page to mp4: film3d.py PAGE OUT SECONDS PARAMS_JSON [--at t1,t2 STILLDIR]"""
import json, os, subprocess, sys, functools, threading, http.server, urllib.parse
from playwright.sync_api import sync_playwright
page, out, dur, par = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]; root = os.path.dirname(os.path.abspath(page)); FPS = 24
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root); H.log_message = lambda *a: None; srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), type("Q", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None, __init__=lambda s, *a, **k: http.server.SimpleHTTPRequestHandler.__init__(s, *a, directory=root, **k)))); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME"), args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]); g = b.new_page(viewport=dict(width=1920, height=1080)); g.on("pageerror", lambda e: print("ERR", e)); g.on("console", lambda m: print("C", m.text[:200]) if m.type == "error" else 0)
    g.goto(f"http://127.0.0.1:{srv.server_port}/{os.path.basename(page)}#{urllib.parse.quote(par)}"); g.wait_for_function("window.ready", timeout=90000)
    if "--at" in sys.argv:
        i = sys.argv.index("--at"); os.makedirs(sys.argv[i + 2], exist_ok=True)
        for t in sys.argv[i + 1].split(","): g.evaluate(f"draw({t})"); g.screenshot(path=f"{sys.argv[i+2]}/{float(t):05.2f}.jpg", type="jpeg", quality=88)
    else:
        f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-g", "12", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
        for n in range(round(dur * FPS)): g.evaluate(f"draw({n / FPS})"); f.stdin.write(g.screenshot(type="jpeg", quality=93))
        f.stdin.close(); f.wait()
    b.close()
