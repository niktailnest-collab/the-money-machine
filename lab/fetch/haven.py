"""Room pieces from Poly Haven (all CC0: free for commercial use, no credit needed), with a licence record for each."""
import json, os, time, urllib.request
UA = {"User-Agent": "MoneyAndMachinesStudio/1.0"}; get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read(); L = []; os.makedirs("out/h", exist_ok=True)
A = json.loads(get("https://api.polyhaven.com/assets?t=all")); print(len(A), "assets")
def show(t, *w): print(t, [k for k, v in A.items() if v["type"] == t and any(x in (k + " " + " ".join(v["tags"] + v["categories"])).lower() for x in w)][:60])
show(0, "window", "apartment", "living", "bedroom"); show(1, "oak", "table", "veneer"); show(2, "plant", "mug", "cup", "lamp", "book", "laptop", "pencil", "notebook")
def save(k, name, u):
    p = f"out/h/{k}/{name}"; os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(get(u))
def rec(k): L.append(dict(id=f"polyhaven-{k}", kind="3D asset", source=f"https://polyhaven.com/a/{k}", provider="Poly Haven", creator=", ".join(A[k].get("authors", {})), licence="CC0", licence_url="https://polyhaven.com/license", commercial=True, attribution_required=False, checked=time.strftime("%Y-%m-%d"), restrictions="", expires=None))
for k in open("lab/fetch/haven.txt").read().split():
    if k not in A: print("no asset", k); continue
    f = json.loads(get(f"https://api.polyhaven.com/files/{k}")); t = A[k]["type"]
    try:
        if t == 0: save(k, k + ".hdr", f["hdri"]["2k"]["hdr"]["url"])
        elif t == 1: [save(k, m + ".jpg", f[m]["2k"]["jpg"]["url"]) for m in ("Diffuse", "Rough", "nor_gl") if m in f]
        else:
            g = f["gltf"]["1k"]["gltf"]; save(k, k + ".gltf", g["url"]); [save(k, n, v["url"]) for n, v in g["include"].items()]
        rec(k); print("ok", k, t, flush=True)
    except Exception as e: print("ERR", k, repr(e)[:120])
json.dump(L, open("out/licences.json", "w"), indent=1)
