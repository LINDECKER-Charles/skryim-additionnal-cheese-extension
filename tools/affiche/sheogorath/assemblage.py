"""Shéogorath assis sur son trône de fromages, une part à la main. Pose, prise et sourire viennent du jeu ; la part vient du mod."""
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion

from . import bouchee, chevelure, matiere, modele
from .pose import from_game, turn, unit

HEAD, EYES, BROWS = "MaleHeadBreton", "MaleEyesHumanBlind", "BrowsMaleHumanoid08"
HAIR, HAIRLINE, BEARD, STUBBLE = "HairMaleNord14", "HairLineMaleNord14", "HumanBeard41", "HumanBeardMedium01_1bit"
FACE = {"MoodHappy": 1.0, "MoodSurprise": 0.9, "BrowUpLeft": 0.4, "BlinkLeft": -0.25, "BlinkRight": -0.25}      # expressions du jeu, dosées pour sourire les yeux ouverts
SEATED = ("male/animobjectchaireatingidlebase", 0.5)      # homme assis, buste droit, sa nourriture à la main
TURN, NOD, TILT = 16, 3, 7                               # le corps de trois quarts ; la tête vers l'objectif, à peine baissée et penchée
IRIS = (2.3, 4.7)                                        # contraste puis gain du dessin de l'œil : ses yeux d'aveugle ont un iris gris pâle, qui doit se lire de loin
UNDER = -0.06                                            # dessous des cheveux, posé juste sur la peau : plus bas, le front lissé le recouvre
BROW = (0, -12, 5)                                       # entre les sourcils, d'où les cheveux partent vers l'arrière
CHEST = (6.0, 12.5, -11.5)                               # pointe de la part, depuis le milieu de la tête : devant le haut du torse, sous la barbe
ALONG, UP = (-0.86, 0.10, 0.50), (0.48, 0.12, 0.87)        # la part, dans le repère du jeu : vers la pointe, et son épaisseur
HOLD = 8.5                                               # doigts en retrait de la pointe
CLEAR = 4.7                                              # hauteur des phalanges au-dessus du milieu de la part : demi-épaisseur et rayon d'un doigt
HAND, FACES = "HandMaleBig3rd", "actors/character"
HAIR_MAP, BEARD_MAP, BROW_MAP = f"{FACES}/hair/hairlong", f"{FACES}/beards/beardshort06", f"{FACES}/malebrows/malebrow_8"
OUTFIT_MAP, BOOTS_MAP = "clothes/sheogorath/sheogorath_outfit", "clothes/sheogorath/sheogorath_boots"


def seated(joints):
    """La pose de l'homme assis qui mange, telle quelle ; seuls changent le regard, tourné vers l'objectif, et la prise de la part."""
    pose = from_game(joints, *SEATED)
    look(pose)
    axes, tip = portion_frame(pose)
    for _ in range(4):
        held, _ = grip(pose)
        pose.turned("NPC Hand.R", axes @ held.T)
        _, center = grip(pose)
        pose.bring("NPC Hand.R", pose.position("NPC Hand.R") + tip - axes[:, 0] * HOLD - center, ("NPC Forearm.R", "NPC UpperArm.R"))
    for finger, side in ((1, 1), (2, 1), (3, 1), (4, 1), (0, -1)):
        for _ in range(60):
            if min((knuckle - tip) @ axes[:, 2] * side for knuckle in phalanges(pose, finger)) >= CLEAR:
                break
            pose.rotate(f"NPC Finger{finger}0.R", axes[:, 1], -side)
    return pose


def look(pose):
    """Tourne la tête vers l'objectif, pour moitié par le cou."""
    wanted = turn((0, 0, 1), -TURN) @ turn((1, 0, 0), -NOD) @ turn((0, 1, 0), TILT)
    for bone, share in (("NPC Neck", 0.5), ("NPC Head", 1.0)):
        gap = Matrix((wanted @ pose.placed("NPC Head")[0].T).tolist()).to_quaternion()
        pose.turned(bone, np.array(Quaternion().slerp(gap, share).to_matrix()))


def phalanges(pose, finger):
    """Dernière articulation d'un doigt et son extrémité."""
    before, last = f"NPC Finger{finger}1.R", f"NPC Finger{finger}2.R"
    rotation, shift = pose.placed(last)
    end = pose.rest(last) + (pose.rest(last) - pose.rest(before)) * 0.8
    return pose.position(last), rotation @ end + shift


def portion_frame(pose):
    """Axes de la part, de la croûte vers la pointe puis l'épaisseur en dernier, et place de sa pointe entamée."""
    along = unit(ALONG)
    up = unit(np.array(UP) - along * np.dot(UP, along))
    return np.stack([along, np.cross(up, along), up], 1), pose.position("NPC Head") + CHEST


def grip(pose):
    """Repère de la prise : du poignet vers la paume ouverte, puis du pouce vers les doigts ; et son centre."""
    fingers, thumb = np.mean([pose.position(f"NPC Finger{n}2.R") for n in (1, 2, 3)], 0), pose.position("NPC Finger02.R")
    center = (fingers + thumb) / 2
    along = unit(center - pose.position("NPC Hand.R"))
    up = unit(fingers - thumb - along * np.dot(fingers - thumb, along))
    return np.stack([along, np.cross(up, along), up], 1), center


def carried(part, face, moved):
    """Fait suivre à la barbe, aux sourcils ou aux cheveux la peau qui les porte."""
    away = np.linalg.norm(part.points[:, None] - face[None], axis=2)
    near = np.argsort(away, 1)[:, :5]
    weights = 1 / (np.take_along_axis(away, near, 1) + 0.05) ** 2
    part.points += (moved[near] * weights[..., None]).sum(1) / weights.sum(1, keepdims=True)


def tangent_normals(part, texture, name, size=1024):
    """Convertit une texture de normales du jeu, écrite dans le repère du modèle, en relief qui suit la surface une fois posée."""
    scene, obj = bpy.context.scene, part.object.copy()
    obj.data = part.object.data.copy()
    scene.collection.objects.link(obj)
    obj.modifiers.clear()
    weld(obj.data)
    t, target = matiere.Tree(name), bpy.data.images.new(name, size, size, alpha=False, is_data=True)
    split = t.node("ShaderNodeSeparateColor", {0: matiere.picture(t, texture, data=True).outputs["Color"]})
    swapped = t.node("ShaderNodeCombineColor", {0: split.outputs[0], 1: split.outputs[2], 2: split.outputs[1]})
    t.shade(Normal=t.node("ShaderNodeNormalMap", {"Color": swapped.outputs[0]}, space="OBJECT").outputs[0])
    t.nodes.active = t.node("ShaderNodeTexImage", image=target)
    obj.data.materials.clear()
    obj.data.materials.append(t.material)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 1
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=8)
    target.pack()
    bpy.data.objects.remove(obj)
    return target


def weld(mesh):
    """Recoud les sommets dédoublés par les coutures de texture et rend des quadrilatères là où c'est possible."""
    mesh.normals_split_custom_set([(0, 0, 0)] * len(mesh.loops))
    b = bmesh.new()
    b.from_mesh(mesh)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.002)
    bmesh.ops.join_triangles(b, faces=b.faces, angle_face_threshold=0.7, angle_shape_threshold=0.9, cmp_uvs=True)
    b.to_mesh(mesh)
    b.free()
    mesh.shade_smooth()


def smoothed(mesh, levels):
    """Subdivise en repassant par les sommets d'origine : la forme s'arrondit sans maigrir."""
    obj = bpy.data.objects.new("lissage", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.modifiers.new("lissage", "SUBSURF").levels = levels

    def result():
        obj.data.update()
        return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    wanted = modele.coordinates(mesh)
    for _ in range(2):
        gap = wanted - modele.coordinates(result())[:len(wanted)]
        modele.write(mesh, modele.coordinates(mesh) + gap * 0.7)
        bpy.context.view_layer.update()
    made = result()
    bpy.data.objects.remove(obj)
    made.shade_smooth()
    return made


def solid(name, mesh, points, material, scale, levels):
    """Pièce du jeu une fois posée, recousue et lissée."""
    data = mesh.copy()
    modele.write(data, points)
    weld(data)
    data = smoothed(data, levels) if levels else data
    modele.write(data, modele.coordinates(data) * scale)
    data.materials.clear()
    data.materials.append(material)
    data.name = name
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


class Figure:
    """Le personnage posé : sommets de chaque pièce, dans le repère du jeu, puis tournés vers la caméra."""

    def __init__(self):
        joints = modele.joints()
        self.parts = {}
        for path in (modele.OUTFIT, modele.BOOTS, modele.FACE, modele.HANDS):
            self.parts.update(modele.parts(path))
        heavy, hands = next(iter(modele.parts(modele.HANDS_HEAVY).values())), self.parts[HAND]
        hands.points = hands.points + (heavy.points - hands.points) * modele.WEIGHT
        self.relief = {name: tangent_normals(self.parts[name], texture, f"relief {name}") for name, texture in (
            (HEAD, f"{FACES}/bretonmale/malehead_msn"), (HAND, f"{FACES}/male/malehands_1_msn"))}
        face = self.parts[HEAD].points.copy()
        for name, path in ((HEAD, modele.FACE_MORPHS), (EYES, modele.EYE_MORPHS)):
            modele.expression(self.parts[name], path, FACE)
        for name in (BEARD, STUBBLE, BROWS, HAIR, HAIRLINE):
            carried(self.parts[name], face, self.parts[HEAD].points - face)
        self.pose = seated(joints)
        self.points = {name: facing(self.pose.deform(part)) for name, part in self.parts.items()}
        self.portion = bouchee.portion()
        axes, tip = portion_frame(self.pose)
        self.points["portion"] = facing(modele.coordinates(self.portion.data) @ axes.T + tip)

    def mesh(self, name):
        return self.parts[name].object.data

    def by_head(self, offset):
        """Point attaché à la tête, donné tête droite face à la caméra : x vers la droite de l'image, -y vers l'avant."""
        rotation = self.pose.placed("NPC Head")[0]
        return facing((self.pose.position("NPC Head") + rotation @ (np.array(offset) * (-1, -1, 1)))[None])[0]


def facing(points):
    """Le modèle du jeu regarde vers +Y, la caméra de l'affiche est du côté -Y ; l'origine passe sous le bassin."""
    return np.asarray(points) @ turn((0, 0, 1), 180 + TURN).T - (0, 0, 69.0)


def build(scale):
    """Pièces du rendu."""
    figure, made = Figure(), []
    cloth, boots = matiere.cloth("costume", OUTFIT_MAP, 2.7), matiere.cloth("bottes", BOOTS_MAP, 1.6, sheen=0.05, rough=(0.62, 0.3))
    face = matiere.skin("visage", f"{FACES}/male/malehead", figure.relief[HEAD], 19.0, f"{FACES}/male/maleheaddetail_age40")
    hands = matiere.skin("mains", f"{FACES}/male/malehands_1", figure.relief[HAND], 15.0)
    for name, material, levels in (("Outfit", cloth, 2), ("Boots", boots, 2), (HEAD, face, 3), (HAND, hands, 2), (EYES, matiere.eye("yeux", f"{FACES}/eyes/eyeblind", IRIS), 2)):
        made.append(solid(name, figure.mesh(name), figure.points[name], material, scale, levels))
    modele.write(figure.portion.data, figure.points["portion"] * scale)
    return [*made, figure.portion, *hairs(figure, scale)]


def hairs(figure, scale):
    """Cheveux gris clair, barbe et sourcils : brins par-dessus, plaques du jeu dessous."""
    head, brow, chin, skull = (figure.by_head(offset) for offset in ((0, 0, 0), BROW, (0, -4, -2), (0, 1, 2)))
    swept, grown = lambda p: p - brow, lambda p: p - chin + (0, -2, -5)
    away = lambda p: p - skull
    sideways = lambda p: np.stack([np.sign(p[:, 0] - head[0]), np.zeros(len(p)), np.full(len(p), 0.3)], 1)
    grey = matiere.hair("cheveux", (0.20, 0.19, 0.18), (0.50, 0.48, 0.45), (0.80, 0.78, 0.74))
    white = matiere.hair("barbe", (0.24, 0.22, 0.20), (0.56, 0.53, 0.49), (0.84, 0.81, 0.76))
    made = []
    for name, texture, toward, count, length, lift, thickness, material in (
            (HAIR, HAIR_MAP, swept, 15000, 5.0, (-0.05, 0.16), 0.030, grey), (HAIRLINE, HAIR_MAP, swept, 2600, 3.2, (-0.05, 0.10), 0.026, grey),
            (BEARD, BEARD_MAP, grown, 9000, 1.5, (-0.10, 0.34), 0.022, white), (STUBBLE, BEARD_MAP, grown, 1800, 1.5, (-0.10, 0.3), 0.022, white),
            (BROWS, BROW_MAP, sideways, 900, 1.1, (-0.03, 0.20), 0.024, matiere.hair("sourcils", (0.10, 0.09, 0.085), (0.30, 0.28, 0.26), (0.55, 0.52, 0.48)))):
        card = chevelure.Card(figure.mesh(name), figure.points[name], modele.game_file(f"textures/{texture}.dds"), toward)
        curves = chevelure.strands(card, count, length, away, seed=len(made) + 3, lift=lift)
        made.append(chevelure.hair_object(f"poils {name}", curves, material, scale, thickness))
        if name in (HAIR, HAIRLINE):
            inner = figure.points[name] - UNDER * np.stack([unit(v) for v in away(figure.points[name])])
            made.append(solid(f"dessous {name}", figure.mesh(name), inner, matiere.undercoat(f"dessous {name}", texture, (0.10, 0.095, 0.09), 0.5), scale, 0))
    return made


def envelopes(scale):
    """Volumes fermés, un par membre, pour la simulation et les contrôles."""
    figure, made = Figure(), []

    def hull(name, points):
        b = bmesh.new()
        for p in points * scale:
            b.verts.new(p)
        bmesh.ops.delete(b, geom=[v for v in bmesh.ops.convex_hull(b, input=b.verts)["geom_interior"] if isinstance(v, bmesh.types.BMVert)], context="VERTS")
        bmesh.ops.triangulate(b, faces=b.faces)
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        data = bpy.data.meshes.new(name)
        b.to_mesh(data)
        b.free()
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
        made.append(obj)
    limbs = {}
    for name in ("Outfit", "Boots", HAND):
        part = figure.parts[name]
        for bone, point in zip(np.array(part.bones)[part.weights.argmax(1)], figure.points[name]):
            limbs.setdefault(limb(bone), []).append(point)
    for name, points in limbs.items():
        hull(name, np.array(points))
    hull("tête", np.concatenate([figure.points[n] for n in (HEAD, HAIR, BEARD)]))
    hull("part", figure.points["portion"])
    return made


LIMBS = {"Thigh": "cuisse", "Calf": "jambe", "Foot": "pied", "Toe": "pied", "Forearm": "avant-bras", "perarm": "bras", "perArm": "bras", "Hand": "main", "Finger": "main"}


def limb(bone):
    """Membre auquel appartient un os."""
    stem, _, side = bone.partition(".")
    name = next((name for key, name in LIMBS.items() if key in stem), None)
    if name:
        return f"{name} {side}"
    return "bassin" if "Pelvis" in stem or stem == "NPC Spine" else "buste"
