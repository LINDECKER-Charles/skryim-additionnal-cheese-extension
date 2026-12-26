"""Icônes des effets et des régions (tools/effets/icons.svg), dessinées par Chromium et rendues en masques."""
import io
import re

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

import commun

SOURCE = commun.ROOT / "tools" / "effets" / "icons.svg"
STYLE = "body{margin:0}svg{display:block;fill:none;stroke:#fff;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.p{fill:#fff}"


def masks(size):
    """{identifiant: masque} de toutes les icônes, à size pixels de côté."""
    symbols = re.findall(r'<symbol id="([\w-]+)" viewBox="([\d ]+)">(.*?)</symbol>', SOURCE.read_text("utf8"), re.S)
    drawn = "".join(f'<svg width="{size}" height="{size}" viewBox="{box}">{shape}</svg>' for _, box, shape in symbols)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": size, "height": size * len(symbols)})
        page.set_content(f"<style>{STYLE}</style>{drawn}")
        strip = np.asarray(Image.open(io.BytesIO(page.screenshot(omit_background=True))).convert("RGBA"))[..., 3]
        browser.close()
    return {name: Image.fromarray(strip[i * size:(i + 1) * size]) for i, (name, _, _) in enumerate(symbols)}
