#!/usr/bin/env python3
"""Screenshot every route in a Phoenix/LiveView app for visual review.

Usage:
  python3 scripts/screenshot_app.py BASE_URL EMAIL [OUTPUT_DIR]

Example:
  python3 scripts/screenshot_app.py http://127.0.0.1:4000 user@moment.local /tmp/shots

Behavior:
  - Logs in via the demo-style email form (no password).
  - Captures both viewport (above-the-fold) and full-page PNGs.
  - Prints the final URL of each page so you can spot redirect loops.
  - Names files by an explicit (path, slug) list — edit the list to match
    your app's routes.
"""

import asyncio, os, sys
from playwright.async_api import async_playwright

# (filename_slug, path) — edit this for your app
VIEWS = [
    ("01-landing",   "/"),
    ("02-today",     "/today"),
    ("03-calendar",  "/calendar"),
    ("04-day",       "/days/2026/7/30"),
    ("05-settings",  "/settings"),
]

# --- CLI args -----------------------------------------------------------
base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4000"
email    = sys.argv[2] if len(sys.argv) > 2 else "demo@example.com"
out_dir  = sys.argv[3] if len(sys.argv) > 3 else "/tmp/moment-screenshots"
os.makedirs(out_dir, exist_ok=True)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900})
        page = await ctx.new_page()

        # Demo-mode login: POST email, no password. If your app uses a
        # different auth flow, replace this section.
        await page.goto(f"{base_url}/users/log-in", wait_until="networkidle")
        print(f"  → at {page.url}")
        await page.fill('input[name="user[email]"]', email)
        await page.click('button[type="submit"]')
        await page.wait_for_url("**/today", timeout=10000)
        print(f"  → logged in, at {page.url}")

        for slug, path in VIEWS:
            url = f"{base_url}{path}"
            await page.goto(url, wait_until="networkidle")
            await page.wait_for_timeout(1000)  # settle animations
            viewport_path = os.path.join(out_dir, f"{slug}.png")
            full_path     = os.path.join(out_dir, f"{slug}-full.png")
            await page.screenshot(path=viewport_path, full_page=False)
            await page.screenshot(path=full_path, full_page=True)
            print(f"✓ {slug}  ({path})  → {page.url}")

        await browser.close()
    print(f"\nSaved {len(VIEWS) * 2} screenshots to {out_dir}/")


if __name__ == "__main__":
    asyncio.run(main())
