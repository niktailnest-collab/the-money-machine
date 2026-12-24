"""Narration on a free CPU runner: 3 takes a line, Whisper checks the words, the best take is kept with word times."""
import json, re, sys, difflib, os
import soundfile as sf, torch, numpy as np
from chatterbox.tts import ChatterboxTTS
import whisper
cfg = json.load(open("documentary/fetch/lines.json")); out = "out/voice"; os.makedirs(out, exist_ok=True)
torch.set_num_threads(os.cpu_count())
m = ChatterboxTTS.from_pretrained(device="cpu"); w = whisper.load_model("small.en")
norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()
rep = []
for lid, text in cfg["lines"]:
    best = None
    for k in range(3):
        torch.manual_seed(100 + k)
        a = m.generate(text, audio_prompt_path=cfg["voice"], exaggeration=0.55 + 0.1 * k, cfg_weight=0.4)
        a = a.squeeze().cpu().numpy(); p = f"{out}/{lid}_{k}.wav"; sf.write(p, a, m.sr)
        r = w.transcribe(p, word_timestamps=True, language="en")
        s = difflib.SequenceMatcher(None, norm(text), norm(r["text"])).ratio()
        words = [[x["word"].strip(), round(x["start"], 2), round(x["end"], 2)] for g in r["segments"] for x in g["words"]]
        rep.append(dict(id=lid, take=k, score=round(s, 3), dur=round(len(a) / m.sr, 2), heard=r["text"], words=words))
        print(lid, k, round(s, 3), round(len(a) / m.sr, 2), r["text"], flush=True)
    json.dump(rep, open(f"{out}/report.json", "w"), indent=0)
