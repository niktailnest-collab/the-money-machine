"""The gate: measures an edit as one continuous film and says no when shots don't belong together.
python3 identity/gate.py FILM.mp4 EDIT.json     EDIT: {"shots":[{"t0","t1","time","kind","label"}],"words":[{"s","t0","t1","px"}]}"""
import json, os, subprocess, sys, cv2, numpy as np
I = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "identity.json"))); C = I["cut"]
SIZE = [480, 270]
def frame(f, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", f, "-frames:v", "1", "-vf", f"scale={SIZE[0]}:{SIZE[1]}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout; return np.frombuffer(r, "u1").reshape(SIZE[1], SIZE[0], 3)
def look(a):
    q = cv2.cvtColor(a.astype("f4") / 255, cv2.COLOR_BGR2LAB); return dict(L=q[..., 0].mean(), a=q[..., 1].mean(), b=q[..., 2].mean(), chroma=np.hypot(q[..., 1], q[..., 2]).mean(), sharp=cv2.Laplacian(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
def check(film, E):
    bad, note = [], []; S = E["shots"]; w, h = E.get("size", [1920, 1080]); SIZE[:] = [480, 270] if w > h else [270, 480]; TY = I["type"] if w > h else I["type"] | I["type_tall"]
    for i, s in enumerate(S):
        d = s["t1"] - s["t0"]; s["in"], s["out"] = look(frame(film, s["t0"] + .13)), look(frame(film, s["t1"] - .13)); mv = np.abs(frame(film, s["t0"] + .2).astype(int) - frame(film, s["t1"] - .2).astype(int)).mean()
        if not C["min_s"] <= d <= C["max_s"] and not s.get("why"): bad.append(f"shot {i + 1} lasts {d:.1f}s (allowed {C['min_s']} to {C['max_s']})")
        if mv < (1.2 if s["kind"] == "3d" else 2.2): bad.append(f"shot {i + 1} barely moves")
        if s.get("label"): bad.append(f"shot {i + 1}: a label on the picture ({s['label']}): YouTube's own label and the description say it")
    turns = 0
    for i, (p, q) in enumerate(zip(S, S[1:])):
        dl = abs(p["out"]["L"] - q["in"]["L"]); dc = float(np.hypot(p["out"]["a"] - q["in"]["a"], p["out"]["b"] - q["in"]["b"])); turn = p["time"] != q["time"]; turns += turn; note.append(f"cut {i + 1}->{i + 2}: light {dl:.0f}, colour {dc:.0f}{' (time of day changes)' if turn else ''}")
        if not turn and dl > C["max_light_jump"]: bad.append(f"cut {i + 1}->{i + 2}: light jumps {dl:.0f}")
        if not turn and dc > C["max_colour_jump"] + (6 if p.get("tint") or q.get("tint") else 0):  # (orange coins fill the picture: that is their point)
            bad.append(f"cut {i + 1}->{i + 2}: colour jumps {dc:.0f}")
        if p.get("look") and p.get("look") == q.get("look") and p["kind"] == q["kind"]: bad.append(f"shots {i + 1} and {i + 2} are the same framing")
    mins = max(1, (S[-1]["t1"] - S[0]["t0"]) / 60)
    if turns > C["time_of_day_changes_per_minute"] * mins: bad.append(f"time of day changes {turns} times")
    px = {w["px"] for w in E.get("words", [])}; ok = {TY["statement_px"], TY["note_px"]}
    if px - ok: bad.append(f"text sizes {sorted(px - ok)} are not in the system")
    for w in E.get("words", []):
        if len(w["s"].split()) > I["type"]["max_words"] and w["px"] == TY["statement_px"]: bad.append(f"too many words on screen: {w['s']!r}")
        if w.get("contrast", 9) < 3: bad.append(f"hard to read ({w['contrast']}:1): {w['s']!r}")
    big = sorted((w["t0"], w["t1"], w["s"]) for w in E.get("words", []) if w["px"] == I["type"]["statement_px"]); bad += [f"two statements at once: {a[2]!r}, {b[2]!r}" for a, b in zip(big, big[1:]) if b[0] < a[1]]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", film, "-vf", "blackdetect=d=0.08:pix_th=0.03,freezedetect=n=0.0002:d=1.5", "-af", "loudnorm=print_format=summary", "-f", "null", "-"], capture_output=True, text=True).stderr; bad += [l.split("] ")[-1] for l in r.splitlines() if "black_start" in l or "freeze_start" in l]; lu = next((float(l.split()[2]) for l in r.splitlines() if "Input Integrated" in l), 0)
    if abs(lu - I["sound"]["lufs"]) > 1.5: bad.append(f"loudness {lu}")
    return bad, note + [f"loudness {lu}"]
if __name__ == "__main__":
    b, n = check(sys.argv[1], json.load(open(sys.argv[2]))); (len(sys.argv) > 3 and json.dump(dict(bad=b, notes=n), open(sys.argv[3], "w"), indent=1)); print("\n".join(n)); print("\nPASS" if not b else "\nNOT READY\n- " + "\n- ".join(b)); sys.exit(bool(b))
