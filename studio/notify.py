"""Send a Telegram message to the owner (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID from GitHub Secrets)."""
import json
import os
import sys
import time
import urllib.parse
import urllib.request


def telegram(text, button=None, keyboard=None):
    """button: (label, url) shown under the message (the last part, if the text is split); keyboard: a full
    Telegram inline keyboard (the owner's menu) instead."""
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    try:  # (20 Dec 2026) an error text can carry a key or the Zapier URL: never into a chat or a public log
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from studio.secrets_scan import redact
        text = redact(text)
    except Exception:
        pass
    if not tok or not chat:
        print("[notify] no Telegram secrets; message was:\n" + text)
        return False
    for i in range(0, len(text), 3900):  # Telegram's limit is 4096 characters per message
        fields = {"chat_id": chat.strip(), "text": text[i:i + 3900], "disable_web_page_preview": "true"}
        if keyboard and i + 3900 >= len(text):
            fields["reply_markup"] = json.dumps(keyboard)
        elif button and i + 3900 >= len(text):
            fields["reply_markup"] = json.dumps({"inline_keyboard": [[{"text": button[0], "url": button[1]}]]})
        data = urllib.parse.urlencode(fields).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data,
                                     headers={"User-Agent": "money-machines/1.0"})
        for attempt in range(4):  # Telegram sometimes drops the connection: retry, never crash the job
            try:
                urllib.request.urlopen(req, timeout=30).read()
                break
            except Exception as e:
                print(f"[notify] attempt {attempt + 1}: {type(e).__name__}", flush=True)
                time.sleep(5 * (attempt + 1))
        else:
            return False
    return True


def ask_ai(prompt, max_tokens=800):
    """Short plain-language answer from the free AI services: Gemini first, then Groq. None if both fail."""
    g = os.environ.get("GEMINI_API_KEY")
    if g:
        try:  # (20 Dec 2026) the live list of models (renamed / retired ones skipped), then the known aliases
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            from studio import ai
            live = list(ai.models("gemini"))[:2]
        except Exception:
            live = []
        for model in list(dict.fromkeys(live + ["gemini-flash-latest", "gemini-2.5-flash"])):
            try:
                body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                                   "generationConfig": {"maxOutputTokens": max_tokens}}).encode()
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                    headers={"x-goog-api-key": g, "Content-Type": "application/json", "User-Agent": "money-machines/1.0"})
                r = json.loads(urllib.request.urlopen(req, timeout=90).read())
                return r["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:  # model renamed or busy: try the next one
                print(f"[ai] gemini {model}: {type(e).__name__}", flush=True)
    q = os.environ.get("GROQ_API_KEY")
    if q:
        try:
            try:
                from studio import ai
                gm = (list(ai.models("groq")) or ["llama-3.3-70b-versatile"])[0]
            except Exception:
                gm = "llama-3.3-70b-versatile"
            body = json.dumps({"model": gm, "max_tokens": max_tokens,
                               "messages": [{"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", data=body,
                                         headers={"Authorization": f"Bearer {q}", "Content-Type": "application/json",
                                                  "User-Agent": "money-machines/1.0"})
            r = json.loads(urllib.request.urlopen(req, timeout=90).read())
            return r["choices"][0]["message"]["content"]
        except Exception as e:
            print(f"[ai] groq: {type(e).__name__}", flush=True)
    return None


if __name__ == "__main__":
    telegram(" ".join(sys.argv[1:]) or "test")
