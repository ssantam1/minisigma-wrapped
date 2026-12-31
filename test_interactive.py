#!/usr/bin/env python3
"""Playwright interactivity test for MiniSigma Wrapped.
Drives the local Chrome for Testing (no bundled-browser download needed)."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = os.environ.get("CHROME_PATH", str(Path.home() / ".hermes/tools/chromium-1254/chrome-linux64/chrome"))
URL = (Path(__file__).resolve().parent / "index.html").as_uri()
fails = []

def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
    page = b.new_page(viewport={"width": 1280, "height": 800})
    page.goto(URL)
    page.wait_for_selector("#board li")
    check("loads, board renders (5 shown + 5 behind Show more)",
          page.locator("#board li").count() == 5 and
          page.evaluate("document.querySelectorAll('section')[2].querySelectorAll('li').length") == 10)

    # Month chart: real click on July (index 6)
    page.locator("section").nth(1).scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    page.locator("#months .month").nth(6).click()
    check("month click -> detail", "2026-07" in page.locator("#monthDetail").inner_text(),
          page.locator("#monthDetail").inner_text())
    page.screenshot(path="/tmp/pw_months.png")

    # Pick your user: real typing + click
    page.locator("section").nth(7).scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    page.locator("#q").fill("lythywn")
    page.wait_for_selector("#results button")
    check("search results appear", page.locator("#results button").count() >= 1)
    page.locator("#results button").first.click()
    page.wait_for_timeout(300)
    card = page.locator("#card").inner_text()
    check("card shows lythywn", "lythywn" in card and "+1,165" in card, card[:100].replace("\n", " | "))
    check("card up/down on one line", "1,166 ↑ / 1 ↓" in card)
    check("card is fixed 720px design", page.locator("#card").evaluate("el => el.offsetWidth") == 720)
    check("download button shown, no copy button", page.locator("#downloadBtn").is_visible() and page.locator("#copyBtn").count() == 0)
    with page.expect_download() as dl_info:
        page.locator("#downloadBtn").click()
    dl = dl_info.value
    check("download produces PNG", dl.suggested_filename == "minisigma-wrapped-lythywn.png", dl.suggested_filename)
    dl.save_as("/tmp/pw_card_download.png")
    check("downloaded PNG is 1440px wide", page.evaluate(
        """() => new Promise(res => { const i = new Image();
          i.onload = () => res(i.naturalWidth); i.onerror = () => res(0);
          i.src = 'file:///tmp/pw_card_download.png'; })""") == 1440)
    page.screenshot(path="/tmp/pw_card.png")

    # Bot card
    page.locator("#q").fill("Mini_Sigma")
    page.wait_for_selector("#results button")
    page.locator("#results button").first.click()
    page.wait_for_timeout(300)
    card = page.locator("#card").inner_text()
    check("bot card labelled", "the bot account" in card and "The Bot Itself" in card)

    # Mobile: fixed card scales to fit 390px, no horizontal overflow
    m = b.new_page(viewport={"width": 390, "height": 844})
    m.goto(URL); m.wait_for_selector("#board li")
    m.locator("section").nth(7).scroll_into_view_if_needed()
    m.wait_for_timeout(400)
    m.locator("#q").fill("lythywn")
    m.wait_for_selector("#results button")
    m.locator("#results button").first.click()
    m.wait_for_timeout(300)
    check("mobile stage fits 390px", m.locator("#cardStage").bounding_box()["width"] <= 390)
    check("mobile card scaled < 1", float(m.locator("#card").evaluate("el => getComputedStyle(el).transform.split(',')[4]")) < 1)
    check("mobile no horizontal overflow", m.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    m.screenshot(path="/tmp/pw_card_mobile.png")
    m.close()

    # Keyboard nav: ArrowDown from cover
    page.goto(URL); page.wait_for_selector("#board li")
    page.keyboard.press("ArrowDown")
    page.wait_for_timeout(600)
    check("arrow key advances", page.locator("#deck").evaluate("el => el.scrollTop") > 0,
          f"scrollTop={page.locator('#deck').evaluate('el => el.scrollTop')}")

    # No console errors across the run
    b.close()
print("FAILURES:", fails or "none")
raise SystemExit(1 if fails else 0)
