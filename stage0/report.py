"""Collect the real timings from every Stage 0 job into one plain report."""
import glob
import json
import os
import sys

root, out, run_id = sys.argv[1], sys.argv[2], sys.argv[3]


def load(pattern):
    return [json.load(open(p)) for p in sorted(glob.glob(os.path.join(root, pattern)))]


lines = ["# Stage 0 test: real numbers from GitHub's free computers", ""]
tl = load("audio/timeline.json")
video_s = tl[0]["duration"] if tl else 0
if tl:
    lines += [f"- Video length: **{video_s:.1f} s**",
              f"- Voice (Kokoro, CPU): {tl[0]['tts_seconds']} s to generate {len(tl[0]['lines'])} lines", ""]
lines += ["## Environment plates (Blender Cycles on CPU, 2560x1440, rendered once and reused)", "",
          "| Set | Background | Foreground |", "|---|---|---|"]
plate_total = 0
for m in load("plates-*/*_marks.json"):
    r = m["render_seconds"]
    plate_total += r["BG"] + r["FG"]
    lines.append(f"| {m['env']} | {r['BG']:.0f} s | {r['FG']:.0f} s |")
lines.append("")
a = load("version-a/render_stats.json")
if a:
    a = a[0]
    per_min = a["composite_seconds"] / max(a["seconds_of_video"], 1) * 60
    lines += ["## Version A: 2D characters composited into the 3D sets", "",
              f"- {a['frames']} frames at {a['fps']} fps, **{a['composite_seconds']:.0f} s** "
              f"({a['sec_per_frame']} s per frame)",
              f"- That is about **{per_min / 60:.1f} minutes of computer time per minute of video** "
              f"(plates are extra, but reused across videos)", ""]
b = load("version-b/bstats/stats_*.json")
if b:
    frames = sum(x["frames"] for x in b)
    secs = sum(x["render_seconds"] for x in b)
    longest = max(x["render_seconds"] for x in b)
    lines += ["## Version B: 3D cartoon characters rendered by Blender", "",
              f"- {frames} frames at 12 fps (shown on twos), split over {len(b)} computers in parallel",
              f"- Total computer time **{secs / 60:.1f} min** ({secs / max(frames, 1):.1f} s per frame); "
              f"slowest computer {longest / 60:.1f} min",
              f"- About **{secs / max(video_s, 1):.0f} minutes of computer time per minute of video**", ""]
lines += [f"Run: https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/actions/runs/{run_id}", ""]
open(out, "w").write("\n".join(lines))
print("\n".join(lines))
