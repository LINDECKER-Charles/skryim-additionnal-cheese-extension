"""Rendu par bandes horizontales : chacune est courte et reprise si le rendu s'interrompt, puis elles sont fondues ensemble."""
import hashlib

import numpy as np
from PIL import Image

import commun

OVERLAP = 48                 # lignes communes à deux bandes : le débruiteur y converge, le fondu efface le raccord


def signature(name, samples):
    """Empreinte de ce qui change l'image ; une bande d'une autre version n'est jamais reprise."""
    here = commun.LAYOUTS.parent
    parts = [here / f for f in ("scene.py", "montagne.py", "decor.py", "matieres.py")] + [commun.LAYOUTS / f"{name}.json"]
    plan = commun.composition(name)
    text = repr((plan["frame"], plan["stage"], plan.get("character"), samples)).encode() + b"".join(p.read_bytes() for p in parts)
    return hashlib.sha256(text + str((commun.LIBRARY.stat().st_mtime_ns, commun.CHARACTER.stat().st_mtime_ns)).encode()).hexdigest()[:12]


def spans(height, count):
    edges = [round(height * i / count) for i in range(count + 1)]
    return [(max(0, a - OVERLAP // 2), min(height, b + OVERLAP // 2)) for a, b in zip(edges, edges[1:])]


def render(name, target, samples, count, launch):
    width, height = commun.composition(name)["frame"]["size"]
    folder = commun.WORK / "bandes" / f"{name}_{signature(name, samples)}"
    folder.mkdir(parents=True, exist_ok=True)
    pieces = []
    for i, (top, bottom) in enumerate(spans(height, count)):
        piece = folder / f"{i:02}.png"
        if not piece.exists():
            partial = folder / f"{i:02}_en_cours.png"
            low, high = ((height - edge + 0.5) / height for edge in (bottom, top))      # Blender tronque : un demi-pixel vise la bonne ligne
            launch(name, partial, "--echantillons", samples, "--region", 0, low, 1, min(high, 1))
            partial.replace(piece)
        pieces.append((top, bottom, piece))
    total, weights = np.zeros((height, width, 3), np.float32), np.zeros((height, 1, 1), np.float32)
    for top, bottom, piece in pieces:
        pixels = np.asarray(Image.open(piece).convert("RGB"), np.float32)
        if pixels.shape != (bottom - top, width, 3):
            raise SystemExit(f"{piece.name} : {pixels.shape}, attendu {(bottom - top, width, 3)}")
        rows = np.arange(bottom - top) + 0.5
        fade = np.minimum(np.clip(rows / OVERLAP, 0, 1) if top else 1, np.clip(rows[::-1] / OVERLAP, 0, 1) if bottom < height else 1)
        fade = np.broadcast_to(fade, rows.shape)[:, None, None]
        total[top:bottom] += pixels * fade
        weights[top:bottom] += fade
    Image.fromarray(np.rint(total / weights).astype(np.uint8)).save(target)
    print(f"ASSEMBLED {target.name} en {count} bandes")
