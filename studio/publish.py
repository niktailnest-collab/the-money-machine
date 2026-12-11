"""Make uploaded videos public (owner's /publish). Uploads from a project Google hasn't audited stay private:
then the owner publishes them in YouTube Studio, and we say so plainly."""
import json
import os
import sys
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from studio.analytics import token  # noqa: E402
from studio.upload import API, call  # noqa: E402


def publish(up):
    tok = token()
    if not tok:
        return "YouTube isn't connected yet."
    done, failed = [], []
    for key in ("film_id", "short_id"):
        vid = up.get(key)
        if not vid:
            continue
        try:
            call("PUT", f"{API}/youtube/v3/videos?part=status", tok,
                 {"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False,
                                        "containsSyntheticMedia": True}})
            done.append(f"https://youtu.be/{vid}")
        except urllib.error.HTTPError as e:
            failed.append(f"https://youtu.be/{vid} (HTTP {e.code})")
    msg = ""
    if done:
        msg += "🚀 Public now:\n" + "\n".join(done)
    if failed:
        msg += ("\nCouldn't make these public through the API (until Google's audit of our upload setup passes, "
                "API uploads stay private). Please publish them in YouTube Studio:\n" + "\n".join(failed))
    return msg.strip()


if __name__ == "__main__":
    print(publish(json.load(open(sys.argv[1]))))
