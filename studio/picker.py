"""Pick the best painted take of every shot automatically, and find faces for the talking shots.

python studio/picker.py <slug> <shots_dir> [face_landmarker.task] [dry]
    -> episodes/<slug>/pick.json + pick_report.md   (dry: writes pick_ai.json instead, to compare with hand picks)

For each shot the free AI vision model compares the 4 takes against the quality checklist (extra people, extra or
broken hands and fingers, logos, readable text, the character not matching their reference face, the prompt not
being followed, ugly or broken faces) and picks the best one, or flags the shot for a redo if all takes fail.
Talking shots and call panels need a face box: MediaPipe first, then the AI's bounding box as a fallback.
"""
import io
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio import ai, storyboard as SB  # noqa: E402

CHECK = """You are the quality checker for an anime-style animated YouTube film. Compare the {n} takes (in order:
take 0, take 1, ...) of this shot. The shot should show: {prompt}
{ref}Reject a take if it has ANY of: extra or missing people compared with the description, extra/missing/merged
arms, hands or fingers, a broken or melted face, a logo (for example a fruit logo on a laptop), readable text or
fake letters in the foreground, a character who does not match the reference face (hair, glasses, clothes), or a
scene that clearly ignores the description. An empty set (a place with nobody in it) must show no person at all,
not even in a poster, photo or screen. Small background details are fine.
{talk}Return JSON: {{"best": take number or -1 if all are rejected, "takes": [{{"take": n, "ok": true/false,
"problems": "short"}}], "why": "one sentence"}}"""


def jpeg(path, w=768):
    im = Image.open(path).convert("RGB")
    im.thumbnail((w, w))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def face_box_mediapipe(path, model):
    try:
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
        det = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model), num_faces=1))
        im = np.asarray(Image.open(path).convert("RGB"))
        r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=im))
        return bool(r.face_landmarks)
    except Exception as e:
        print(f"[picker] mediapipe: {type(e).__name__}", flush=True)
        return False


def face_box_ai(path):
    """[x, y, w, h] in pixels, from forehead hairline to chin, for LivePortrait's face crop."""
    im = Image.open(path)
    W, H = im.size
    r = ai.generate("Find the main character's face. Return JSON {\"box_2d\": [ymin, xmin, ymax, xmax]} on a 0-1000 "
                    "scale, from the top of the forehead to the chin and from ear to ear. If there is no clear face, "
                    "return {\"box_2d\": null}.", want_json=True, images=[jpeg(path, 1024)], max_tokens=300)
    b = r.get("box_2d")
    if not b or len(b) != 4:
        return None
    y0, x0, y1, x1 = (v / 1000 for v in b)
    return [int(x0 * W), int(y0 * H), int((x1 - x0) * W), int((y1 - y0) * H)]


def talking_shots(sb):
    out = set()
    for l in sb["lines"]:
        t = l.get("talk")
        if t and t not in ("L", "R"):
            out.add(t)
    for b in sb["beats"]:
        for s in b["shots"]:
            if s.startswith("call:"):
                out.update(s[5:].split("|"))
    return out


BATCH = """You are the quality checker for an anime-style animated YouTube film. Below are {n} shots. Each shot is
ONE picture: its takes side by side, labelled 0, 1, 2, 3 from left to right; a shot with a character is followed by
that character's reference face. Shots, in order of the pictures:
{shots}
For each shot, reject a take if it has ANY of: extra or missing people compared with the description,
extra/missing/merged arms, hands or fingers, a broken or melted face, a logo (for example a fruit logo on a
laptop), readable text or fake letters in the foreground, a character who does not match the reference face (hair,
glasses, clothes), or a scene that clearly ignores the description. An empty set must show no person at all, not
even in a poster, photo or screen. Small background details are fine. For TALKING
shots prefer takes where the face is large, clear and facing the viewer or three-quarter.
Return JSON {{"shots": [{{"shot": "id", "best": take number or -1 if all are rejected, "why": "one sentence"}}]}}"""


def sheet(files, w=1600):
    """All takes of a shot side by side in one picture, labelled 0..n (one request judges the whole shot)."""
    from PIL import ImageDraw
    ims = [Image.open(f).convert("RGB") for f in files]
    tw = w // len(ims)
    th = int(ims[0].height * tw / ims[0].width)
    out = Image.new("RGB", (tw * len(ims), th), (0, 0, 0))
    d = ImageDraw.Draw(out)
    for i, im in enumerate(ims):
        out.paste(im.resize((tw, th)), (i * tw, 0))
        d.rectangle([i * tw, 0, i * tw + 44, 44], fill=(255, 255, 0))
        d.text((i * tw + 14, 8), str(i), fill=(0, 0, 0), font_size=30)
    b = io.BytesIO()
    out.save(b, "JPEG", quality=85)
    return b.getvalue()


def judge_batch(sb, batch, talk):
    """One AI request for several shots. Returns {sid: (best, why)}; shots missing from the answer are absent."""
    imgs, lines = [], []
    for sid, files in batch:
        imgs.append(sheet(files))
        who = sb["shots"][sid].get("who")
        face = sb["chars"].get(who, {}).get("face") if who else None
        if face:
            imgs.append(jpeg(os.path.join(ROOT, "char_bank", face), 384))
        lines.append(f"- {sid}{' (TALKING)' if sid in talk else ''}{' + reference face' if face else ''}: "
                     f"{SB.prompt(sb, sid)[:400]}")
    r = ai.generate(BATCH.format(n=len(batch), shots="\n".join(lines)), want_json=True, images=imgs,
                    max_tokens=1500)
    out = {}
    for x in (r.get("shots", []) if isinstance(r, dict) else r if isinstance(r, list) else []):
        try:
            out[str(x["shot"])] = (int(x.get("best", 0)), x.get("why", ""))
        except (KeyError, TypeError, ValueError):
            pass
    return out


def pick(slug, shots_dir, face_model=None, takes=4, dry=False, per_call=None):
    if per_call is None:  # the local GPU model judges best one shot at a time; free online AIs get 3 per request
        per_call = 1 if os.environ.get("LOCAL_VL") == "1" else 3
    sb = SB.load(slug)
    talk = talking_shots(sb)
    old = {}
    p_pick = os.path.join(ROOT, "episodes", slug, "pick.json")
    if os.path.exists(p_pick):
        old = json.load(open(p_pick))
    picks, report, redo, busy = dict(old), [f"# Picks for {slug}", ""], [], 0  # shots not repainted keep their picks
    todo = []
    for sid in sb["shots"]:
        files = [f for f in (os.path.join(shots_dir, f"{sid}_{k}.png") for k in range(takes)) if os.path.exists(f)]
        if files:
            todo.append((sid, files))
    judged = {}  # several shots per request: the free vision quota counts requests, not pictures
    for i in range(0, len(todo), per_call):
        try:
            judged.update(judge_batch(sb, todo[i:i + per_call], talk))
        except ai.AIUnavailable as e:
            print(f"[picker] batch {i // per_call}: AI unavailable ({str(e)[:160]})", flush=True)
        except (ValueError, TypeError) as e:
            print(f"[picker] batch {i // per_call}: unclear answer ({e})", flush=True)
    for sid, files in todo:
        s = sb["shots"][sid]
        if sid in judged:
            best, why = judged[sid]
            best = best if best < len(files) else 0
            entry, r = None, {"why": why}
            if best < 0:
                redo.append(sid)
                best = 0
            _finish(sid, best, files, talk, face_model, old, picks, report, redo, r)
            continue
        who = s.get("who")
        ref, imgs = "", [jpeg(f) for f in files]
        face = sb["chars"].get(who, {}).get("face") if who else None
        if face:
            imgs.append(jpeg(os.path.join(ROOT, "char_bank", face), 512))
            ref = f"The LAST picture is the reference face of the character ({sb['chars'][who].get('desc', who)}).\n"
        tk = ("This is a TALKING shot: prefer takes where the face is large, clear and facing the viewer or "
              "three-quarter.\n" if sid in talk else "")
        try:
            r = ai.generate(CHECK.format(n=len(files), prompt=SB.prompt(sb, sid), ref=ref, talk=tk), want_json=True,
                            images=imgs, max_tokens=1500)
            if isinstance(r, list):
                r = r[0] if r and isinstance(r[0], dict) else {}
            best = int(r.get("best", 0))
            if best >= len(files):
                best = 0
        except ai.AIUnavailable as e:
            busy += 1
            print(f"[picker] {sid}: AI unavailable ({str(e)[:120]})", flush=True)
            if busy >= 3:  # the free vision AI is out for today: stop, the conductor retries later
                raise SystemExit("AI busy or out of free quota: try again later")
            r, best = {"why": "AI unavailable"}, 0
        except (ValueError, TypeError) as e:
            print(f"[picker] {sid}: unclear answer ({e}); keeping take 0", flush=True)
            r, best = {"why": "unclear AI answer"}, 0
        if best < 0:
            redo.append(sid)
            best = 0
        _finish(sid, best, files, talk, face_model, old, picks, report, redo, r)
    d = os.path.join(ROOT, "episodes", slug)
    json.dump(picks, open(p_pick.replace("pick.json", "pick_ai.json") if dry else p_pick, "w"), indent=1)
    open(os.path.join(d, "pick_report.md"), "w").write("\n".join(report + ["", f"Redo: {', '.join(redo) or 'none'}"]))
    return picks, redo


def _finish(sid, best, files, talk, face_model, old, picks, report, redo, r):
    entry = {"take": best}
    if sid in talk:
        path = files[best]
        if not (face_model and face_box_mediapipe(path, face_model)):
            box = old.get(sid, {}).get("face")
            if not box:
                try:
                    box = face_box_ai(path)
                except Exception as e:
                    print(f"[picker] {sid}: face box AI unavailable ({type(e).__name__})", flush=True)
            if box:
                entry["face"] = box
    picks[sid] = entry
    report.append(f"- **{sid}** take {best}{' (REDO: all takes rejected)' if sid in redo else ''}: {r.get('why', '')}")
    print(f"[picker] {sid}: take {best} {'REDO' if sid in redo else ''} {r.get('why', '')[:90]}", flush=True)


if __name__ == "__main__":
    fm = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] not in ("none", "") else None
    p, r = pick(sys.argv[1], sys.argv[2], fm,
                dry=len(sys.argv) > 4 and sys.argv[4] == "dry")
    print("redo:", r or "none")
