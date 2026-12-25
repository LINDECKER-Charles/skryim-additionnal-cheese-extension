"""Matières : les fromages à partir de leurs textures, le décor en procédural."""
import bpy

# Croûtes cirées, lavées ou humides : un vernis par-dessus la brillance déjà peinte dans la texture.
GLAZE = {"gouda": 0.55, "leyden": 0.6, "pesto_gouda": 0.6, "vasterbotten": 0.5, "burrata": 0.6, "oaxaca": 0.45, "harzer": 0.5,
         "mont_dor": 0.45, "langres": 0.35, "livarot": 0.3, "maroilles": 0.25, "herve": 0.35, "labneh": 0.4, "raclette": 0.5,
         "san_simon": 0.35, "brunost": 0.35, "tetilla": 0.3, "asiago": 0.25, "torta_casar": 0.3, "weisslacker": 0.4, "murol": 0.25}


class Tree:
    """Raccourcis d'écriture de l'arbre de nœuds d'une matière, ou d'un ciel si owner est donné."""

    def __init__(self, name, owner=None):
        self.material = owner or bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.nodes, self.links = self.material.node_tree.nodes, self.material.node_tree.links
        self.surface, self.output = self.nodes.get("Principled BSDF"), self.nodes.get("Material Output")

    def node(self, kind, inputs=None, **settings):
        n = self.nodes.new(kind)
        for key, value in settings.items():
            setattr(n, key, value)
        for key, value in (inputs or {}).items():
            self.set(n.inputs[key], value)
        return n

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def shade(self, **inputs):
        for key, value in inputs.items():
            self.set(self.surface.inputs[key.replace("_", " ")], value)


def cheese_material(cid, folder):
    t = Tree(f"fromage_{cid}")
    color = t.node("ShaderNodeTexImage", image=bpy.data.images.load(str(folder / "d.png")))
    packed = t.node("ShaderNodeTexImage", image=bpy.data.images.load(str(folder / "n.png")))
    packed.image.colorspace_settings.name, packed.image.alpha_mode = "Non-Color", "CHANNEL_PACKED"
    # Normale DirectX (vert vers le bas) vers la convention de Blender.
    split = t.node("ShaderNodeSeparateColor", {0: packed.outputs["Color"]})
    flip = t.node("ShaderNodeMath", {0: 1.0, 1: split.outputs[1]}, operation="SUBTRACT")
    joined = t.node("ShaderNodeCombineColor", {0: split.outputs[0], 1: flip.outputs[0], 2: split.outputs[2]})
    normal = t.node("ShaderNodeNormalMap", {"Color": joined.outputs[0], "Strength": 1.15})
    rough = t.node("ShaderNodeMapRange", {"Value": packed.outputs["Alpha"], "To Min": 0.82, "To Max": 0.2})
    t.shade(Base_Color=color.outputs["Color"], Roughness=rough.outputs[0], Normal=normal.outputs[0],
            Subsurface_Weight=0.22, Subsurface_Radius=(1.0, 0.55, 0.25), Subsurface_Scale=0.07,
            Coat_Weight=GLAZE.get(cid, 0.0), Coat_Roughness=0.22)
    return t.material


def noise(t, scale, detail=6.0, rough=0.55, vector=None, distortion=0.0):
    coords = vector or t.node("ShaderNodeTexCoord").outputs["Object"]
    return t.node("ShaderNodeTexNoise", {"Vector": coords, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": distortion}).outputs["Fac"]


def ramp(t, value, *stops):
    n = t.node("ShaderNodeValToRGB", {"Fac": value})
    while len(n.color_ramp.elements) < len(stops):
        n.color_ramp.elements.new(0.5)
    for element, (position, color) in zip(n.color_ramp.elements, stops):
        element.position, element.color = position, (*color, 1) if len(color) == 3 else color
    return n.outputs["Color"]


def math_node(t, operation, a, b=0.5):
    return t.node("ShaderNodeMath", {0: a, 1: b}, operation=operation).outputs[0]


def mix(t, factor, a, b):
    n = t.node("ShaderNodeMix", data_type="RGBA")
    t.set(n.inputs["Factor"], factor)
    t.set(n.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else (*a, 1))
    t.set(n.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else (*b, 1))
    return n.outputs[2]


def bump(t, height, strength=0.5, distance=0.1):
    return t.node("ShaderNodeBump", {"Height": height, "Strength": strength, "Distance": distance}).outputs[0]


def facing_up(t, low, high):
    """1 sur ce qui regarde le ciel, 0 sur les parois : là où la neige tient."""
    z = t.node("ShaderNodeSeparateXYZ", {0: t.node("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]
    broken = math_node(t, "ADD", z, math_node(t, "MULTIPLY", math_node(t, "SUBTRACT", noise(t, 1.3)), 0.5))
    return t.node("ShaderNodeMapRange", {"Value": broken, "From Min": low, "From Max": high}).outputs[0]


def stone(name="pierre", dark=(0.035, 0.036, 0.042), light=(0.16, 0.155, 0.15), scale=0.7, snow=None):
    """Roche taillée ; snow = (bas, haut) couvre de neige ce qui est assez plat."""
    t = Tree(name)
    grain, large = noise(t, scale * 6, 10, 0.65), noise(t, scale, 5, 0.5)
    color = mix(t, large, ramp(t, grain, (0.3, dark), (0.72, light)), dark)
    height = math_node(t, "ADD", grain, math_node(t, "MULTIPLY", large, 1.5))
    rough = 0.78
    if snow:
        cover = facing_up(t, *snow)
        color, rough = mix(t, cover, color, (0.82, 0.87, 0.95)), 0.7
        height = math_node(t, "MULTIPLY", height, math_node(t, "SUBTRACT", 1.0, math_node(t, "MULTIPLY", cover, 0.85)))
    t.shade(Base_Color=color, Roughness=rough, Normal=bump(t, height, 0.8, 0.12))
    return t.material


def snow():
    t = Tree("neige")
    fine, soft = noise(t, 9, 8, 0.7), noise(t, 0.35, 4)
    t.shade(Base_Color=(0.34, 0.38, 0.46, 1), Roughness=0.62, Subsurface_Weight=0.35, Subsurface_Radius=(0.5, 0.7, 1.0), Subsurface_Scale=0.12,
            Normal=bump(t, math_node(t, "ADD", math_node(t, "MULTIPLY", fine, 0.25), soft), 0.5, 0.15))
    return t.material


def wood(name="bois", dark=(0.018, 0.009, 0.005), light=(0.13, 0.062, 0.028), axis=0, scale=1.0, frost=None, relief=0.6):
    """Vieux bois : fil étiré le long d'un axe, veines et usure ; frost = (rayon intérieur, rayon extérieur) d'une neige qui gagne le bord."""
    t = Tree(name)
    stretch = [6.0 * scale] * 3
    stretch[axis] = 0.35 * scale
    coords = t.node("ShaderNodeMapping", {"Vector": t.node("ShaderNodeTexCoord").outputs["Object"], "Scale": stretch}).outputs[0]
    shift = t.node("ShaderNodeObjectInfo").outputs["Random"]
    coords = t.node("ShaderNodeVectorMath", {0: coords, 1: t.node("ShaderNodeVectorMath", {0: (37.0, 53.0, 71.0), "Scale": shift}, operation="SCALE").outputs[0]}).outputs[0]
    fibre, veins = noise(t, 3.0, 9, 0.7, coords), noise(t, 0.7, 3, 0.5, coords, 1.6)
    tone = math_node(t, "ADD", math_node(t, "MULTIPLY", fibre, 0.45), math_node(t, "MULTIPLY", veins, 0.6))
    color = ramp(t, tone, (0.36, dark), (0.72, light))
    if frost:
        place = t.node("ShaderNodeNewGeometry").outputs["Position"]
        away = t.node("ShaderNodeVectorMath", {0: place}, operation="LENGTH").outputs["Value"]
        edge = t.node("ShaderNodeMapRange", {"Value": away, "From Min": frost[0], "From Max": frost[1], "To Min": -0.35, "To Max": 0.6}).outputs[0]
        cover = math_node(t, "ADD", edge, math_node(t, "ADD", math_node(t, "MULTIPLY", noise(t, 0.5, 6, 0.6, place), 0.9), math_node(t, "MULTIPLY", fibre, -0.35)))
        color = mix(t, ramp(t, cover, (0.42, (0, 0, 0)), (0.56, (1, 1, 1))), color, (0.78, 0.84, 0.94))
    t.shade(Base_Color=color, Roughness=ramp(t, fibre, (0.3, (0.38,) * 3), (0.8, (0.7,) * 3)), Normal=bump(t, tone, relief, 0.06))
    return t.material


def wax():
    t = Tree("cire")
    t.shade(Base_Color=(0.86, 0.72, 0.48, 1), Roughness=0.42, Subsurface_Weight=0.9, Subsurface_Radius=(1.0, 0.45, 0.15), Subsurface_Scale=0.35)
    return t.material


def glow(name, color, strength):
    t = Tree(name)
    t.links.new(t.node("ShaderNodeEmission", {"Color": (*color, 1), "Strength": strength}).outputs[0], t.output.inputs["Surface"])
    return t.material


def aurora(low, high, strength):
    """Rideau lumineux : UV.x le long du ruban, UV.y en hauteur ; se perd vers le haut en raies verticales."""
    t = Tree("aurore")
    uv = t.node("ShaderNodeSeparateXYZ", {0: t.node("ShaderNodeTexCoord").outputs["UV"]})
    along = t.node("ShaderNodeCombineXYZ", {"X": uv.outputs[0], "Y": math_node(t, "MULTIPLY", uv.outputs[1], 0.02)}).outputs[0]
    rays, waves = noise(t, 46, 5, 0.6, along), noise(t, 5, 3, 0.5, along)
    fade = ramp(t, uv.outputs[1], (0.0, (0, 0, 0)), (0.07, (1, 1, 1)), (0.3, (0.36,) * 3), (1.0, (0, 0, 0)))
    ends = ramp(t, uv.outputs[0], (0.0, (0, 0, 0)), (0.18, (1, 1, 1)), (0.8, (1, 1, 1)), (1.0, (0, 0, 0)))
    level = math_node(t, "MULTIPLY", math_node(t, "MULTIPLY", fade, ends), math_node(t, "MULTIPLY", ramp(t, rays, (0.3, (0.12,) * 3), (0.75, (1, 1, 1))), ramp(t, waves, (0.35, (0.1,) * 3), (0.65, (1, 1, 1)))))
    light = t.node("ShaderNodeEmission", {"Color": ramp(t, uv.outputs[1], (0.0, low), (0.45, low), (0.95, high)), "Strength": math_node(t, "MULTIPLY", level, strength)})
    both = t.node("ShaderNodeAddShader", {0: light.outputs[0], 1: t.node("ShaderNodeBsdfTransparent").outputs[0]})
    t.links.new(both.outputs[0], t.output.inputs["Surface"])
    return t.material


def veil(color, opacity, scale=5.0):
    """Brume en voile : dense en bas, effilochée vers le haut (UV.y)."""
    t = Tree("brume")
    uv = t.node("ShaderNodeSeparateXYZ", {0: t.node("ShaderNodeTexCoord").outputs["UV"]})
    stretched = t.node("ShaderNodeCombineXYZ", {"X": uv.outputs[0], "Y": math_node(t, "MULTIPLY", uv.outputs[1], 0.22)}).outputs[0]
    wisps = math_node(t, "MULTIPLY", math_node(t, "SUBTRACT", noise(t, scale, 6, 0.55, stretched, 0.6)), 1.3)
    top = ramp(t, math_node(t, "ADD", uv.outputs[1], math_node(t, "MULTIPLY", wisps, uv.outputs[1])), (0.0, (1, 1, 1)), (0.35, (0.75,) * 3), (0.8, (0, 0, 0)))
    level = math_node(t, "MULTIPLY", top, opacity)
    light = t.node("ShaderNodeEmission", {"Color": (*color, 1), "Strength": 1.0})
    both = t.node("ShaderNodeMixShader", {0: level, 1: t.node("ShaderNodeBsdfTransparent").outputs[0], 2: light.outputs[0]})
    t.links.new(both.outputs[0], t.output.inputs["Surface"])
    return t.material


def night_sky(stops, stars=1.0):
    """Ciel dégradé selon la hauteur, étoilé ; stops = [(hauteur, couleur)]."""
    world = bpy.data.worlds.new("ciel")
    t = Tree("ciel", world)
    direction = t.node("ShaderNodeTexCoord").outputs["Generated"]
    height = t.node("ShaderNodeSeparateXYZ", {0: direction}).outputs[2]
    cells = t.node("ShaderNodeTexVoronoi", {"Vector": direction, "Scale": 210.0})
    size = math_node(t, "MULTIPLY", math_node(t, "POWER", t.node("ShaderNodeSeparateColor", {0: cells.outputs["Color"]}).outputs[0], 9.0), 0.16)
    star = math_node(t, "MULTIPLY", math_node(t, "LESS_THAN", cells.outputs["Distance"], size), ramp(t, height, (0.1, (0, 0, 0)), (0.3, (1, 1, 1))))
    background = t.nodes["Background"]
    t.set(background.inputs[0], mix(t, math_node(t, "MULTIPLY", star, stars), ramp(t, height, *stops), (1.0, 0.95, 0.88)))
    background.inputs[1].default_value = 1.0
    return world
