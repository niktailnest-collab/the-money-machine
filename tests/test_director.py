"""The director's hard rules and the licence ledger."""
import copy, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import director as D, media as M

SCRIPT = [dict(id=f"M{i}", text=t, seconds=s) for i, (t, s) in enumerate([
    ("This is a text box. You type what you want, and it builds you the app.", 4), ("A yoga studio owner can describe a booking system and just get one.", 5),
    ("It started as one guy's side project. No investors. AI wrote code, ran marketing and answered support tickets.", 10), ("Customers pay every month. But every request costs him money.", 8),
    ("In May 2025, what was left over was 189,000 dollars.", 8), ("The next month, Wix bought the company for 80 million dollars in cash.", 5),
    ("Its first launch got fifteen users, and he wasn't sure it was worth it.", 8)])]
FACTS = "Maor Shlomo; $189,000 profit May 2025; $80 million sale June 2025; 15 users at launch"
def good():
    bs = D.beats(SCRIPT); cyc = {"M0": "screen", "M1": "inworld", "M2": "collage", "M3": "system", "M4": "counted", "M5": "press", "M6": "painted"}
    return dict(accent="#ff6a13", idea="x", shots=[dict(beat=b["id"], look=cyc[b["id"].split(".")[0]], picture="an unnamed person at work", motion="push", words="", search="woman laptop cafe", figure="", why="") for b in bs]), bs


class Director(unittest.TestCase):
    def bad(self, f, **k): p, bs = good(); f(p["shots"], p); return D.check(p, bs, FACTS, ("Shlomo",), **k)
    def test_beats_cover_every_word(self): self.assertEqual(" ".join(b["text"] for b in D.beats(SCRIPT)), " ".join(s["text"] for s in SCRIPT))
    def test_sound_plan_passes(self): p, bs = good(); self.assertEqual(D.check(p, bs, FACTS, ("Shlomo",)), [])
    def test_missing_beat(self): self.assertIn("no shot", self.bad(lambda s, p: s.pop())[0])
    def test_invented_number(self): self.assertTrue(any("not in the facts" in x for x in self.bad(lambda s, p: s[0].update(words="$5 million"))))
    def test_undated_money(self): self.assertTrue(any("needs its date" in x for x in self.bad(lambda s, p: s[-2].update(figure="$80 million"))))
    def test_dated_money_passes(self): self.assertEqual(self.bad(lambda s, p: s[-2].update(figure="$80 million, June 2025")), [])
    def test_real_name_in_ai_picture(self): self.assertTrue(any("real name" in x for x in self.bad(lambda s, p: [x.update(picture="Maor Shlomo at his desk") for x in s if x["look"] == "painted"])))
    def test_one_look_everywhere(self): self.assertTrue(any("fills" in x for x in self.bad(lambda s, p: [x.update(look="counted") for x in s])))
    def test_needs_real_evidence(self): self.assertTrue(any("real evidence" in x for x in self.bad(lambda s, p: [x.update(look="quote") for x in s if x["look"] in ("screen", "press")])))
    def test_not_the_same_opening_twice(self): self.assertTrue(any("also opened" in x for x in self.bad(lambda s, p: None, recent=[dict(open="screen", accent="#000000")])))
    def test_repairs_with_the_reasons(self):
        p, bs = good(); broken = copy.deepcopy(p); broken["shots"][0]["words"] = "$7 billion"; seen = []
        r = D.plan(SCRIPT, FACTS, ("Shlomo",), ask=lambda q: seen.append(q) or (broken if len(seen) == 1 else p)); self.assertEqual((r["by"], r["rounds"]), ("ai", 2)); self.assertIn("not in the facts", seen[1])
    def test_never_stuck_without_ai(self):
        def dead(q): raise RuntimeError("busy")
        r = D.plan(SCRIPT, FACTS, ask=dead); self.assertEqual(r["by"], "rules"); self.assertEqual(len(r["shots"]), len(r["beats"])); self.assertEqual(r["shots"][0]["look"], "screen")


ENTRY = dict(id="a", kind="photo", source="https://x/y", provider="Wikimedia Commons", creator="Ann", licence="CC BY 4.0", licence_url="https://cc", commercial=True, attribution_required=True, checked="2026-12-25", restrictions="", expires=None)
class Media(unittest.TestCase):
    def test_licence_names(self):
        for n, ok in {"CC BY 4.0": 1, "CC BY 2.5": 1, "CC0": 1, "Public domain": 1, "CC BY-SA 4.0": 0, "CC BY-NC 2.0": 0, "CC BY-ND 3.0": 0, "GFDL": 0, "Fair use": 0, "": 0, None: 0, "Copyrighted free use maybe": 0}.items(): self.assertEqual(M.cc_verdict(n)[0], bool(ok), n)
    def test_ai_pictures_are_not_real_footage(self):
        v = dict(large=dict(url="https://p/v.mp4", width=1920)); hits = [dict(id=1, tags="office, ai generated", videos=v, pageURL="p", user="u"), dict(id=2, tags="office, laptop", videos=v, pageURL="p", user="u"), dict(id=3, tags="desk", isAiGenerated=True, videos=v, pageURL="p", user="u")]
        self.assertEqual([m["id"] for m in M.pixabay("office", key="k", get=lambda u: dict(hits=hits))], ["pixabay-2"])
    def test_unrecorded_asset_stops_the_film(self): self.assertEqual(M.audit([dict(file="x.mp4", id="nope")], {}), ["x.mp4: no licence record"]); self.assertEqual(M.audit([dict(file="y", origin="ai")], {}), [])
    def test_expired_licence(self): self.assertIn("ended", M.audit([dict(file="x", id="a")], {"a": ENTRY | dict(expires="2026-01-01")}, on="2026-12-25")[0])
    def test_incomplete_or_noncommercial_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "l.json"); self.assertRaises(ValueError, M.record, {k: v for k, v in ENTRY.items() if k != "licence"}, p); self.assertRaises(ValueError, M.record, ENTRY | dict(commercial=False), p); M.record(ENTRY, p); self.assertIn("a", json.load(open(p)))
    def test_credits(self): c = M.credits([dict(id="a")], {"a": ENTRY}); self.assertIn("Ann", c[0]); self.assertIn("CC BY 4.0", c[0])


if __name__ == "__main__": unittest.main()
