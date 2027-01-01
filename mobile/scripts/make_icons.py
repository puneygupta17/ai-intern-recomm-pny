"""Draw the app icon and the splash image from the website's logo (frontend/public/favicon.svg).

Run from mobile/ with the project's virtual environment: python scripts/make_icons.py
Then build the APK again; `npx expo prebuild` copies the images into android/.
"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

MOBILE = Path(__file__).resolve().parents[1]
svg = (MOBILE.parent / "frontend/public/favicon.svg").read_text()
tile = re.search(r"<rect[^>]*/>", svg).group()
square = svg.replace(tile, tile.replace(' rx="15"', ""))
mark = svg.replace(tile, "")
white = mark.replace("#7de3ff", "#fff")
background = re.sub(r"<path[^>]*/>|<circle[^>]*/>", "", square)

# Android crops an adaptive icon to a circle or a rounded square: only the middle 61 % is always visible.
IMAGES = {  # file: (drawing, image size, share of the image it fills)
    "icon.png": (square, 1024, 1),
    "android-icon-background.png": (background, 512, 1),
    "android-icon-foreground.png": (mark, 512, 0.62),
    "android-icon-monochrome.png": (white, 432, 0.62),
    "splash-icon.png": (svg, 1024, 1),
    "favicon.png": (svg, 48, 1),
}

with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    for name, (drawing, size, share) in IMAGES.items():
        page.set_viewport_size({"width": size, "height": size})
        page.set_content(f"<style>body{{margin:0;display:grid;place-items:center;height:100vh}}svg{{width:{size * share}px;display:block}}</style>{drawing}")
        page.screenshot(path=MOBILE / "assets" / name, omit_background=True)
