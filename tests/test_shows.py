"""Explainer graphics (engine/shows.py): every kind draws, the planner's graphics are checked, scenes show them."""
import cairocffi as cairo

from engine import shows as SH
from studio import screenwriter as S


def test_every_kind_and_icon_draws():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 480, 270)
    ctx = cairo.Context(surf)
    samples = [{"kind": "chart_up", "value": "$22,000", "label": "sales"}, {"kind": "chart_down", "value": "40%"},
               {"kind": "counter", "value": "$1,000", "label": "first month"},
               {"kind": "timeline", "items": ["2019 a", "2021 b"]}, {"kind": "versus", "items": ["a", "b"]},
               {"kind": "steps", "items": ["a", "b", "c"]}, {"kind": "app"}, {"kind": "map", "items": ["x", "y"]}]
    samples += [{"kind": "icon", "value": i, "label": "x"} for i in SH.ICONS]
    for s in samples:
        for k, u in ((0, 0), (0.5, 0.2), (1, 1), (3, 2)):
            ctx.save()
            SH.draw(ctx, s, k, u, 480, 270)
            ctx.restore()
    assert set(SH.SFX) >= set(SH.KINDS)


def test_planner_graphics_are_checked():
    by_id = {"A1": {"line": "He made $22,000 in 7 days."}, "A2": {"line": "Then it broke."},
             "A3": {"line": "So he sold it."}}
    raw = {"A1": {"kind": "counter", "value": "$22,000", "label": "in 7 days"},
           "A2": {"kind": "chart_up", "value": "$90,000"},       # a number the line doesn't say
           "A3": {"kind": "icon", "value": "unicorn"}}           # not an icon we draw
    out = S.clean_shows(raw, ["A1", "A2", "A3"], by_id)
    assert list(out) == ["A1"]
    out = S.clean_shows({"A2": {"kind": "icon", "value": "bug", "label": "It broke"},
                         "A3": {"kind": "timeline", "items": ["one"]}}, ["A2", "A3"], by_id)
    assert list(out) == ["A2"]  # a one-step timeline is no timeline


def test_scene_shows_graphic_and_sound():
    from engine import cartoon as C
    import inspect
    assert "shows" in C.clean_scene({"shows": {"A1": {"kind": "icon", "value": "bug"}, "A2": {"kind": "nope"}}})
    sc = C.clean_scene({"shows": {"A1": {"kind": "icon", "value": "bug"}, "A2": {"kind": "nope"}}})
    assert list(sc["shows"]) == ["A1"]
    assert "events" in dict(inspect.getmembers(C.Scene))
