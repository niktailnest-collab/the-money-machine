"""Money & Machines - the strategist's eyes and ears on Kaggle. Runs ON Kaggle.

For the videos in data/study_queue.json (picked by studio/strategist.py: other channels' best recent videos in our
niche, and our own published films), gets what was SAID in the first minutes - the hook and the opening, which
decide whether people stay. Captions first (youtube-transcript-api); if those can't be read, the audio of the
first minutes (yt-dlp) is transcribed with Whisper on the GPU. Only text is kept (for analysis of technique: how
they open, pace and explain - never to reuse their words). Output: out/transcripts.json.
"""
import json
import os
import subprocess
import time

EPISODE = None  # unused (the workflow fills it in)
ONLY_LINES = ""
ONLY_SHOTS = ""
W = "/kaggle/working"
OUT = f"{W}/out"
REPO = "https://github.com/niktailnest-collab/the-money-machine"
SECONDS = 300  # the first 5 minutes: hook, promise and how the story is set up


def sh(cmd, timeout=1800):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        print(cmd[:120], "->", r.returncode, (r.stdout + r.stderr)[-600:], flush=True)
    return r


def captions(vid):
    from youtube_transcript_api import YouTubeTranscriptApi
    api = YouTubeTranscriptApi()
    t = api.fetch(vid, languages=["en", "en-US", "en-GB"])
    return [{"t": round(s.start, 1), "text": s.text} for s in t if s.start < SECONDS]


def whisper(vid, asr):
    path = f"/tmp/{vid}.m4a"
    sh(f"yt-dlp -q -f 'bestaudio[ext=m4a]/bestaudio' --download-sections '*0-{SECONDS}' -o {path} "
       f"https://www.youtube.com/watch?v={vid}", timeout=600)
    if not os.path.exists(path):
        raise RuntimeError("audio not available")
    r = asr(path, return_timestamps=True, chunk_length_s=30, batch_size=8)
    return [{"t": round(c["timestamp"][0] or 0, 1), "text": c["text"]} for c in r.get("chunks", [])]


def main():
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    sh("pip install -q youtube-transcript-api yt-dlp")
    sh(f"rm -rf {W}/repo && git clone -q --depth 1 {REPO} {W}/repo")
    queue = json.load(open(f"{W}/repo/data/study_queue.json"))
    out, asr = {}, None
    for item in queue["videos"]:
        vid = item["id"]
        try:
            out[vid] = {"how": "captions", "lines": captions(vid)}
        except Exception as e:
            print(f"{vid}: captions failed ({type(e).__name__}), trying audio", flush=True)
            try:
                if asr is None:
                    import torch
                    from transformers import pipeline
                    asr = pipeline("automatic-speech-recognition", model="openai/whisper-small.en",
                                   device=0 if torch.cuda.is_available() else -1)
                out[vid] = {"how": "audio", "lines": whisper(vid, asr)}
            except Exception as e2:
                out[vid] = {"how": "failed", "why": f"{type(e).__name__} / {type(e2).__name__}: {str(e2)[:200]}"}
        print(vid, out[vid]["how"], len(out[vid].get("lines", [])), flush=True)
        json.dump(out, open(f"{OUT}/transcripts.json", "w"), indent=1)
    print(f"done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
