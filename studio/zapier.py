"""Uploading to YouTube through Zapier (owner's choice, 14 Dec 2026), while YouTube's audit of our own API project
is pending. Uploads from our own unaudited project would be locked private for good; Zapier's YouTube app is not
(tested 14 Dec 2026: an unlisted test upload stayed unlisted after processing, then was deleted).

The studio talks to the owner's Zapier MCP server (secret ZAPIER_MCP_URL; ZAPIER_MCP_TOKEN if the URL needs a bearer
token). The YouTube app on that server uses the owner's connection to the Money & Machines channel.
Zapier fetches the video from a public URL (our GitHub release asset), so nothing is sent from here but the link.
Each upload costs 2 Zapier calls: the upload, then category / language / "altered or synthetic content".
"""
import json
import re
import os
import subprocess
import urllib.request

YT = "YouTubeV4CLIAPI"
REPO = os.environ.get("GITHUB_REPOSITORY", "niktailnest-collab/the-money-machine")


def available():
    return bool(os.environ.get("ZAPIER_MCP_URL"))


def _post(payload, sid=None):
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if sid:
        h["Mcp-Session-Id"] = sid
    if os.environ.get("ZAPIER_MCP_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["ZAPIER_MCP_TOKEN"]
    req = urllib.request.Request(os.environ["ZAPIER_MCP_URL"], data=json.dumps(payload).encode(), headers=h)
    with urllib.request.urlopen(req, timeout=900) as r:
        sid = r.headers.get("Mcp-Session-Id") or sid
        body = r.read().decode("utf-8", "replace")
    if not body.strip():
        return sid, None
    if body.lstrip().startswith("{"):
        return sid, json.loads(body)
    msgs = [json.loads(ln[5:]) for ln in body.splitlines() if ln.startswith("data:") and ln[5:].strip()]
    return sid, next((m for m in reversed(msgs) if "result" in m or "error" in m), None)


def _first_json(text):
    i = min([k for k in (text.find("{"), text.find("[")) if k >= 0], default=-1)
    if i < 0:
        raise RuntimeError(f"Zapier: no data in reply: {text[:300]}")
    return json.JSONDecoder().raw_decode(text[i:])[0]


def tool(name, args):
    sid, _ = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "money-machines-studio", "version": "1"}}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    sid, r = _post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}},
                   sid)
    if not r or "error" in r:
        raise RuntimeError(f"Zapier: {(r or {}).get('error')}")
    res = r["result"]
    text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    if res.get("isError") or text.lstrip().startswith('{"error"'):
        if re.search(r"task (limit|quota)|plan limit|out of tasks|usage limit", text, re.I):
            raise RuntimeError("Zapier's monthly task allowance is used up (uploads continue when it resets, "
                               "or with a bigger Zapier plan): " + text[:200])
        raise RuntimeError(f"Zapier: {text[:500]}")
    return _first_json(text)


CHANNEL = "Money & Machines"  # every upload goes to this channel's connection, never another one on the account
_CONN = {}


def connection():
    """The Zapier YouTube connection whose channel is CHANNEL (looked up by name, so a reconnect still works).
    The owner's Zapier also holds another channel's connection: without this an upload could go there."""
    if "id" in _CONN:
        return _CONN["id"]
    cache = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "zapier_channel.json")
    cons = tool("list_zapier_connections", {"selected_api": YT}).get("connections", [])  # (no task cost)
    try:  # checked before: use it if it still exists (each channel check costs Zapier tasks)
        known = json.load(open(cache)).get("id")
        if known and any(c["id"] == known for c in cons):
            _CONN["id"] = known
            return known
    except Exception:
        pass
    for c in cons:
        try:
            r = tool("execute_zapier_read_action", {
                "selected_api": YT, "action": "_zap_raw_request", "tool_name": "youtube_make_api_request",
                "connection_id": c["id"], "params": {"method": "GET", "fail_on_errors": True,
                                                     "url": "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"}})
        except Exception:
            continue
        if f'"title": "{CHANNEL}"' in json.dumps(r, ensure_ascii=False):
            _CONN["id"] = c["id"]
            try:
                json.dump({"id": c["id"], "channel": CHANNEL}, open(cache, "w"))
            except Exception:
                pass
            return c["id"]
    raise RuntimeError(f"no Zapier YouTube connection for the channel '{CHANNEL}' (checked {len(cons)})")


def _write(action, tool_name, params):
    return tool("execute_zapier_write_action",
                {"selected_api": YT, "action": action, "tool_name": tool_name, "params": params,
                 "connection_id": connection()})


def youtube_api(method, url, query=None, body=None):
    params = {"fail_on_errors": "true", "method": method, "url": url, "querystring": query or {},
              "headers": {"Content-Type": "application/json"}}
    if body is not None:
        params["body"] = json.dumps(body)
    r = _write("_zap_raw_request", "youtube_make_api_mutating_request", params)
    res = (r.get("results") or [{}])[0]
    if res.get("status", 200) >= 300:
        raise RuntimeError(f"YouTube via Zapier: HTTP {res.get('status')} {str(res.get('body'))[:300]}")
    return res.get("body")


def youtube_read(url):
    """A GET to YouTube's API through the owner's Zapier connection (no change made)."""
    return tool("execute_zapier_read_action", {
        "selected_api": YT, "action": "_zap_raw_request", "tool_name": "youtube_make_api_request",
        "connection_id": connection(), "params": {"method": "GET", "fail_on_errors": True, "url": url}})


def public_url(path, tag=None):
    """The public download link of a file we already published in a GitHub release: in release `tag` when given
    (file names like thumbnail_2.png repeat across videos), else the newest release that has that file name."""
    name = os.path.basename(path)
    if tag:
        cmd = ["gh", "api", f"repos/{REPO}/releases/tags/{tag}", "--jq",
               f'[.assets[] | select(.name=="{name}") | .browser_download_url][0]']
    else:
        cmd = ["gh", "api", f"repos/{REPO}/releases?per_page=60", "--jq",
               f'[.[] | .assets[] | select(.name=="{name}") | .browser_download_url][0]']
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    if not out or out == "null":
        raise RuntimeError(f"{name} isn't in a GitHub release, so Zapier can't fetch it")
    return out


def upload(path, title, description, tags, privacy="private", thumb=None, video_tag=None, thumb_tag=None, on_id=None,
           publish_at=None):
    """Uploads through Zapier and returns the YouTube video id. It is uploaded private and switched to `privacy`
    together with its labels, so it never shows publicly without the "altered or synthetic content" label."""
    params = {"title": title[:100], "description": description[:4900], "video": public_url(path, video_tag),
              "privacy_status": "private", "tags": tags, "made_for_kids": "false",
              "notify_subscribers": "true" if privacy == "public" or publish_at else "false", "default_language": "en",
              "default_audio_language": "en"}
    if thumb and os.path.exists(thumb):
        if os.path.getsize(thumb) >= 2_000_000:
            raise RuntimeError(f"thumbnail {os.path.basename(thumb)} is over YouTube's 2 MB limit")
        params["thumbnail"] = public_url(thumb, thumb_tag)  # fails loudly: a film never goes up without it
    r = _write("upload_video", "youtube_upload_video", params)
    vid = (r.get("results") or [{}])[0].get("id")
    if not vid:
        raise RuntimeError(f"Zapier upload returned no video id: {str(r)[:300]}")
    if on_id:
        on_id(vid)  # saved at once: if the labelling below fails, a retry finishes this video instead of re-uploading
    finish(vid, title, description, tags, privacy, publish_at)
    return vid


def finish(vid, title, description, tags, privacy, publish_at=None):
    """Sets category, language, the synthetic-media label and the final privacy (tries 3 times). With publish_at
    (an ISO time) the video stays private and YouTube makes it public by itself at that time."""
    import time
    for attempt in range(3):
        try:
            _label(vid, title, description, tags, privacy, publish_at)
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(20 * (attempt + 1))


def _label(vid, title, description, tags, privacy, publish_at=None):
    # category Education, language, and YouTube's "altered or synthetic content" label (our stories are animated
    # dramatisations with AI voices). Zapier's upload action has no field for these, so they are set right after.
    youtube_api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "snippet,status"},
                {"id": vid, "snippet": {"title": title[:100], "description": description[:4900], "tags": tags,
                                        "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                 "status": dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else
                                {"privacyStatus": privacy}, selfDeclaredMadeForKids=False,
                                containsSyntheticMedia=True, embeddable=True)})
    # The label is sent once more on its own (part=status), which YouTube is known to accept. It can't be read
    # back: YouTube's API never returns containsSyntheticMedia on a read, even right after it is set (19 Dec 2026).
    status = dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else {"privacyStatus": privacy},
                  selfDeclaredMadeForKids=False, containsSyntheticMedia=True, embeddable=True, license="youtube")
    youtube_api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "status"}, {"id": vid, "status": status})


def youtube_read(url):
    """A GET to YouTube's API through the owner's Zapier connection (no change made)."""
    return tool("execute_zapier_read_action", {
        "selected_api": YT, "action": "_zap_raw_request", "tool_name": "youtube_make_api_request",
        "connection_id": connection(), "params": {"method": "GET", "fail_on_errors": True, "url": url}})


def public_url(path, tag=None):
    """The public download link of a file we already published in a GitHub release: in release `tag` when given
    (file names like thumbnail_2.png repeat across videos), else the newest release that has that file name."""
    name = os.path.basename(path)
    if tag:
        cmd = ["gh", "api", f"repos/{REPO}/releases/tags/{tag}", "--jq",
               f'[.assets[] | select(.name=="{name}") | .browser_download_url][0]']
    else:
        cmd = ["gh", "api", f"repos/{REPO}/releases?per_page=60", "--jq",
               f'[.[] | .assets[] | select(.name=="{name}") | .browser_download_url][0]']
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    if not out or out == "null":
        raise RuntimeError(f"{name} isn't in a GitHub release, so Zapier can't fetch it")
    return out


def upload(path, title, description, tags, privacy="private", thumb=None, video_tag=None, thumb_tag=None, on_id=None,
           publish_at=None):
    """Uploads through Zapier and returns the YouTube video id. It is uploaded private and switched to `privacy`
    together with its labels, so it never shows publicly without the "altered or synthetic content" label."""
    params = {"title": title[:100], "description": description[:4900], "video": public_url(path, video_tag),
              "privacy_status": "private", "tags": tags, "made_for_kids": "false",
              "notify_subscribers": "true" if privacy == "public" or publish_at else "false", "default_language": "en",
              "default_audio_language": "en"}
    if thumb and os.path.exists(thumb):
        if os.path.getsize(thumb) >= 2_000_000:
            raise RuntimeError(f"thumbnail {os.path.basename(thumb)} is over YouTube's 2 MB limit")
        params["thumbnail"] = public_url(thumb, thumb_tag)  # fails loudly: a film never goes up without it
    r = _write("upload_video", "youtube_upload_video", params)
    vid = (r.get("results") or [{}])[0].get("id")
    if not vid:
        raise RuntimeError(f"Zapier upload returned no video id: {str(r)[:300]}")
    if on_id:
        on_id(vid)  # saved at once: if the labelling below fails, a retry finishes this video instead of re-uploading
    finish(vid, title, description, tags, privacy, publish_at)
    return vid


def finish(vid, title, description, tags, privacy, publish_at=None):
    """Sets category, language, the synthetic-media label and the final privacy (tries 3 times). With publish_at
    (an ISO time) the video stays private and YouTube makes it public by itself at that time."""
    import time
    for attempt in range(3):
        try:
            _label(vid, title, description, tags, privacy, publish_at)
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(20 * (attempt + 1))


def _label(vid, title, description, tags, privacy, publish_at=None):
    # category Education, language, and YouTube's "altered or synthetic content" label (our stories are animated
    # dramatisations with AI voices). Zapier's upload action has no field for these, so they are set right after.
    youtube_api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "snippet,status"},
                {"id": vid, "snippet": {"title": title[:100], "description": description[:4900], "tags": tags,
                                        "categoryId": "27", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                 "status": dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else
                                {"privacyStatus": privacy}, selfDeclaredMadeForKids=False,
                                containsSyntheticMedia=True, embeddable=True)})
    # 19 Dec 2026: YouTube kept the rest of that update but silently dropped the AI label (both TypingMind videos
    # went up without it). Sent alone with part=status it sticks, so it is set again that way and then read back.
    status = dict({"privacyStatus": "private", "publishAt": publish_at} if publish_at else {"privacyStatus": privacy},
                  selfDeclaredMadeForKids=False, containsSyntheticMedia=True, embeddable=True, license="youtube")
    youtube_api("PUT", "https://www.googleapis.com/youtube/v3/videos", {"part": "status"}, {"id": vid, "status": status})
    got = json.dumps(youtube_read(f"https://www.googleapis.com/youtube/v3/videos?part=status&id={vid}"))
    if not re.search(r'containsSyntheticMedia\W+true', got):
        raise RuntimeError(f"{vid}: YouTube didn't keep the altered-or-synthetic-content label")


if __name__ == "__main__":  # python studio/zapier.py check  -> is the Zapier connection working? (read-only)
    sid, _ = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "money-machines-studio", "version": "1"}}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _, lst = _post({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}, sid)
    print("tools on this server:", [t["name"] for t in ((lst or {}).get("result") or {}).get("tools", [])])
    for args in ({"selected_api": YT}, {"selected_api": YT, "action": "upload_video"}):
        try:
            print("inspect", args, "->", json.dumps(tool("inspect_zapier_actions", args))[:600])
        except Exception as e:
            print("inspect", args, "->", e)
    if "upload_video" not in json.dumps(tool("inspect_zapier_actions", {"selected_api": YT})):
        # a new server starts empty: add YouTube's actions to it (uses the owner's existing YouTube connection)
        print("enable ->", json.dumps(tool("enable_zapier_action", {"selected_api": YT, "app_display_name": "YouTube"}))[:800])
    try:
        cons = tool("list_zapier_connections", {"selected_api": YT})
        for c in cons.get("connections", []):
            try:
                ch = tool("execute_zapier_read_action", {
                    "selected_api": YT, "action": "_zap_raw_request", "tool_name": "youtube_make_api_request",
                    "connection_id": c["id"],
                    "params": {"method": "GET", "fail_on_errors": True, "url": "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"}})
                t = json.dumps(ch)
                import re as _re
                print(f"connection '{c['title']}' -> channel titles:", _re.findall(r'"title": "([^"]+)"', t)[:3])
            except Exception as e:
                print(f"connection '{c['title']}' -> {str(e)[:200]}")
    except Exception as e:
        print("connections:", str(e)[:300])
    try:
        print("uploads go to connection:", "found" if connection() else "-", f"(channel '{CHANNEL}')")
    except Exception as e:
        print("uploads go to connection: NOT FOUND -", e)
    r = tool("inspect_zapier_actions", {"selected_api": YT, "action": "upload_video"})
    print("Zapier connection works; YouTube upload is enabled." if "upload_video" in json.dumps(r)
          else f"Connected, but YouTube upload isn't enabled on this Zapier server: {str(r)[:300]}")
