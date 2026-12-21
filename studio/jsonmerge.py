"""Merge two workflows' changes to the same JSON file, key by key, so nobody's update is silently lost.

Why (20 Dec 2026): the conductor, uploads, analytics, A/B tests, reach, the builder and the playlists all write
data/*.json (videos.json, playbook.json, state.json ...). Every workflow pushes with `git pull --rebase -X theirs`:
when two of them changed the same lines, the one pushing last won those lines whole - e.g. the A/B test's new title
could wipe out the analytics' new results for the same film, or the result could even be broken JSON.

Git calls this as a merge driver (.gitattributes: `data/**/*.json merge=mmjson`; the driver is registered by
`.github/push.sh` and the conductor's commit_push):  python studio/jsonmerge.py %O %A %B
  %O = the common ancestor, %A = the version already on GitHub, %B = the version being pushed (ours).
The merged file is written to %A. Rules, applied recursively:
  - a key only one side changed takes that side's change (added, changed or deleted);
  - both changed a dict: merged key by key;
  - lists of records with a shared id ("slug", "id", "key", "tag", "week", "at") are merged record by record;
    other lists: items either side added are kept, items either side removed are removed, in order;
  - both changed the same plain value differently: the pushing side wins (the old "-X theirs" behaviour, but only
    for that one value, not the whole file).
If a version can't be read as JSON, the pushing side's file is kept whole (as before), never a broken file.
"""
import json
import sys

ID_KEYS = ("slug", "id", "key", "tag", "week", "at")
_MISSING = object()


def _id_key(*lists):
    """The field that identifies records in these lists (every item a dict with a unique value), or None."""
    items = [x for lst in lists for x in lst]
    if not items or not all(isinstance(x, dict) for x in items):
        return None
    for k in ID_KEYS:
        if all(k in x and isinstance(x[k], (str, int)) for x in items) and \
                all(len({x[k] for x in lst}) == len(lst) for lst in lists):
            return k
    return None


def _merge_list(base, theirs, ours):
    k = _id_key(base, theirs, ours)
    if k:
        b = {x[k]: x for x in base}
        t = {x[k]: x for x in theirs}
        o = {x[k]: x for x in ours}
        order = [x[k] for x in ours] + [x[k] for x in theirs if x[k] not in o]
        out = []
        for i in order:
            m = merge(b.get(i, _MISSING), t.get(i, _MISSING), o.get(i, _MISSING))
            if m is not _MISSING:
                out.append(m)
        return out
    # plain items: compared by their JSON text
    key = lambda x: json.dumps(x, sort_keys=True)  # noqa: E731
    bk = {key(x) for x in base}
    tk, ok = [key(x) for x in theirs], [key(x) for x in ours]
    removed = (bk - set(tk)) | (bk - set(ok))
    out, seen = [], set()
    for x, kx in list(zip(ours, ok)) + list(zip(theirs, tk)):
        if kx in removed or kx in seen:
            continue
        seen.add(kx)
        out.append(x)
    return out


def merge(base, theirs, ours):
    """Three-way merge of JSON values. _MISSING stands for "not there" (added or deleted keys)."""
    if theirs == ours:
        return ours
    if theirs == base:
        return ours
    if ours == base:
        return theirs
    if isinstance(theirs, dict) and isinstance(ours, dict):
        b = base if isinstance(base, dict) else {}
        out = {}
        for k in list(ours) + [k for k in theirs if k not in ours]:
            m = merge(b.get(k, _MISSING), theirs.get(k, _MISSING), ours.get(k, _MISSING))
            if m is not _MISSING:
                out[k] = m
        return out
    if isinstance(theirs, list) and isinstance(ours, list):
        return _merge_list(base if isinstance(base, list) else [], theirs, ours)
    return ours if ours is not _MISSING else theirs  # (a real clash on one value: the pushing side wins)


def merge_texts(base_text, theirs_text, ours_text):
    """The merged file's text, or None if a side isn't JSON (the caller then keeps ours whole)."""
    try:
        base = json.loads(base_text) if base_text and base_text.strip() else {}
        theirs = json.loads(theirs_text)
        ours = json.loads(ours_text)
    except (ValueError, TypeError):
        return None
    m = merge(base, theirs, ours)
    indent = None if "\n" not in ours_text.strip() else 1
    return json.dumps(m, indent=indent, ensure_ascii=False) + ("\n" if ours_text.endswith("\n") else "")


def main(base_p, theirs_p, ours_p):
    rd = lambda p: open(p, encoding="utf-8").read()  # noqa: E731
    try:
        out = merge_texts(rd(base_p), rd(theirs_p), rd(ours_p))
    except OSError:
        out = None
    if out is None:  # not JSON on some side: keep the pushing side's file whole (never a broken file)
        out = rd(ours_p)
    open(theirs_p, "w", encoding="utf-8").write(out)  # (git reads the result from %A)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
