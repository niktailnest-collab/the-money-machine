"""Download only the out/ folder of a Kaggle kernel's output, page by page, slowly (avoids rate limits).
python kaggle/fetch_out.py <owner/slug> <dest>"""
import os
import sys
import time

from kaggle.api.kaggle_api_extended import KaggleApi

api = KaggleApi()
api.authenticate()
kernel, dest = sys.argv[1], sys.argv[2]
token, page, got = None, 0, 0
while True:
    for attempt in range(8):
        try:
            files, token = api.kernels_output(kernel, dest, file_pattern=r"^out/", quiet=True, page_token=token,
                                              page_size=200, force=True)
            break
        except Exception as e:  # 429 rate limit: back off and retry the same page
            wait = 30 * (attempt + 1)
            print(f"page {page}: {type(e).__name__} {str(e)[:120]} - waiting {wait}s", flush=True)
            time.sleep(wait)
    else:
        sys.exit("gave up")
    got += len(files)
    page += 1
    print(f"page {page}: {len(files)} kept (total {got})", flush=True)
    if not token:
        break
    time.sleep(2)
print("done", got)
