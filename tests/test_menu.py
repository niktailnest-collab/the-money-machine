"""The owner's Telegram menu answers every button from the studio's files, without crashing on empty data."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_every_button_answers(monkeypatch):
    from studio import conductor as C, menu, notify
    sent = []
    monkeypatch.setattr(notify, "telegram", lambda text, button=None, keyboard=None: sent.append((text, keyboard)))
    st = {"paused": False, "videos": {"typingmind": {"title": "The Weekend App", "step": "cut",
                                                      "since": "2026-12-17T10:00:00Z", "history": ["x research"]}}}
    for key, _ in menu.BUTTONS:
        C.menu_answer(st, key)
    texts = [t for t, _ in sent]
    assert len(texts) == len(menu.BUTTONS)
    assert all(t and "Couldn't" not in t for t in texts), texts
    assert "editing the film" in texts[0]
    assert st["paused"] is True and st["awaiting"] == "suggest"
    C.menu_answer(st, "pause")
    assert st["paused"] is False
    kb = menu.keyboard("https://example.org")
    assert all(len(r) <= 2 for r in kb["inline_keyboard"])


def test_menu_buttons_and_suggestions_are_read_from_telegram(monkeypatch):
    from studio import conductor as C
    upd = {"ok": True, "result": [
        {"update_id": 5, "callback_query": {"id": "q", "data": "m:progress",
                                            "message": {"chat": {"id": 42}}}},
        {"update_id": 6, "message": {"chat": {"id": 42}, "text": "Danny Postma, HeadshotPro"}},
        {"update_id": 7, "message": {"chat": {"id": 99}, "text": "/approve"}},  # a stranger: ignored
    ]}

    class R:
        def __init__(self, b): self.b = b
        def read(self): return self.b
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setattr(C.urllib.request, "urlopen",
                        lambda req, timeout=30: R(json.dumps(upd if "getUpdates" in str(getattr(req, "full_url", req))
                                                             else {"ok": True, "result": {"username": "b"}}).encode()))
    st = {"awaiting": "suggest", "bot": "b", "menu_set": True}
    assert C.read_telegram(st) == ["/menu_progress", "/make Danny Postma | HeadshotPro"]
