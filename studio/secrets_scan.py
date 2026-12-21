"""Never a key in the public repository or in a message (20 Dec 2026).

- `scan(paths)`: secret-looking strings in files (Google / GitHub / Groq / OpenRouter / Telegram / Zapier / AWS /
  Tavily / NVIDIA keys, OAuth refresh tokens, private keys). Run by the tests on every push (tests.yml), so a
  commit that contains one makes the tests fail; `python studio/secrets_scan.py` checks every tracked file.
- `redact(text)`: the same patterns, plus the values of the studio's secret environment variables, replaced by
  [hidden]; used before anything is printed to a public log or sent to Telegram.
"""
import os
import re
import subprocess
import sys

PATTERNS = {
    "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
    "GitHub token": r"\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}",
    "Groq key": r"\bgsk_[A-Za-z0-9]{40,}",
    "OpenRouter / OpenAI key": r"\bsk-(?:or-v1-|proj-)?[A-Za-z0-9_\-]{32,}",
    "Telegram bot token": r"\b\d{8,10}:AA[A-Za-z0-9_\-]{33}\b",
    "Zapier MCP URL": r"mcp\.zapier\.com/api/mcp/(?:s|a)/[A-Za-z0-9_\-=]{20,}",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "Tavily key": r"\btvly-[A-Za-z0-9\-]{20,}",
    "NVIDIA key": r"\bnvapi-[A-Za-z0-9_\-]{30,}",
    "Google refresh token": r"\b1//0[A-Za-z0-9_\-]{40,}",
    "Google OAuth client secret": r"\bGOCSPX-[A-Za-z0-9_\-]{20,}",
    "private key": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    "Kaggle key in JSON": r"\"key\"\s*:\s*\"[0-9a-f]{32}\"",
}
RX = re.compile("|".join(f"(?:{p})" for p in PATTERNS.values()))
SECRET_ENV = ("GEMINI_API_KEY", "GEMINI_WATCH_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "TAVILY_API_KEY",
              "TELEGRAM_BOT_TOKEN", "ZAPIER_MCP_URL", "ZAPIER_MCP_TOKEN", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN",
              "KAGGLE_KEY", "NVIDIA_API_KEY", "CLOUDFLARE_API_TOKEN", "CF_AI_TOKEN", "COHERE_API_KEY",
              "MISTRAL_API_KEY", "GITHUB_MODELS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")
SKIP = re.compile(r"\.(png|jpe?g|gif|webp|mp3|mp4|wav|ogg|zip|task|ttf|otf|woff2?|pdf|npy|pt|bin)$", re.I)


def redact(text):
    s = str(text)
    for k in SECRET_ENV:
        v = os.environ.get(k)
        if v and len(v) >= 8:
            s = s.replace(v, "[hidden]")
    return RX.sub("[hidden]", s)


def scan(paths, root="."):
    """[(path, line number, kind)] for every secret-looking string."""
    found = []
    for p in paths:
        if SKIP.search(p) or p.endswith("secrets_scan.py"):
            continue
        full = os.path.join(root, p)
        try:
            if os.path.getsize(full) > 5_000_000:
                continue
            text = open(full, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for kind, pat in PATTERNS.items():
                if re.search(pat, line):
                    found.append((p, i, kind))
    return found


def tracked(root="."):
    r = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True)
    return r.stdout.splitlines()


if __name__ == "__main__":
    hits = scan(tracked())
    for p, i, kind in hits:
        print(f"{p}:{i}: looks like a {kind}")  # (never the value itself)
    sys.exit(1 if hits else 0)
