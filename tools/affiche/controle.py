"""Ce que partagent les deux contrôles d'une disposition : relire le tas sans matière, écrire le bilan, mesurer la mémoire."""
import ctypes
import json
import re
from ctypes import wintypes

import bpy
import numpy as np

import commun
import personnage


class MemoryCounters(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(name, ctypes.c_size_t) for name in (
        "peak_working_set", "working_set", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]


def peak_memory():
    """Pic de mémoire privée du processus, en Go."""
    kernel, counters = ctypes.WinDLL("kernel32"), MemoryCounters(size=ctypes.sizeof(MemoryCounters))
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
    kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.size)
    return counters.peak_pagefile / 2 ** 30


def geometry(mesh):
    """Sommets et triangles d'un maillage, en tableaux."""
    mesh.calc_loop_triangles()
    points, triangles = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.vertices.foreach_get("co", points)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    return points.reshape(-1, 3), triangles.reshape(-1, 3)


class Pile:
    """Les fromages d'une disposition, en tableaux ; seule la géométrie est lue, jamais les images."""

    def __init__(self, name):
        self.layout = commun.read_json(commun.LAYOUTS / f"{name}.json")
        self.entries = self.layout["cheeses"]
        wanted = sorted({e["model"] for e in self.entries})
        with bpy.data.libraries.load(str(commun.LIBRARY)) as (_, target):
            target.objects = wanted
        self.models = {obj.name: geometry(obj.data) for obj in target.objects}
        for obj in personnage.load(commun.composition(name), envelopes=True):      # une entrée par pièce du personnage : chacune est fermée
            points, triangles = geometry(obj.data)
            self.models[obj.name] = points, triangles
            self.entries.append({"model": obj.name, "extra": True, "matrix": [v for row in obj.matrix_world[:3] for v in row]})
        self.main = [i for i, e in enumerate(self.entries) if not e.get("extra")]

    def __len__(self):
        return len(self.entries)

    def placed(self, index):
        entry = self.entries[index]
        matrix = np.array(entry["matrix"], np.float32).reshape(3, 4)
        points, triangles = self.models[entry["model"]]
        return points @ matrix[:, :3].T + matrix[:, 3], triangles

    def cheese(self, index):
        return re.sub(r"_(cut|piece)$", "", self.entries[index]["model"])


def report(kind, name, rows, summary):
    """Imprime les défauts, écrit le bilan et rend le code de sortie ; chaque ligne porte ses motifs dans « défauts »."""
    failed = [r for r in rows if r["défauts"]]
    missing = sorted(set(commun.cheese_ids()) - {r["id"] for r in rows})
    for row in failed:
        print("CHECK", json.dumps(row, ensure_ascii=False), flush=True)
    summary = {"fromages": len(rows), "absents": missing, "en défaut": len(failed), **summary, "mémoire max (Go)": round(peak_memory(), 2)}
    path = commun.WORK / f"{kind}_{name}.json"
    path.write_text(json.dumps({"résumé": summary, "fromages": rows}, ensure_ascii=False, indent=1), "utf8")
    print("SUMMARY", kind, json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if failed or missing else 0
