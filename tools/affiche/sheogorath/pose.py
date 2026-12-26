"""Pose : celle d'une animation du jeu, lue os par os, puis déformation des maillages par leurs poids."""
import re

import addon_utils
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import modele


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def turn(axis, degrees):
    return np.array(Matrix.Rotation(np.radians(degrees), 3, Vector(axis)))


def between(a, b):
    """Plus petite rotation qui amène la direction a sur b."""
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


class Pose:
    """Chaque os tourne autour de son articulation, dans le repère de repos ; ses enfants suivent."""

    def __init__(self, joints, local):
        self.joints, self.local = joints, local

    def rest(self, bone):
        return self.joints[bone][0]

    def placed(self, bone):
        """Rotation et translation qui mènent du repos à la pose."""
        if bone is None:
            return np.eye(3), np.zeros(3)
        at, parent = self.joints[bone]
        rotation, shift = self.placed(parent)
        own = self.local.get(bone)
        return (rotation, shift) if own is None else (rotation @ own, shift + rotation @ (at - own @ at))

    def position(self, bone):
        rotation, shift = self.placed(bone)
        return rotation @ self.rest(bone) + shift

    def borrow_arm(self, other, side):
        """Reprend à une autre pose tout un bras, de la clavicule aux doigts."""
        self.local.update({b: r for b, r in other.local.items() if b.endswith(f".{side}") and any(s in b for s in ("Clavicle", "pperArm", "pperarm", "orearm", "Hand", "Finger"))})

    def rotate(self, bone, axis, degrees):
        """Tourne un os autour d'un axe de la scène."""
        self.turned(bone, turn(axis, degrees))

    def turned(self, bone, rotation):
        parent = self.placed(self.joints[bone][1])[0]
        self.local[bone] = parent.T @ rotation @ parent @ self.local.get(bone, np.eye(3))

    def bring(self, bone, target, chain, rounds=12):
        """Amène un os sur une cible en tournant le moins possible les articulations de la chaîne, de la plus proche à la plus lointaine."""
        for _ in range(rounds):
            for joint in chain:
                pivot = self.position(joint)
                self.turned(joint, between(self.position(bone) - pivot, target - pivot))

    def deform(self, part):
        """Sommets d'un maillage dans la pose."""
        moved = np.zeros_like(part.points)
        for column, bone in enumerate(part.bones):
            name = bone if bone in self.joints else fallback(bone)
            rotation, shift = self.placed(name)
            moved += part.weights[:, column:column + 1] * (part.points @ rotation.T + shift)
        return moved


def fallback(bone):
    """Os d'appoint absents du squelette de base : ils suivent leur segment."""
    stem, side = bone.rsplit(".", 1) if "." in bone else (bone, "")
    for prefix, owner in (("NPC UpperarmTwist", "NPC UpperArm"), ("NPC ForearmTwist", "NPC Forearm")):
        if stem.startswith(prefix):
            return f"{owner}.{side}"
    raise KeyError(bone)


def nif_name(bone):
    """« NPC L Thigh [LThg] » dans les animations, « NPC Thigh.L » dans les maillages importés."""
    bone = re.sub(r"\s*\[.*\]$", "", bone)
    sided = re.match(r"(NPC )?([LR]) (.+)$", bone) or re.match(r"(NPC |AnimObject)([LR])()$", bone)
    return f"{sided[1] or ''}{sided[3]}.{sided[2]}" if sided else re.sub(r"^NPC ([LR]) (.+)$", r"NPC \2.\1", bone)


def from_game(joints, animation, moment):
    """Pose d'une animation du jeu à un instant donné, de 0 à 1."""
    addon_utils.enable("io_scene_nifly", default_set=True)
    from io_scene_nifly.hkx import anim_skyrim
    skeleton = anim_skyrim.load_skyrim_skeleton(str(modele.game_file(modele.ANIMATED_SKELETON)))
    played = anim_skyrim.load_skyrim_animation(str(modele.game_file(f"{modele.ANIMATIONS}/{animation}.hkx")))
    frame = min(int(moment * played.num_frames), played.num_frames - 1)
    still = [bone.rotation for bone in skeleton.reference_pose]
    moving = [track.rotations[min(frame, len(track.rotations) - 1)] if track.rotations else still[i] for i, track in enumerate(played.tracks)]
    before, after = (chained(skeleton.parents, rotations) for rotations in (still, moving))
    world = {nif_name(name): after[i] @ before[i].T for i, name in enumerate(skeleton.bones)}
    local = {}
    for bone, (_, parent) in joints.items():
        if bone in world:
            while parent and parent not in world:
                parent = joints[parent][1]
            local[bone] = (world[parent].T if parent else np.eye(3)) @ world[bone]
    return Pose(joints, local)


def chained(parents, rotations):
    """Rotations cumulées de la racine à chaque os ; un parent précède toujours ses enfants."""
    world = []
    for parent, (x, y, z, w) in zip(parents, rotations):
        own = np.array(Quaternion((w, x, y, z)).normalized().to_matrix())
        world.append(own if parent < 0 else world[parent] @ own)
    return world
