"""film.json -> silent picture, drawn frame by frame in a browser. python reel/render.py FILM.json OUT.mp4 [--from S --to S] [--jobs N] [--stills T,T,... DIR] [--check]"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def chrome():
    for p in (os.environ.get("CHROME"), "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable"):
        if p and os.path.exists(p):
            return p
    return None  # playwright's own


async def stage(pw, film):
    b = await pw.chromium.launch(executable_path=chrome(), args=["--allow-file-access-from-files", "--force-color-profile=srgb", "--hide-scrollbars", "--font-render-hinting=none", "--disable-lcd-text", "--no-sandbox"])
    pg = await b.new_page(viewport=dict(width=film["size"][0], height=film["size"][1]), device_scale_factor=1)
    pg.on("pageerror", lambda e: print("[browser]", e, flush=True))
    await pg.goto("file://" + os.path.join(HERE, "stage.html"))
    await pg.evaluate("f => R.load(f)", film)
    return b, pg


async def part(film, a, b, out, k):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br, pg = await stage(pw, film)
        cdp = await pg.context.new_cdp_session(pg)
        import base64
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(film["fps"]), "-i", "-", "-vf", "scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
        t0 = time.time()
        for n in range(a, b):
            await pg.evaluate("n => R.frame(n)", n)
            r = await cdp.send("Page.captureScreenshot", dict(format="jpeg", quality=94, optimizeForSpeed=True))
            enc.stdin.write(base64.b64decode(r["data"]))
            if (n - a) % 600 == 599:
                print(f"[render] part {k}: {n - a + 1}/{b - a} frames, {(time.time() - t0) / (n - a + 1) * 1000:.0f} ms each", flush=True)
        enc.stdin.close()
        enc.wait()
        err = await pg.evaluate("R.errors")
        await br.close()
        return err


def one(film_json, a, b, out, k):
    err = asyncio.run(part(json.load(open(film_json)), a, b, out, k))
    if err:
        print("[render] errors:", sorted(set(err)), flush=True)


async def stills(film, times, d):
    from playwright.async_api import async_playwright
    os.makedirs(d, exist_ok=True)
    async with async_playwright() as pw:
        br, pg = await stage(pw, film)
        for t in times:
            await pg.evaluate("n => R.frame(n)", int(t * film["fps"]))
            await pg.screenshot(path=os.path.join(d, f"{t:07.2f}.jpg"), type="jpeg", quality=88)
        print("[stills] errors:", await pg.evaluate("[...new Set(R.errors)]"))
        await br.close()


async def holes(pg, film, step=.4, most=1.1):
    """Stretches in which the narrator talks and the screen is as good as empty: [shot, from, to]."""
    import io
    import numpy as np
    from PIL import Image
    out, run = [], None
    for k in range(int(film["total"] / step)):
        t = k * step + .1
        await pg.evaluate("n => R.frame(n)", int(t * film["fps"]))
        a = np.asarray(Image.open(io.BytesIO(await pg.screenshot(type="jpeg", quality=60))).convert("L").resize((240, 135)), dtype="float32")
        full = float(((np.abs(np.diff(a, axis=1))[:-1] > 9) | (np.abs(np.diff(a, axis=0))[:, :-1] > 9)).mean())
        if full < .006:
            run = run or t
        elif run:
            if t - run > most:
                i = next(i for i, s in enumerate(film["shots"]) if s["t0"] <= run + step < s["t1"] or s is film["shots"][-1])
                out.append([i, run, t])
            run = None
    return out


async def look_over(film, cues=None):
    """Every shot near its end: is anything cut off, on top of something else, or too small? And the list of sounds."""
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br, pg = await stage(pw, film)
        res = [await pg.evaluate("i => R.inspect(i)", i) for i in range(len(film["shots"]))]
        hole = await holes(pg, film)
        for i, a, b in hole:
            res[i]["bad"].append(f"nothing to see for {b - a:.1f} s")
            res[i]["empty"] = round(b - a, 1)
        q = await pg.evaluate("R.cues()")
        await br.close()
    if cues:
        json.dump(q["cues"], open(cues, "w"))
    return dict(shots=res, errors=sorted(set(q["errors"])))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("film"); p.add_argument("out")
    p.add_argument("--from", dest="a", type=float, default=0); p.add_argument("--to", dest="b", type=float)
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 2); p.add_argument("--stills"); p.add_argument("--check", action="store_true"); p.add_argument("--part", type=int)
    x = p.parse_args()
    film = json.load(open(x.film))
    if x.stills:
        ts = [(s["t0"] + (s["t1"] - s["t0"]) * f) for s in film["shots"] for f in (.55, .93)] if x.stills == "all" else [float(t) for t in x.stills.split(",")]
        return asyncio.run(stills(film, ts, x.out))
    if x.check:
        r = asyncio.run(look_over(film, os.path.splitext(x.film)[0] + "_cues.json"))
        json.dump(r, open(x.out, "w"), indent=1)
        for s in r["shots"]:
            for b in s["bad"]:
                print(f"[check] {s['line']} {s['do']}: {b}")
        print("[check] errors:", r["errors"])
        return
    a, b = int(x.a * film["fps"]), round((x.b or film["total"]) * film["fps"])
    if x.part is not None:
        return one(x.film, a, b, x.out, x.part)
    n = max(1, x.jobs); wk = x.out + "_parts"; os.makedirs(wk, exist_ok=True)
    cut = [a + (b - a) * i // n for i in range(n + 1)]; ps = []
    t0 = time.time()
    for i in range(n):
        ps.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), x.film, f"{wk}/{i:02d}.mp4", "--part", str(i), "--from", str((cut[i] + .01) / film["fps"]), "--to", str(cut[i + 1] / film["fps"])]))
    if any(q.wait() for q in ps):
        raise SystemExit("[render] a part failed")
    open(wk + "/l.txt", "w").write("".join(f"file '{i:02d}.mp4'\n" for i in range(n)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", wk + "/l.txt", "-c", "copy", x.out], check=True)
    print(f"[render] {b - a} frames in {time.time() - t0:.0f} s with {n} browsers")


if __name__ == "__main__":
    main()
