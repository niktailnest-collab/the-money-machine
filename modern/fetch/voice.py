"""Qwen3-TTS (Apache-2.0): design a new voice from a description, then keep that same voice for every line."""
import json, os, re, sys, difflib, time, torch, soundfile as sf, whisper
from qwen_tts import Qwen3TTSModel
torch.set_num_threads(os.cpu_count()); os.makedirs("out/voice", exist_ok=True); who = sys.argv[1]
D = {"him": "A man in his late twenties with a warm, slightly low voice, talking to a smart friend across a table. Relaxed, curious and quick, with natural ups and downs, a hint of a smile and small pauses before the surprising part. Close to the microphone. Never like an announcer or an advert.",
     "her": "A woman around thirty with a clear, warm, low-to-mid voice, telling a friend a story she finds fascinating. Conversational and confident, quick on the easy parts and slower on the numbers, dry humour, natural breaths. Close to the microphone. Never like an announcer or an advert."}[who]
REF = "Okay, so this is the part that got me. He built the whole thing on his own, in his apartment, and nobody believed it would work. And then, in about three weeks, everything changed."
J = json.load(open("modern/fetch/lines.json"))["lines"]; kw = dict(device_map="cpu", dtype=torch.float32)
m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", **kw); torch.manual_seed(5)
w, sr = m.generate_voice_design(text=REF, language="English", instruct=D); sf.write(f"out/voice/ref_{who}.wav", w[0], sr); print("ref", len(w[0]) / sr, flush=True); del m
m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", **kw); p = m.create_voice_clone_prompt(ref_audio=(w[0], sr), ref_text=REF); W = whisper.load_model("small.en")
n = lambda s: re.sub(r"[^a-z0-9 ]", " ", s.lower()).split(); rep = []
for lid, t in J:
    for k in range(2):
        a = time.time(); torch.manual_seed(20 + k); o, sr = m.generate_voice_clone(text=t, language="English", voice_clone_prompt=p); f = f"out/voice/{who}_{lid}_{k}.wav"; sf.write(f, o[0], sr)
        r = W.transcribe(f, word_timestamps=True, language="en"); ws = [[x["word"].strip(), round(x["start"], 2), round(x["end"], 2)] for g in r["segments"] for x in g["words"]]
        rep.append(dict(id=lid, take=k, score=round(difflib.SequenceMatcher(None, n(t), n(r["text"])).ratio(), 3), dur=round(len(o[0]) / sr, 2), heard=r["text"], words=ws)); print(lid, k, rep[-1]["score"], rep[-1]["dur"], round(time.time() - a), r["text"], flush=True)
    json.dump(rep, open(f"out/voice/report_{who}.json", "w"))
