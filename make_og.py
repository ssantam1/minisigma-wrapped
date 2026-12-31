#!/usr/bin/env python3
"""Generate og-cover.png: a 1200x630 screenshot of the title page.

Discord (and other link unfurlers) use <meta property="og:image"> as the
embed image. It must be an absolute HTTPS URL to a publicly fetchable
PNG/JPEG — see the tags in make_wrapped.py. This renders the first
section at exactly 1200x630 so Discord shows it large
(twitter:card=summary_large_image), not as an 80px thumbnail.

Run after make_wrapped.py, then commit og-cover.png alongside index.html:
    MINISIGMA_DB=/path/to/database.db python3 make_wrapped.py
    python3 make_og.py
    git add index.html og-cover.png make_wrapped.py make_og.py && git commit && git push
"""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
CHROME = os.environ.get(
    "CHROME_PATH", str(Path.home() / ".hermes/tools/chromium-1254/chrome-linux64/chrome")
)
URL = (ROOT / "index.html").as_uri()
OUT = ROOT / "og-cover.png"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    page = b.new_page(viewport={"width": 1200, "height": 630})
    page.goto(URL)
    page.wait_for_selector("#board li")
    # Hide the fixed navigation chrome so only the title page is captured.
    page.add_style_tag(content=".dots,.hint{display:none !important}")
    # Let the cover counters finish animating (1.2s rAF + 1.4s settle timeout).
    page.wait_for_timeout(1800)
    counters = page.eval_on_selector_all(
        "section:first-of-type [data-count]",
        "els => els.map(e => e.textContent)",
    )
    assert counters == ["7,215", "152"], f"counters not settled: {counters}"
    page.screenshot(path=str(OUT))
    b.close()

from PIL import Image

with Image.open(OUT) as im:
    assert im.size == (1200, 630), f"unexpected size {im.size}"
print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB, 1200x630)")
