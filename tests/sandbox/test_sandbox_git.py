"""commit_push on a real (temp) git repo while 'other workflows' push at the same time."""
import json

import pytest
from fakeworld import GitWorld, Scenario, step_is

from studio import conductor as C


@pytest.fixture
def gw(tmp_path, monkeypatch):
    return GitWorld(tmp_path, monkeypatch)


def test_concurrent_push_to_other_files_is_kept(gw):
    gw.other_push({"episodes/x/storyboard.json": "{}"})
    gw.file("data/state.json", {"videos": {}, "mine": 1})
    C.commit_push("conductor")
    assert gw.remote_file("episodes/x/storyboard.json") == "{}"
    assert json.loads(gw.remote_file("data/state.json"))["mine"] == 1
    assert not gw.unpushed()


def test_same_line_conflict_our_state_wins(gw):
    gw.file("data/state.json", {"v": "base"})
    C.commit_push("base")
    gw.other_push({"data/state.json": json.dumps({"v": "theirs"}), "episodes/x/out.json": "1"})
    gw.file("data/state.json", {"v": "ours"})
    C.commit_push("conductor")
    assert json.loads(gw.remote_file("data/state.json"))["v"] == "ours"
    assert gw.remote_file("episodes/x/out.json") == "1"
    assert not gw.unpushed()


def test_modify_delete_conflict_keeps_the_other_workflows_files(gw):
    gw.file("ops/ADD_VIDEOS.json", "[]")
    gw.file("data/trends.json", '{"v": 1}')
    C.commit_push("base")
    # another workflow edits the request file and publishes its outputs...
    gw.other_push({"ops/ADD_VIDEOS.json": '[{"stop": "x"}]', "episodes/x/storyboard.json": "{}",
                   "data/trends.json": '{"v": 2}'})
    # ...while the conductor deletes the request file (adopt_requests) and saves its state
    import os
    os.remove(os.path.join(gw.root, "ops", "ADD_VIDEOS.json"))
    gw.file("data/state.json", {"videos": {}, "round": 2})
    C.commit_push("conductor")
    assert not gw.unpushed()
    assert json.loads(gw.remote_file("data/state.json"))["round"] == 2
    assert gw.remote_file("episodes/x/storyboard.json") == "{}"  # their new file survives
    assert gw.remote_file("data/trends.json") == '{"v": 2}'  # their edit survives


def test_lifecycle_with_real_git_and_concurrent_pushes(tmp_path, monkeypatch):
    def other(world):
        world.k = getattr(world, "k", 0) + 1
        if world.k % 3 == 0:
            world.other_push({f"data/timelines/t{world.k}.json": "{}"})
    gw = GitWorld(tmp_path, monkeypatch, Scenario(on_round=other))
    gw.inbox.append("/make Tony Dinh | TypingMind")
    gw.simulate(200, until=step_is("typingmind", "done", "stopped"))
    assert gw.video("typingmind")["step"] == "done"
    assert json.loads(gw.remote_file("data/state.json"))["videos"]["typingmind"]["step"] == "done"
    assert all(gw.remote_file(f"data/timelines/t{k}.json") == "{}" for k in range(3, gw.k + 1, 3))
    assert len(gw.youtube_uploads) == 1
