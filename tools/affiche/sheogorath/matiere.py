"""Matières du personnage, à partir des textures du jeu : teintes recalées, reliefs convertis, grain ajouté pour le gros plan."""
import bpy

from matieres import Tree, math_node, mix, noise, ramp

from . import modele

FLESH = (0.40, 0.29, 0.235)            # teinte de peau de sa fiche (167, 134, 122), à peine éclaircie
DETAIL = 0.054                         # gris neutre des textures de rides


def picture(t, source, data=False):
    image = source if isinstance(source, bpy.types.Image) else bpy.data.images.load(str(modele.game_file(f"textures/{source}.dds")), check_existing=not data)
    if data:
        image.colorspace_settings.name = "Non-Color"
    return t.node("ShaderNodeTexImage", image=image)


def scaled(t, color, gain):
    n = t.node("ShaderNodeVectorMath", {0: color, 1: gain if isinstance(gain, tuple) else (gain,) * 3}, operation="MULTIPLY")
    return n.outputs[0]


def relief(t, source, strength=1.0, flip=True, grain=None):
    """Relief d'une texture de normales ; celles du jeu ont le vert vers le bas."""
    packed = picture(t, source, data=True)
    color = packed.outputs["Color"]
    if flip:
        split = t.node("ShaderNodeSeparateColor", {0: color})
        color = t.node("ShaderNodeCombineColor", {0: split.outputs[0], 1: math_node(t, "SUBTRACT", 1.0, split.outputs[1]), 2: split.outputs[2]}).outputs[0]
    normal = t.node("ShaderNodeNormalMap", {"Color": color, "Strength": strength}).outputs[0]
    if grain:
        height, amount, distance = grain
        normal = t.node("ShaderNodeBump", {"Height": height, "Strength": amount, "Distance": distance, "Normal": normal}).outputs[0]
    return normal, packed.outputs["Alpha"]


def skin(name, diffuse, normals, gain, detail=None):
    """Peau : dessin du jeu ramené à la teinte de la fiche, pores et lumière sous la surface."""
    t = Tree(name)
    pores, blotches = noise(t, 30, 5, 0.65), noise(t, 2.6, 5, 0.6)
    color = scaled(t, picture(t, diffuse).outputs["Color"], tuple(gain * c for c in FLESH))
    if detail:
        wrinkles = scaled(t, mix(t, 0.55, (DETAIL,) * 3, picture(t, detail).outputs["Color"]), 1 / DETAIL)
        color = t.node("ShaderNodeVectorMath", {0: color, 1: wrinkles}, operation="MULTIPLY").outputs[0]
    color = mix(t, math_node(t, "MULTIPLY", ramp(t, blotches, (0.45, (0, 0, 0)), (0.72, (1, 1, 1))), 0.16), color, (0.50, 0.13, 0.08))
    t.shade(Base_Color=color, Roughness=ramp(t, blotches, (0.3, (0.40,) * 3), (0.7, (0.55,) * 3)), Subsurface_Weight=0.25, Subsurface_Radius=(1.0, 0.36, 0.2), Subsurface_Scale=0.035,
            Coat_Weight=0.10, Coat_Roughness=0.35, Normal=relief(t, normals, 0.75, flip=False, grain=(pores, 0.12, 0.01))[0])
    return t.material


def cloth(name, texture, gain, thread=90.0, sheen=0.35, rough=(0.86, 0.56)):
    """Étoffe ou cuir : couleurs et broderies du jeu, trame fine par-dessus."""
    t = Tree(name)
    place = t.node("ShaderNodeTexCoord").outputs["UV"]
    weave = math_node(t, "MULTIPLY", *(t.node("ShaderNodeTexWave", {"Vector": place, "Scale": thread, "Distortion": 0.6}, bands_direction=axis).outputs["Fac"] for axis in "XY"))
    normal, shine = relief(t, f"{texture}_n", 1.3, grain=(weave, 0.10, 0.008))
    color = scaled(t, picture(t, texture).outputs["Color"], gain)
    wear = noise(t, 2.2, 7, 0.62)
    t.shade(Base_Color=mix(t, math_node(t, "MULTIPLY", wear, 0.22), color, (0.02, 0.012, 0.016)), Normal=normal,
            Roughness=t.node("ShaderNodeMapRange", {"Value": shine, "To Min": rough[0], "To Max": rough[1]}).outputs[0], Sheen_Weight=sheen, Sheen_Roughness=0.4)
    return t.material


def eye(name, texture, tone):
    """Œil du jeu, sous un film humide ; la transparence de sa texture porte l'ombre des paupières."""
    t = Tree(name)
    drawn, (contrast, gain) = picture(t, texture), tone
    color = scaled(t, t.node("ShaderNodeGamma", {"Color": drawn.outputs["Color"], "Gamma": contrast}).outputs[0], gain)
    t.shade(Base_Color=color, Alpha=drawn.outputs["Alpha"], Roughness=0.4, Coat_Weight=0.6, Coat_Roughness=0.03, Subsurface_Weight=0.12, Subsurface_Scale=0.02)
    return t.material


def undercoat(name, texture, color, depth=0.9):
    """Dessous des poils : la plaque du jeu, assombrie, bouche les jours entre les brins."""
    t = Tree(name)
    drawn = picture(t, texture)
    grey = t.node("ShaderNodeHueSaturation", {"Color": drawn.outputs["Color"], "Saturation": 0.3, "Value": 1.35}).outputs[0]
    t.shade(Base_Color=mix(t, depth, grey, color), Roughness=0.75, Alpha=math_node(t, "GREATER_THAN", drawn.outputs["Alpha"], 0.45))
    return t.material


def hair(name, dark, light, pale):
    """Poil : chaque brin a son ton, plus sombre à la racine."""
    t = Tree(name)
    info = t.node("ShaderNodeHairInfo")
    tone = ramp(t, info.outputs["Random"], (0.0, dark), (0.5, light), (1.0, pale))
    t.shade(Base_Color=mix(t, ramp(t, info.outputs["Intercept"], (0.0, (0.55,) * 3), (0.45, (0, 0, 0))), tone, dark), Roughness=0.36, Specular_IOR_Level=0.55, Anisotropic=0.6)
    return t.material
