import trimesh, numpy as np
from trimesh.transformations import rotation_matrix, translation_matrix
orig = trimesh.load("housing.stl")
# same steps as align.py / slope2.py, recorded as one matrix: original -> slope frame
m = orig.copy(); M = np.eye(4)
def apply(T):
    global M; m.apply_transform(T); M = T @ M
apply(rotation_matrix(np.radians(45.0), [0,0,1])); apply(translation_matrix(-m.bounds[0]))
if m.extents[0] < m.extents[1]:
    apply(rotation_matrix(np.pi/2, [0,0,1])); apply(translation_matrix(-m.bounds[0]))
apply(rotation_matrix(-np.radians(25.01), [0,1,0]))
ref = trimesh.load("housing_slope.stl")
print("matches saved slope frame:", np.allclose(m.bounds, ref.bounds, atol=0.05))
Minv = np.linalg.inv(M)
place = translation_matrix([150.67, 50.0, 105.92-5.7]) @ rotation_matrix(np.pi/2,[0,0,1])
B = trimesh.load("out/cyd_blende.stl"); B.apply_transform(Minv @ place)
def box(sx, sy, z0, z1):
    b = trimesh.creation.box(extents=[sx, sy, z1-z0]); b.apply_translation([150.67, 50.0, (z0+z1)/2]); return b
pcb = box(50, 86, 98.62, 100.22); lcd = box(50, 69.2, 100.22, 104.72)
for p in (pcb, lcd): p.apply_transform(Minv)
np.savetxt("out/blende_transform.txt", Minv @ place, fmt="%.6f")
scene = trimesh.Scene()
scene.add_geometry(orig, node_name="Gehaeuse", geom_name="Gehaeuse")
scene.add_geometry(B, node_name="CYD_Blende", geom_name="CYD_Blende")
scene.add_geometry(pcb, node_name="CYD_Platine_Dummy", geom_name="CYD_Platine_Dummy")
scene.add_geometry(lcd, node_name="CYD_Display_Dummy", geom_name="CYD_Display_Dummy")
scene.export("out/baugruppe_gehaeuse_cyd.3mf")
B.export("out/cyd_blende_eingebaut.stl")
trimesh.util.concatenate([orig, B]).export("out/baugruppe_gehaeuse_cyd.stl")
print("bezel bounds in original coords", B.bounds.round(2).tolist())
