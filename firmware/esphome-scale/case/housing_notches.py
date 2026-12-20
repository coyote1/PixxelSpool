"""Aussparungen für die JST-Stecker CN1 und P3 des CYD in das SpoolmanScale-Gehäuse fräsen.

    python3 housing_notches.py "housing NFC reader left.stl" housing_NFC_reader_left_CYD.stl

Braucht trimesh, numpy, manifold3d. Das Gehäuse selbst liegt nicht in diesem Repository (MakerWorld-Modell).
Die Platine liegt mit der Steckerkante nach hinten (zum hohen Ende der Schräge) und mit dem USB-Ende zur Seite mit
der hohen Lasche. Je Stecker entsteht ein Schlitz von 6,5 mm Höhe direkt unter der Platine, der durch die hintere
Wand des Display-Schachts in den Innenraum führt.
"""
import sys
import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix, translation_matrix

SLOPE_DEG = 25.01
PCB_BOTTOM = 98.62          # Platinenunterseite, Koordinaten in der Ebene der Schräge
PCB_BACK_EDGE = 125.67      # hintere lange Platinenkante
USB_END_Y = 7.0             # USB-Ende der Platine
CONNECTORS = {"CN1": (51.0, 63.5), "P3": (67.0, 80.0)}   # mm vom USB-Ende (Foto der Rückseite)


def to_slope_frame(mesh):
    """Matrix: Original-STL -> Ebene der Schräge (wie in assemble.py)."""
    m, M = mesh.copy(), np.eye(4)
    def apply(T):
        nonlocal M
        m.apply_transform(T)
        M = T @ M
    apply(rotation_matrix(np.radians(45.0), [0, 0, 1])); apply(translation_matrix(-m.bounds[0]))
    if m.extents[0] < m.extents[1]:
        apply(rotation_matrix(np.pi / 2, [0, 0, 1])); apply(translation_matrix(-m.bounds[0]))
    apply(rotation_matrix(-np.radians(SLOPE_DEG), [0, 1, 0]))
    return M


def main(src, dst):
    housing = trimesh.load(src)
    M = to_slope_frame(housing)
    h = housing.copy(); h.apply_transform(M)
    for a, b in CONNECTORS.values():
        y0, y1 = USB_END_Y + a - 1.5, USB_END_Y + b + 1.5
        box = trimesh.creation.box(extents=[22, y1 - y0, 6.5])
        box.apply_translation([PCB_BACK_EDGE - 10.5, (y0 + y1) / 2, PCB_BOTTOM - 2.95])
        h = trimesh.boolean.difference([h, box], engine="manifold")
    h.apply_transform(np.linalg.inv(M))
    h.export(dst)
    print(f"{dst}: {housing.volume - h.volume:.0f} mm³ entfernt, wasserdicht: {h.is_watertight}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
