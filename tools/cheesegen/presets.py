"""Matières des accessoires et bases réutilisables. Une spec peut écrire {"use": "wood", "base": "#..."} pour partir d'un préréglage."""

PRESETS = {
    "reed": {"base": "#b98f45", "rough": 0.6, "layers": [
        {"type": "fibers", "axis": "around", "size": 0.12, "stretch": 14, "color": "#7d5a24", "mix": 0.6, "height": 0.02}]},
    "cord": {"base": "#c2a472", "rough": 0.85, "layers": [
        {"type": "weave", "style": "herring", "size": 0.25, "color": "#6d5331", "mix": 0.6, "height": 0.04}]},
    "cloth": {"base": "#e6dfcd", "rough": 0.9, "layers": [
        {"type": "weave", "style": "cloth", "size": 0.22, "color": "#a89d83", "mix": 0.5, "height": 0.02},
        {"type": "noise", "size": 3, "cover": 0.35, "color": "#cdbf9b", "mix": 0.5}]},
    "wood": {"base": "#c79a63", "rough": 0.7, "layers": [
        {"type": "fibers", "axis": "around", "size": 0.3, "stretch": 12, "color": "#8d6032", "mix": 0.6, "height": 0.02},
        {"type": "grain", "size": 0.1, "color": "#a87b48", "mix": 0.3}]},
    "stick": {"base": "#cda971", "rough": 0.75, "layers": [
        {"type": "fibers", "axis": "x", "size": 0.15, "stretch": 14, "color": "#93703e", "mix": 0.5, "height": 0.01}]},
    "bark": {"base": "#6b4b34", "rough": 0.95, "layers": [
        {"type": "fibers", "axis": "z", "size": 0.8, "stretch": 5, "color": "#3a281c", "mix": 0.9, "height": 0.14, "soft": 0.7},
        {"type": "cracks", "size": 1.6, "width": 0.12, "color": "#2a1c14", "height": -0.1},
        {"type": "noise", "size": 2.2, "cover": 0.22, "color": "#8f8a76", "mix": 0.6}]},
    "leaf": {"base": "#6f6a34", "rough": 0.7, "layers": [
        {"type": "noise", "size": 3, "cover": 0.5, "color": "#7a5a2c", "mix": 0.7},
        {"type": "stripes", "period": 1.1, "width": 0.14, "angle": 58, "color": "#a39a5c", "mix": 0.6, "height": 0.03}]},
    "dish": {"base": "#a5603a", "rough": 0.55, "layers": [
        {"type": "rings", "period": 0.7, "width": 0.25, "color": "#86482a", "mix": 0.4, "height": -0.02},
        {"type": "grain", "size": 0.1, "color": "#c07c52", "mix": 0.4}]},
    "oil": {"base": "#b8982e", "rough": 0.1, "layers": [{"type": "noise", "size": 2, "color": "#d8bd55", "mix": 0.5}]},
    "hide": {"base": "#d9cfbb", "rough": 0.95, "layers": [
        {"type": "fibers", "axis": "z", "size": 0.25, "stretch": 9, "color": "#8a7858", "mix": 0.7, "height": 0.08},
        {"type": "noise", "size": 7, "cover": 0.35, "soft": 0.25, "color": "#5b4431", "mix": 0.85}]},
    "paste": {"base": "#efe0b4", "rough": 0.55, "layers": [
        {"type": "grain", "size": 0.15, "color": "#dcc98f", "mix": 0.35, "height": 0.01},
        {"type": "rim", "depth": 0.35, "color": "#cda45c", "mix": 0.8}]},
}


def resolve(name, materials):
    """Matière d'une spec, complétée par son préréglage ; append ajoute des couches à celles du préréglage."""
    own = materials.get(name, {})
    base = PRESETS.get(own.get("use", name), {})
    if not own and not base:
        raise ValueError(f"matière sans définition : {name}")
    merged = {**base, **{k: v for k, v in own.items() if k not in ("use", "append")}}
    merged["layers"] = [*merged.get("layers", []), *own.get("append", [])]
    return merged
