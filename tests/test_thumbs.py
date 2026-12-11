import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio import thumb_plan  # noqa: E402


def test_choose_gives_three_different_layouts_and_avoids_last():
    led = {"videos": [{"slug": "x", "thumb": {"layout": "face_text_split", "emotion": "quiet_shock", "text": "hook",
                                               "light": "night_glow", "accent": "gold"}}]}
    rs = thumb_plan.choose(led, seed=1)
    assert len(rs) == 3 and len({r["layout"] for r in rs}) == 3
    for r in rs:
        assert not (r["layout"] == "face_text_split" and r["light"] == "night_glow")
        assert (r["text"] == "none") == (r["layout"] == "face_only")


def test_clicks_that_dont_stay_score_lower():
    vids = [{"slug": s, "thumb": {"layout": "face_only"}, "results": {"impressions": 1000, "ctr": c, "avg_view_pct": a}}
            for s, c, a in (("a", 8, 20), ("b", 4, 45), ("c", 4, 45))]
    led = thumb_plan.learn({"videos": vids})
    sc = {v["slug"]: v["results"]["thumb_score"] for v in led["videos"]}
    assert sc["a"] < 1.0 and sc["a"] == round(8 / 4 * 0.6 / 2, 3)


def test_paint_items_cover_each_layout():
    for lay in thumb_plan.DIM["layout"]:
        c = {"id": "a", "layout": lay, "emotion": "worried", "light": "golden", "who": "tony", "who2": "mai",
             "scene": "a desk", "object": "a laptop"}
        ids = [i["id"] for i in thumb_plan.paint_items({"concepts": [c]})]
        assert "a_bg" in ids and any(i.startswith("a_char") or i in ("a_before", "a_after") for i in ids)
