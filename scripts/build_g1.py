"""Build assets/g1/g1.glb from MuJoCo Menagerie's unitree_g1 (BSD-3, Unitree Robotics).

One glTF node per MJCF body, keeping body pos/quat, so the page can turn joints by name.
Usage: python build_g1.py <menagerie unitree_g1 dir> <out.glb> <keep fraction>
"""
import sys
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
import fast_simplification

src, out, keep = sys.argv[1], sys.argv[2], float(sys.argv[3])
root = ET.parse(f"{src}/g1.xml").getroot()
FILES = {m.get("name") or m.get("file")[:-4]: m.get("file") for m in root.iter("mesh")}
MATS = {n: trimesh.visual.material.PBRMaterial(name=n, baseColorFactor=c, metallicFactor=mt, roughnessFactor=r)
        for n, c, mt, r in (("metal", [205, 208, 214, 255], 0.7, 0.32), ("black", [38, 40, 46, 255], 0.3, 0.55))}


def mat(pos, quat):
    m = trimesh.transformations.quaternion_matrix([float(v) for v in (quat or "1 0 0 0").split()])
    m[:3, 3] = [float(v) for v in (pos or "0 0 0").split()]
    return m


cache = {}


def mesh(name, color):
    if name not in cache:
        m = trimesh.load(f"{src}/assets/{FILES[name]}", force="mesh")
        target = max(300, int(len(m.faces) * keep))
        if len(m.faces) > target:
            v, f = fast_simplification.simplify(m.vertices, m.faces, 1 - target / len(m.faces))
            m = trimesh.Trimesh(v, f)
        cache[name] = m
    m = cache[name].copy()
    m.visual = trimesh.visual.TextureVisuals(material=MATS[color])
    return m


scene = trimesh.Scene(base_frame="world")
tris = 0


def walk(body, parent):
    global tris
    name = body.get("name")
    scene.graph.update(frame_from=parent, frame_to=name, matrix=mat(body.get("pos"), body.get("quat")))
    for i, g in enumerate(body.findall("geom")):
        if g.get("class") != "visual":
            continue
        m = mesh(g.get("mesh"), g.get("material", "metal"))
        tris += len(m.faces)
        scene.add_geometry(m, node_name=f"{name}_v{i}", geom_name=f"{name}_v{i}", parent_node_name=name,
                           transform=mat(g.get("pos"), g.get("quat")))
    for child in body.findall("body"):
        walk(child, name)


walk(root.find("worldbody/body"), "world")
scene.export(out)
# self-check: every hinge we animate exists as a node, and the robot is about 1.3 m tall
names = set(scene.graph.nodes)
for j in ("right_shoulder_pitch_link", "right_shoulder_roll_link", "right_elbow_link", "torso_link", "left_shoulder_roll_link"):
    assert j in names, j
lo, hi = scene.bounds
assert 1.1 < hi[2] - lo[2] < 1.5, scene.bounds
print(f"{len(names)} nodes, {tris} triangles, height {hi[2] - lo[2]:.2f} m")
