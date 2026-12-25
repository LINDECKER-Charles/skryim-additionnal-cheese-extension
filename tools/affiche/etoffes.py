"""Matières du personnage : peau, laine, cuir, poil, pâte de fromage, œil, laiton."""
import bpy
from mathutils import Vector

from matieres import Tree, bump, math_node, mix, noise, ramp


def tinted(name):
    t = Tree(name)
    return t, t.node("ShaderNodeVertexColor", layer_name="teinte").outputs["Color"]


def skin():
    t, tint = tinted("peau")
    pores, blotches, veins = noise(t, 34, 4, 0.6), noise(t, 3.2, 5, 0.6), noise(t, 9, 6, 0.7, distortion=1.2)
    color = mix(t, math_node(t, "MULTIPLY", ramp(t, blotches, (0.42, (0, 0, 0)), (0.7, (1, 1, 1))), 0.22), tint, (0.62, 0.16, 0.09))
    color = mix(t, math_node(t, "MULTIPLY", ramp(t, veins, (0.6, (0, 0, 0)), (0.72, (1, 1, 1))), 0.12), color, (0.42, 0.08, 0.06))
    t.shade(Base_Color=color, Roughness=ramp(t, blotches, (0.3, (0.36,) * 3), (0.7, (0.52,) * 3)), Subsurface_Weight=0.35, Subsurface_Radius=(1.0, 0.35, 0.18), Subsurface_Scale=0.10,
            Coat_Weight=0.12, Coat_Roughness=0.3, Normal=bump(t, math_node(t, "ADD", pores, math_node(t, "MULTIPLY", blotches, 0.6)), 0.22, 0.03))
    return t.material


def cloth(name, dark, light, thread=13.0, fuzz=0.35):
    """Laine épaisse : armure croisée, tons irréguliers, duvet en lumière rasante."""
    t = Tree(name)
    place = t.node("ShaderNodeTexCoord").outputs["Object"]
    waves = [t.node("ShaderNodeTexWave", {"Vector": place, "Scale": thread, "Distortion": 1.4, "Detail": 2.0, "Detail Scale": 1.5}, bands_direction=axis).outputs["Fac"] for axis in ("DIAGONAL", "Z")]
    weave, wear = math_node(t, "MULTIPLY", *waves), noise(t, 1.4, 7, 0.62)
    tone = math_node(t, "ADD", math_node(t, "MULTIPLY", weave, 0.35), math_node(t, "MULTIPLY", wear, 0.75))
    t.shade(Base_Color=ramp(t, tone, (0.3, dark), (0.75, light)), Roughness=0.88, Sheen_Weight=fuzz, Sheen_Roughness=0.45, Sheen_Tint=(*light, 1), Normal=bump(t, tone, 0.4, 0.02))
    return t.material


def knit():
    t, tint = tinted("tricot")
    grain = noise(t, 16, 4)
    t.shade(Base_Color=mix(t, math_node(t, "MULTIPLY", grain, 0.35), tint, (0.2, 0.12, 0.05)), Roughness=0.9, Sheen_Weight=0.4, Normal=bump(t, grain, 0.4, 0.03))
    return t.material


def leather():
    t = Tree("cuir")
    grain, wear, cracks = noise(t, 22, 6, 0.7), noise(t, 1.1, 8, 0.65), noise(t, 5, 9, 0.75, distortion=2.0)
    color = mix(t, math_node(t, "MULTIPLY", ramp(t, cracks, (0.52, (0, 0, 0)), (0.7, (1, 1, 1))), 0.45), ramp(t, wear, (0.3, (0.055, 0.02, 0.008)), (0.55, (0.17, 0.066, 0.024)), (0.76, (0.34, 0.16, 0.065))), (0.42, 0.24, 0.12))
    t.shade(Base_Color=color, Roughness=ramp(t, wear, (0.3, (0.34,) * 3), (0.7, (0.58,) * 3)), Coat_Weight=0.15, Coat_Roughness=0.35,
            Normal=bump(t, math_node(t, "ADD", grain, math_node(t, "MULTIPLY", cracks, 0.8)), 0.4, 0.035))
    return t.material


def paste(name="pate", glaze=0.2):
    """Pâte pressée : grain fin, gras luisant, lumière qui pénètre."""
    t, tint = tinted(name)
    grain, large = noise(t, 14, 7, 0.65), noise(t, 2.4, 5)
    t.shade(Base_Color=mix(t, math_node(t, "MULTIPLY", large, 0.35), tint, (0.72, 0.34, 0.06)), Roughness=ramp(t, grain, (0.3, (0.34,) * 3), (0.75, (0.55,) * 3)), Coat_Weight=glaze, Coat_Roughness=0.25,
            Subsurface_Weight=0.35, Subsurface_Radius=(1.0, 0.6, 0.2), Subsurface_Scale=0.10, Normal=bump(t, math_node(t, "ADD", grain, large), 0.3, 0.05))
    return t.material


def metal(name, color, rough=0.28):
    t = Tree(name)
    t.shade(Base_Color=(*color, 1), Metallic=1.0, Roughness=ramp(t, noise(t, 6, 7, 0.7), (0.3, (rough,) * 3), (0.75, (rough + 0.25,) * 3)))
    return t.material


def plain(name, color, rough=0.4, coat=0.0, depth=0.0):
    t = Tree(name)
    t.shade(Base_Color=(*color, 1), Roughness=rough, Coat_Weight=coat, Coat_Roughness=0.08, Subsurface_Weight=depth, Subsurface_Radius=(1.0, 0.5, 0.3), Subsurface_Scale=0.06)
    return t.material


def fur(dark=(0.16, 0.030, 0.006), light=(0.62, 0.17, 0.028)):
    """Poil roux : chaque brin a son ton, le reflet suit la mèche."""
    t = Tree("poil")
    info = t.node("ShaderNodeHairInfo")
    color = ramp(t, info.outputs["Random"], (0.0, dark), (0.55, light), (1.0, (0.78, 0.30, 0.07)))
    t.shade(Base_Color=color, Roughness=0.38, Specular_IOR_Level=0.6, Anisotropic=0.7, Sheen_Weight=0.15)
    return t.material


def eyeball(pupil=0.26, iris=0.60):
    """Œil dont le regard suit l'axe -Y de l'objet : pupille, iris rayonné, blanc injecté."""
    t = Tree(f"oeil {pupil}")
    place = t.node("ShaderNodeVectorMath", {0: t.node("ShaderNodeTexCoord").outputs["Object"]}, operation="NORMALIZE").outputs[0]
    axis = t.node("ShaderNodeSeparateXYZ", {0: place})
    away = math_node(t, "ARCTAN2", t.node("ShaderNodeVectorMath", {0: t.node("ShaderNodeCombineXYZ", {"X": axis.outputs[0], "Y": axis.outputs[2]}).outputs[0]}, operation="LENGTH").outputs["Value"],
                     math_node(t, "MULTIPLY", axis.outputs[1], -1.0))
    spokes = noise(t, 9, 5, 0.7, t.node("ShaderNodeCombineXYZ", {"X": math_node(t, "ARCTAN2", axis.outputs[0], axis.outputs[2]), "Y": math_node(t, "MULTIPLY", away, 0.4)}).outputs[0])
    colored = mix(t, spokes, (0.05, 0.13, 0.03), (0.34, 0.42, 0.10))
    veins = ramp(t, noise(t, 7, 9, 0.75, place, 1.5), (0.55, (0, 0, 0)), (0.66, (1, 1, 1)))
    white = mix(t, math_node(t, "MULTIPLY", veins, t.node("ShaderNodeMapRange", {"Value": away, "From Min": iris, "From Max": 1.5}).outputs[0]), (0.86, 0.82, 0.74), (0.62, 0.10, 0.06))
    edge = lambda at: t.node("ShaderNodeMapRange", {"Value": away, "From Min": at - 0.025, "From Max": at + 0.025}).outputs[0]
    ringed = mix(t, edge(iris - 0.07), colored, (0.02, 0.035, 0.01))
    t.shade(Base_Color=mix(t, edge(iris), mix(t, edge(pupil), (0.002, 0.002, 0.002), ringed), white), Roughness=0.25, Coat_Weight=1.0, Coat_Roughness=0.02)
    return t.material


def look(obj, target):
    """Tourne un œil vers un point."""
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Y", "Z").to_euler()
