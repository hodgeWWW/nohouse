"""The regulars and the dealer: from sculpted parts to what Unreal takes in.

python people.py PARTS OUT [name ...], where PARTS holds what tools/art/characters.py wrote.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

src, out = Path(sys.argv[1]), Path(sys.argv[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
objects = {}
mats = {k: bpy.data.materials.new(k) for k in ('puppet', 'fur_long', 'fur_short')}
for f in sorted(src.glob('*.bin')):
    if sys.argv[3:] and f.name.split('.')[0] not in sys.argv[3:]: continue
    name = f.stem.replace('.', '_')
    raw = f.read_bytes()
    nv, ni = np.frombuffer(raw, np.uint32, 2)
    at = 8

    def take(kind, w, n):
        global at
        a = np.frombuffer(raw, kind, w * n, at)
        at += a.nbytes
        return a.reshape(n, w)
    v, n = take(np.float32, 3, nv), take(np.float32, 3, nv)
    c, u, ix = take(np.float32, 4, nv), take(np.float32, 2, nv), take(np.uint32, 3, ni // 3)
    axes = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(nv)
    me.vertices.foreach_set('co', axes(v).ravel())
    me.loops.add(ix.size)
    me.loops.foreach_set('vertex_index', ix.ravel().astype(np.int32))
    me.polygons.add(len(ix))
    me.polygons.foreach_set('loop_start', np.arange(0, ix.size, 3, np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(ix), 3, np.int32))
    me.update(calc_edges=True)
    # V is turned upside down on the way into Unreal.
    me.uv_layers.new(name='uv').data.foreach_set('uv', np.stack([u[:, 0], 1 - u[:, 1]], 1)[ix.ravel()].astype(np.float32).ravel())
    # Written as plain numbers: the shader knows that they are sRGB.
    me.color_attributes.new('color', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', np.clip(c, 0, 1)[ix.ravel()].astype(np.float32).ravel())
    m = 'puppet' if not name.endswith('_fur') else 'fur_short' if '_hand_' in name else 'fur_long'
    me.materials.append(mats[m])
    me.polygons.foreach_set('use_smooth', [True] * len(ix))
    me.normals_split_custom_set_from_vertices(axes(n))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.select_set(True)
    objects[name] = [m]
bpy.ops.preferences.addon_enable(module='io_scene_fbx')
materials = dict(puppet=dict(shader='puppet', params={}), fur_long=dict(shader='fur', params=dict(Cell=.0010, Clump=.0065)), fur_short=dict(shader='fur', params=dict(Cell=.0008, Clump=.0045)))
# One file for each, small enough for every web page that files are uploaded to.
for kind in sorted({k.split('_')[0] for k in objects}):
    mine = {k: v for k, v in objects.items() if k.split('_')[0] == kind}
    for o in bpy.context.scene.objects: o.select_set(o.name in mine)
    bpy.ops.export_scene.fbx(filepath=str(out / f'people_{kind}.fbx'), use_selection=True, object_types={'MESH'}, use_tspace=False, mesh_smooth_type='OFF',
                             use_mesh_modifiers=False, path_mode='STRIP', embed_textures=False, bake_anim=False, colors_type='LINEAR')
    (out / f'people_{kind}.json').write_text(json.dumps(dict(
        materials=materials, objects=mine, colours=True, nanite=[k for k in mine if not k.endswith('_fur')], lamps=[], views=[], exposure=0, scatter=[]), indent=1))
    print(kind, len(mine), 'parts', (out / f'people_{kind}.fbx').stat().st_size >> 20, 'MB')
