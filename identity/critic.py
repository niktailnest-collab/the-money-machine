"""A second pair of eyes and ears: a reviewer model watches the finished cut with no background. python3 identity/critic.py FILM.mp4 OUT.json"""
import base64, difflib, json, os, re, sys, time, urllib.request, urllib.error
Q = """You are a strict supervising editor of premium business documentaries. You have never seen this project. Watch and LISTEN to this short sequence as one continuous film. Do not be kind; a false pass wastes money. Some pictures are deliberately miniature paper figures on a desk. The release date is January 2027: do not list either as a fault. No text saying a picture is AI-made may stand on the film: list any under text_problems. Look at every shot for these faults and list each under visible_defects: a head or face cut off by the frame, a wrong number of people for what is said, the same person looking different in neighbouring shots, text lying over other text, writing too dark or too pale to read, a scene that stands completely still.
Return JSON: {"transcript": exact words spoken, "same_voice_throughout": bool, "voice_emotion_0_10": n, "voice_notes": str, "music_balance": str, "sound_sync_problems": [{"t": sec, "problem": str}], "one_production_0_10": n, "shots_that_do_not_belong": [{"t": sec, "why": str}], "cuts_that_jar": [{"t": sec, "why": str}], "visible_defects": [{"t": sec, "what": str}], "text_problems": [{"t": sec, "what": str}], "works_best": [{"t": sec, "what": str}], "dull_moments": [{"t": sec, "why": str}], "polish_0_10": n, "three_most_important_fixes": [str]}"""
import subprocess
D_ = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", sys.argv[1]], capture_output=True, text=True).stdout or 60); FPS = 6 if D_ < 90 else 2
b = dict(contents=[dict(parts=[dict(inline_data=dict(mime_type="video/mp4", data=base64.b64encode(open(sys.argv[1], "rb").read()).decode()), video_metadata=dict(fps=FPS)), dict(text=Q)])], generationConfig=dict(responseMimeType="application/json", temperature=0))
R = []; WANT = int(sys.argv[3]) if len(sys.argv) > 3 else 2
for k in range(14):
    for m in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        try:
            r = urllib.request.urlopen(urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", json.dumps(b).encode(), {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]}), timeout=150); o = json.load(r); R.append(dict(model=o.get("modelVersion", m), review=json.loads(o["candidates"][0]["content"]["parts"][-1]["text"]))); print(m, "ok", flush=True)
        except urllib.error.HTTPError as e: print(m, e.code, e.read()[:200], flush=True)
        except Exception as e: print(m, str(e)[:200], flush=True)
        if len(R) >= WANT: break
    if len(R) >= WANT: break
    time.sleep(30)
SC = os.path.join(os.path.dirname(sys.argv[1]), "script.txt")
if os.path.exists(SC):  # every word of the script must be heard: a cut or a mix can swallow one
    NUM = {"15": "fifteen", "10000": "ten thousand", "3": "three"}; w = lambda t: [y for x in re.sub(r"[^a-z0-9' ]", " ", t.lower().replace("\u2019", "'").replace(",000", "000")).split() for y in NUM.get(x.strip("'"), x.strip("'")).split()]
    for r in R:
        a, b = w(open(SC).read()), w(r["review"]["transcript"]); r["words_not_heard"] = [" ".join(a[i:j]) for t, i, j, _, _ in difflib.SequenceMatcher(None, a, b, False).get_opcodes() if t in ("delete", "replace")]; print("not heard:", r["words_not_heard"], flush=True)
json.dump(R, open(sys.argv[2], "w"), indent=1)
