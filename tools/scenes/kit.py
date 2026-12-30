"""Builds a scene in Blender, and writes it down for the game.

Y is up and one unit is a metre, as in the game. A scene file describes its
objects with the helpers here, then calls `finish`: `preview` renders a picture
with path tracing, `export` writes NAME.fbx and NAME.json for the engine, which
lights the scene itself.
"""
import json
import math
import random
import sys
from contextlib import contextmanager
from pathlib import Path

import bpy
import bmesh        # only there once bpy is loaded
import numpy as np
from mathutils import Euler, Matrix, Vector

TEX = Path(sys.argv[1])
OUT = Path(sys.argv[2])
MODE = sys.argv[3] if len(sys.argv) > 3 else 'preview'     # preview or export
SIZE = json.loads((TEX / 'size.json').read_text())
SIZE['art'] = 1
rng = random.Random(4)

things = {}         # object -> material -> {verts, faces, uvs}
count = {}
inside = None
mats = {}
lamps = []
extra = {}          # anything else the game should know about the scene
scatter = []        # {object, places: [x, y, z, yaw, size]}
stack = [Matrix()]
off = [0.0]


def mat(name, tex=None, tint=(1, 1, 1), rough=1.0, metal=None, glow=None, glass=0.0, bump=1.0, scale=1.0, shader=None, **params):
    """GLOW is a colour times an energy. GLASS is how much one can see through it.
    SHADER names a file in unreal/Shaders, which PARAMS go to; the rest is then only for the preview."""
    mats[name] = dict(tex=tex, tint=list(tint), rough=rough, metal=metal, glow=list(glow) if glow else None, glass=glass, bump=bump, scale=scale / SIZE.get(tex, 1))
    if shader: mats[name].update(shader=shader, params=params)
    return name


def hexa(h, k=1.0):
    f = lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16) / 255) * k for i in (1, 3, 5))


@contextmanager
def at(pos=(0, 0, 0), rot=(0, 0, 0), size=1.0):
    e = Euler([math.radians(a) for a in rot], 'YXZ').to_matrix().to_4x4()
    stack.append(stack[-1] @ Matrix.Translation(pos) @ e @ Matrix.Scale(size, 4))
    yield
    stack.pop()


@contextmanager
def thing(name):
    """Everything built inside becomes one object. Outside of any, every shape is its own."""
    global inside
    old, inside = inside, fresh(name)
    yield
    inside = old


def fresh(name):
    count[name] = count.get(name, 0) + 1
    return f'{name}_{count[name]:03}'


def slot(m):
    return things.setdefault(inside or fresh(m), {}).setdefault(m, dict(v=[], f=[], u=[]))


def put(m, verts, faces, uvs):
    """UVS holds one pair per corner, in metres."""
    p = slot(m)
    n = len(p['v'])
    M = stack[-1]
    p['v'].extend((M @ Vector(v))[:] for v in verts)
    p['f'].extend([i + n for i in f] for f in faces)
    k = mats[m]['scale']
    du, dv = rng.random() * 8, rng.random() * 8
    p['u'].extend((u * k + du, v * k + dv) for u, v in uvs)


def from_bm(bm, m, along=None):
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    vs = [v.co.copy() for v in bm.verts]
    lo, hi = [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
    if along is None: along = max(range(3), key=lambda i: hi[i] - lo[i])
    uvs, faces = [], []
    for f in bm.faces:
        a = max(range(3), key=lambda i: abs(f.normal[i]))
        rest = [i for i in range(3) if i != a]
        vax = along if along in rest else rest[1]
        uax = rest[0] if rest[1] == vax else rest[1]
        faces.append([v.index for v in f.verts])
        uvs += [(v.co[uax] + a * .37, v.co[vax]) for v in f.verts]
    bm.free()
    put(m, vs, faces, uvs)


def box(m, size, pos=(0, 0, 0), rot=(0, 0, 0), bevel=.004, seg=2, along=None, taper=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.y > 0 else 1
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1], v.co.z * size[2] * k))
    bevel = min(bevel, min(size) * .45)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, affect='EDGES', profile=.5)
    with at(pos, rot):
        from_bm(bm, m, along)


def lathe(m, profile, pos=(0, 0, 0), rot=(0, 0, 0), segs=48, half=0.0, arc=1.0, flat=False):
    """PROFILE is (radius, height) pairs, spun round Y; HALF pulls it to an oval along X.
    FLAT lays the texture on from above."""
    ring = []
    n = int(segs * arc)
    for s in range(n + 1):
        a = 2 * math.pi * s / segs
        if half and s in (0, segs // 2, segs): pass
        ring.append((math.sin(a), math.cos(a), half * (1 if 0 < s < segs / 2 else -1 if segs / 2 < s < segs else 0)))
    if half:
        r2 = []
        for s, (x, z, h) in enumerate(ring):
            if s == 0: r2 += [(x, z, half)]
            elif s == segs // 2: r2 += [(x, z, half), (x, z, -half)]
            elif s == segs: r2 += [(x, z, -half), (0, 1, half)]
            else: r2.append((x, z, h))
        ring = r2
    vs, fs, us = [], [], []
    d = [0.0]
    for i in range(1, len(profile)): d.append(d[-1] + math.dist(profile[i], profile[i - 1]))
    w = [0.0]
    big = max(p[0] for p in profile)
    for i in range(1, len(ring)):
        a, b = ring[i - 1], ring[i]
        w.append(w[-1] + math.hypot(a[0] * big + a[2] - b[0] * big - b[2], (a[1] - b[1]) * big))
    k = len(profile)
    for x, z, h in ring:
        for r, y in profile: vs.append((x * r + h, y, z * r))
    for i in range(len(ring) - 1):
        for j in range(k - 1):
            q = [i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1]
            fs.append(q)
            if flat: us += [(vs[c][0], vs[c][2]) for c in q]
            else: us += [(w[i], d[j]), (w[i + 1], d[j]), (w[i + 1], d[j + 1]), (w[i], d[j + 1])]
    with at(pos, rot): put(m, vs, fs, us)


def pipe(m, pts, r, segs=12, bend=.08, caps=True):
    """A tube through PTS with rounded corners."""
    P = [Vector(p) for p in pts]
    path = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        k = min(bend, (a - b).length * .45, (c - b).length * .45)
        s, e = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        for t in range(7):
            t /= 6
            path.append(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t)
    path.append(P[-1])
    vs, fs, us = [], [], []
    up = Vector((.31, .87, .22))
    dist = 0
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        x = t.cross(up).normalized()
        y = t.cross(x)
        if i: dist += (p - path[i - 1]).length
        for s in range(segs):
            a = 2 * math.pi * s / segs
            vs.append((p + x * math.cos(a) * r + y * math.sin(a) * r)[:])
        if i:
            for s in range(segs):
                q = [(i - 1) * segs + s, (i - 1) * segs + (s + 1) % segs, i * segs + (s + 1) % segs, i * segs + s]
                fs.append(q)
                dl = (p - path[i - 1]).length
                c = 2 * math.pi * r / segs
                us += [(s * c, dist - dl), ((s + 1) * c, dist - dl), ((s + 1) * c, dist), (s * c, dist)]
    if caps:
        for ring in (list(range(segs))[::-1], list(range(len(vs) - segs, len(vs)))):
            fs.append(ring)
            us += [(0, 0)] * segs
    put(m, vs, fs, us)


def moulding(m, profile, a, b, out):
    """PROFILE (away from the wall, up) drawn along the wall from A to B; OUT points into the room."""
    a, b, o = Vector(a), Vector(b), Vector(out)
    k = len(profile)
    vs = [(p + o * x + Vector((0, y, 0)))[:] for p in (a, b) for x, y in profile]
    L = (b - a).length
    d = [0.0]
    for i in range(1, k): d.append(d[-1] + math.dist(profile[i], profile[i - 1]))
    flip = (b - a).cross(Vector((0, 1, 0))).dot(o) > 0
    fs, us = [], []
    for j in range(k - 1):
        q, u = [j, j + 1, k + j + 1, k + j], [(d[j], 0), (d[j + 1], 0), (d[j + 1], L), (d[j], L)]
        if flip: q, u = q[::-1], u[::-1]
        fs.append(q)
        us += u
    put(m, vs, fs, us)


def grid(m, nx, ny, f, scale=1.0, flip=False):
    """A sheet: F(u, v) gives a point for u, v in 0..1."""
    vs = [Vector(f(i / nx, j / ny)) for j in range(ny + 1) for i in range(nx + 1)]
    fs, us = [], []
    w, h = (vs[nx] - vs[0]).length * scale, (vs[-1] - vs[nx]).length * scale
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            q = [a, a + 1, a + nx + 2, a + nx + 1]
            u = [(i / nx * w, j / ny * h), ((i + 1) / nx * w, j / ny * h), ((i + 1) / nx * w, (j + 1) / ny * h), (i / nx * w, (j + 1) / ny * h)]
            fs.append(q[::-1] if flip else q)
            us += u[::-1] if flip else u
    put(m, [v[:] for v in vs], fs, us)


def cushion(m, size, pos=(0, 0, 0), rot=(0, 0, 0), puff=.04, tuft=None, button=None):
    """A stuffed slab facing +Z. TUFT (columns, rows) pulls it in at buttons."""
    w, h, d = size
    n, k = (tuft[0] * 8, tuft[1] * 8) if tuft else (18, 18)
    pits = []
    if tuft:
        for r in range(tuft[1]):
            for c in range(tuft[0] + (r % 2) - 1 if tuft[0] > 1 else 1):
                pits.append(((c + (.5 if r % 2 else 1.0)) / tuft[0] if tuft[0] > 1 else .5, (r + .5) / tuft[1]))

    def f(u, v):
        x, y = (u - .5) * w, (v - .5) * h
        edge = (1 - abs(2 * u - 1) ** 7) * (1 - abs(2 * v - 1) ** 7)
        z = d * edge ** .5 + puff * edge * (1 - (2 * u - 1) ** 2 * .4)
        for a, b in pits:
            q = math.hypot((u - a) * w, (v - b) * h)
            z -= puff * 1.15 * math.exp(-(q / (.035 + .0)) ** 1.1)
            # Folds run from button to button.
        return (x, y, z)
    with at(pos, rot):
        grid(m, n, k, f)
        if button:
            for a, b in pits:
                p = f(a, b)
                lathe(button, [(.001, .006), (.008, .004), (.011, 0)], (p[0], p[1], p[2] + .001), (90, 0, 0), 12)


def picture(m, w, h, pos=(0, 0, 0)):
    """One whole picture, upright, facing +Z."""
    with at(pos):
        p = slot(m)
        n = len(p['v'])
        p['v'] += [(stack[-1] @ Vector(c))[:] for c in ((-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0))]
        p['f'].append([n, n + 1, n + 2, n + 3])
        p['u'] += [(0, 0), (1, 0), (1, 1), (0, 1)]


def text(m, words, font, size, depth, pos=(0, 0, 0), rot=(0, 0, 0)):
    """Raised letters facing +Z, centred."""
    c = bpy.data.curves.new('t', 'FONT')
    c.body, c.size, c.extrude, c.align_x, c.resolution_u = words, size, depth / 2, 'CENTER', 5
    c.font = bpy.data.fonts.load(str(font))
    o = bpy.data.objects.new('t', c)
    bpy.context.scene.collection.objects.link(o)
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    vs, fs = [v.co[:] for v in me.vertices], [list(p.vertices) for p in me.polygons]
    with at(pos, rot): put(m, vs, fs, [(vs[i][0], vs[i][1]) for f in fs for i in f])


def ball(m, r, pos, segs=16, squash=(1, 1, 1)):
    pr = [(max(.0004, r * math.sin(math.pi * i / (segs // 2))), -r * math.cos(math.pi * i / (segs // 2))) for i in range(segs // 2 + 1)]
    lathe(m, pr, pos, segs=segs)


def lamp(kind, pos, color, energy, size=.05, reach=6.0, angle=60, to=None, shadow=True, fog=.5, name='', spec=1.0):
    """A real lamp. ENERGY is the brightness of white paper one metre away."""
    p = stack[-1] @ Vector(pos)
    d = None
    if to is not None: d = ((stack[-1] @ Vector(to)) - p).normalized()[:]
    lamps.append(dict(kind=kind, pos=p[:], color=list(color), energy=energy, size=size, reach=reach, angle=angle, dir=d, shadow=shadow, fog=fog, name=name, spec=spec))


# ---------------------------------------------------------------- into Blender

def image(path, data):
    i = bpy.data.images.load(str(path), check_existing=True)
    i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return i


def blend_mat(name):
    d = mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    link = t.links.new
    b.inputs['Base Color'].default_value = (*d['tint'], 1)
    b.inputs['Roughness'].default_value = min(1, d['rough'])
    b.inputs['Metallic'].default_value = d['metal'] or 0
    if d['tex']:
        uv = t.nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'uv'
        tex = {}
        for k in 'cnm':
            n = tex[k] = t.nodes.new('ShaderNodeTexImage')
            n.image = image(TEX / f"{d['tex']}_{k}.png", k != 'c')
            link(uv.outputs[0], n.inputs[0])
        mul = t.nodes.new('ShaderNodeMix')
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs[0].default_value = 1
        link(tex['c'].outputs[0], mul.inputs[6])
        mul.inputs[7].default_value = (*d['tint'], 1)
        link(mul.outputs[2], b.inputs['Base Color'])
        sep = t.nodes.new('ShaderNodeSeparateColor')
        link(tex['m'].outputs[0], sep.inputs[0])
        r = t.nodes.new('ShaderNodeMath')
        r.operation = 'MULTIPLY'
        r.inputs[1].default_value = d['rough']
        link(sep.outputs[1], r.inputs[0])
        link(r.outputs[0], b.inputs['Roughness'])
        link(sep.outputs[2], b.inputs['Metallic'])
        nm = t.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = 'uv'
        nm.inputs[0].default_value = d['bump']
        link(tex['n'].outputs[0], nm.inputs[1])
        if MODE == 'preview': link(nm.outputs[0], b.inputs['Normal'])
    if d.get('shader') in ('mountain', 'pine', 'seabed'):
        # Only to judge the shapes: light on what faces up, dark on what is steep.
        geo, sep = t.nodes.new('ShaderNodeNewGeometry'), t.nodes.new('ShaderNodeSeparateXYZ')
        ramp = t.nodes.new('ShaderNodeValToRGB')
        lo = dict(mountain=.62, pine=.35, seabed=.3)[d['shader']]
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = lo, lo + .12
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*d['tint'], 1), (*((.8, .84, .9) if d['shader'] != 'seabed' else [c * 1.6 for c in d['tint']]), 1)
        link(geo.outputs['Normal'], sep.inputs[0])
        link(sep.outputs[2], ramp.inputs[0])
        link(ramp.outputs[0], b.inputs['Base Color'])
    if d['glow']:
        e = max(d['glow'])
        b.inputs['Emission Color'].default_value = (*[c / e for c in d['glow']], 1)
        b.inputs['Emission Strength'].default_value = e
    if d['glass']:
        b.inputs['Transmission Weight'].default_value = d['glass']
        b.inputs['Roughness'].default_value = .03
        b.inputs['IOR'].default_value = 1.15
    return m


def up(p):
    """From the game's axes to Blender's, where Z is up."""
    return Vector((p[0], -p[2], p[1]))


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.max_bounces = 10
    s.cycles.sample_clamp_indirect = 6
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    w = bpy.data.worlds.new('w')
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
    obs = []
    for name, slots in things.items():
        me = bpy.data.meshes.new(name)
        v, f, u, which = [], [], [], []
        for i, (m, p) in enumerate(slots.items()):
            f += [[k + len(v) for k in q] for q in p['f']]
            v += p['v']
            u += p['u']
            which += [i] * len(p['f'])
            me.materials.append(bpy.data.materials.get(m) or blend_mat(m))
        me.from_pydata([up(q) for q in v], [], f)
        me.uv_layers.new(name='uv').data.foreach_set('uv', np.array(u, np.float32).ravel())
        me.polygons.foreach_set('material_index', which)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(40))
        me.validate()
        o = bpy.data.objects.new(name, me)
        s.collection.objects.link(o)
        obs.append(o)
    for l in lamps:
        k = 'SPOT' if l['kind'] == 'spot' else 'POINT'
        d = bpy.data.lights.new('lamp', k)
        d.energy = l['energy'] * 4 * math.pi ** 2
        d.color = l['color']
        d.shadow_soft_size = l['size']
        o = bpy.data.objects.new('lamp', d)
        o.location = up(l['pos'])
        if k == 'SPOT':
            d.spot_size = math.radians(l['angle'] * 2)
            d.spot_blend = .5
            o.rotation_euler = up(l['dir']).to_track_quat('-Z', 'Y').to_euler()
        s.collection.objects.link(o)
    return obs


def view(eye, target, fov, path, spp=48, res=(1600, 900), exposure=0.0):
    s = bpy.context.scene
    c = bpy.data.cameras.new('c')
    c.sensor_fit = 'VERTICAL'
    c.angle = math.radians(fov)
    o = bpy.data.objects.new('c', c)
    o.location = up(eye)
    o.rotation_euler = (up(target) - up(eye)).to_track_quat('-Z', 'Y').to_euler()
    s.collection.objects.link(o)
    s.camera = o
    s.render.resolution_x, s.render.resolution_y = res
    s.cycles.samples = spp
    s.cycles.use_denoising = True
    s.view_settings.view_transform = 'AgX'
    s.view_settings.exposure = exposure
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def finish(name, views, exposure=0.0, world=None):
    """WORLD(node_tree) may set up a sky."""
    OUT.mkdir(parents=True, exist_ok=True)
    obs = build()
    for s in scatter if MODE == 'preview' else []:
        o = bpy.data.objects[s['object']]
        for x, y, z, yaw, size in s['places']:
            c = bpy.data.objects.new('s', o.data)
            c.location, c.rotation_euler, c.scale = up((x, y, z)), (0, 0, math.radians(yaw)), (size,) * 3
            bpy.context.scene.collection.objects.link(c)
        o.hide_render = True
    s = bpy.context.scene
    if world: world(s.world.node_tree)
    print(name, len(obs), 'objects', sum(len(o.data.polygons) for o in obs), 'faces', flush=True)
    if MODE == 'preview':
        fine = len(sys.argv) > 5
        for i, v in enumerate(views):
            if len(sys.argv) > 4 and str(i) not in sys.argv[4]: continue
            view(*v, OUT / f'{name}_{i}.png', 96 if fine else 24, (1600, 900) if fine else (960, 540), exposure)
            print('view', i, flush=True)
        return
    # One FBX with every object in place, and a list of what it is made of.
    for o in s.objects: o.select_set(o.type == 'MESH')
    bpy.ops.preferences.addon_enable(module='io_scene_fbx')
    bpy.ops.export_scene.fbx(filepath=str(OUT / f'{name}.fbx'), use_selection=True, object_types={'MESH'}, use_tspace=False, mesh_smooth_type='OFF',
                             use_mesh_modifiers=False, path_mode='STRIP', embed_textures=False, bake_anim=False)
    used = {m for t in things.values() for m in t}
    (OUT / f'{name}.json').write_text(json.dumps(dict(
        materials={k: v for k, v in mats.items() if k in used}, lamps=lamps, exposure=exposure,
        objects={k: list(v) for k, v in things.items()}, scatter=scatter, **extra,
        views=[dict(eye=e, target=t, fov=f) for e, t, f in views]), indent=1))
