"""Rendu d'une affiche : fromages figés, décor, lumière, cadre.

blender --background --python scene.py -- <composition> <image> [--largeur px] [--echantillons n] [--region x0 y0 x1 y1]
"""
import argparse
import pathlib
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import commun  # noqa: E402
import controle  # noqa: E402
import personnage  # noqa: E402
import montagne  # noqa: E402

U = commun.UNIT


def smoothed(model):
    """Maillage lissé d'un modèle. Laissé en place, le modificateur garderait plus d'un gigaoctet de structures pour l'ensemble du tas."""
    smooth = model.modifiers["lissage"]
    smooth.levels = smooth.render_levels
    mesh = bpy.data.meshes.new_from_object(model.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    model.modifiers.remove(smooth)
    bpy.context.view_layer.update()
    return mesh


def take_models(names):
    """Vide la bibliothèque ouverte ; rend un maillage lissé par modèle demandé."""
    scene = bpy.context.scene
    if scene.rigidbody_world:
        bpy.ops.rigidbody.world_remove()
    meshes = {model: smoothed(bpy.data.objects[model]) for model in sorted(set(names))}
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    return meshes


def load_pile(name):
    """Ouvre la bibliothèque et n'y laisse que le tas ; rend les objets posés, qui se partagent un maillage par modèle."""
    bpy.ops.wm.open_mainfile(filepath=str(commun.LIBRARY))
    scene, layout = bpy.context.scene, commun.read_json(commun.LAYOUTS / f"{name}.json")
    meshes, placed = take_models(e["model"] for e in layout["cheeses"]), []
    for index, entry in enumerate(layout["cheeses"]):
        obj, m = bpy.data.objects.new(f"fromage_{index:03}_{entry['model']}", meshes[entry["model"]]), entry["matrix"]
        obj.matrix_world = Matrix((m[:4], m[4:8], m[8:], (0, 0, 0, 1)))
        scene.collection.objects.link(obj)
        placed.append(obj)
    return placed


def use_gpu(scene):
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            preferences.compute_device_type = kind
        except TypeError:
            continue
        preferences.get_devices()
        for d in preferences.devices:
            d.use = d.type == kind
        if any(d.use for d in preferences.devices):
            scene.cycles.device = "GPU"
            return
    raise SystemExit("aucun GPU OptiX ou CUDA : le rendu prendrait des heures sur le processeur")


def frame(settings, width):
    """Caméra du cadre et taille de l'image."""
    scene = bpy.context.scene
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    data, target = camera.data, Vector(settings["target"]) * U
    camera.location = Vector(settings["eye"]) * U
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    ratio = settings["size"][1] / settings["size"][0]
    data.sensor_fit, data.sensor_width, data.lens = "HORIZONTAL", 24, settings["lens"]
    data.shift_x, data.shift_y = settings.get("shift", [0, 0])
    data.clip_start, data.clip_end = 0.1, 5000
    if "fstop" in settings:
        data.dof.use_dof, data.dof.focus_distance, data.dof.aperture_fstop = True, settings["focus"] * U, settings["fstop"]
    scene.render.resolution_x, scene.render.resolution_y = width, round(width * ratio)
    scene.render.resolution_percentage = 100
    return camera


def quality(samples):
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples = "CYCLES", samples
    scene.cycles.use_adaptive_sampling, scene.cycles.adaptive_threshold = True, 0.015
    scene.cycles.use_denoising, scene.cycles.denoiser = True, "OPENIMAGEDENOISE"
    scene.cycles.max_bounces, scene.cycles.volume_bounces, scene.cycles.transparent_max_bounces = 8, 1, 16
    scene.cycles.sample_clamp_indirect, scene.cycles.blur_glossy = 6, 1.0
    use_gpu(scene)


def shoot(image):
    render = bpy.context.scene.render
    render.image_settings.file_format = "PNG" if str(image).endswith(".png") else "JPEG"
    render.image_settings.quality = 92
    render.filepath = str(pathlib.Path(image).resolve())
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {render.filepath} mémoire max {controle.peak_memory():.1f} Go", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("image")
    parser.add_argument("--largeur", type=int)
    parser.add_argument("--echantillons", type=int, default=64)
    parser.add_argument("--region", type=float, nargs=4)
    args = parser.parse_args(commun.script_args())
    plan = commun.composition(args.name)
    load_pile(args.name)
    for part in personnage.load(plan, envelopes=False):
        bpy.context.scene.collection.objects.link(part)
    montagne.build(plan["platforms"], plan["stage"])
    frame(plan["frame"], args.largeur or plan["frame"]["size"][0])
    quality(args.echantillons)
    render = bpy.context.scene.render
    if args.region:
        render.use_border = render.use_crop_to_border = True
        render.border_min_x, render.border_min_y, render.border_max_x, render.border_max_y = args.region
    shoot(args.image)


if __name__ == "__main__":
    main()
