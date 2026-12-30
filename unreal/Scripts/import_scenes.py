"""Runs inside the Unreal editor: turns everything in Art into game assets.

Writes Saved/import_report.json. What has not changed since the last run is
left alone, and one thing going wrong does not stop the rest.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import traceback

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shaderfile import read as read_shader     # noqa: E402

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ART = os.path.join(ROOT, 'Art')
DATA = os.path.join(ROOT, 'Content', 'Data')
SAVED = os.path.join(ROOT, 'Saved')
GAME = '/Game/Scenes'
VERSION = '3'           # raise this to import everything again
MASTER = VERSION + '.2'

lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
report = dict(done=[], failed=[], kept=0)
memory = {}


def step(name, f, *a):
    try:
        out = f(*a)
        report['done'].append(name)
        return out
    except Exception:
        report['failed'].append(dict(what=name, why=traceback.format_exc()[-1500:]))
        unreal.log_error('NOHOUSE failed: %s\n%s' % (name, traceback.format_exc()))


def digest(path):
    with open(path, 'rb') as f: return VERSION + hashlib.sha256(f.read()).hexdigest()


def task(path, folder, name, options=None):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=False, options=options).items():
        if v is not None: t.set_editor_property(k, v)
    # Older engines have no such switch.
    try: t.set_editor_property('async_', False)
    except Exception: pass
    return t


def texture(file):
    name = 'T_' + os.path.splitext(file)[0]
    folder = GAME + '/Textures'
    tools.import_asset_tasks([task(os.path.join(ART, 'Textures', file), folder, name)])
    t = unreal.load_asset(folder + '/' + name)
    if not t: raise RuntimeError('nothing was imported')
    kind = name[-1]
    if kind == 'n':
        t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('srgb', False)
        t.set_editor_property('flip_green_channel', True)      # painted with green up, Unreal wants it down
    elif kind == 'm':
        t.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property('srgb', False)
    if file.startswith(('card_', 'face_')):
        # Read up close: always there in full.
        t.set_editor_property('never_stream', True)
        if file.startswith('face_'): t.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_UI)
    lib.save_loaded_asset(t)


def node(m, kind, x, y, **props):
    e = mel.create_material_expression(m, getattr(unreal, 'MaterialExpression' + kind), x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e


def master(name, glass):
    path = GAME + '/Materials/' + name
    if lib.does_asset_exist(path): lib.delete_asset(path)
    m = tools.create_asset(name, GAME + '/Materials', unreal.Material, unreal.MaterialFactoryNew())
    P, S = unreal.MaterialProperty, unreal.MaterialSamplerType

    def tex(param, what, sampler, y):
        return node(m, 'TextureSampleParameter2D', -900, y, parameter_name=param, texture=unreal.load_asset(GAME + '/Textures/T_blank_' + what), sampler_type=sampler)

    def times(a, out, b, y):
        k = node(m, 'Multiply', -400, y)
        mel.connect_material_expressions(a, out, k, 'A')
        mel.connect_material_expressions(b, '', k, 'B')
        return k

    c = tex('Color', 'c', S.SAMPLERTYPE_COLOR, -400)
    n = tex('Normal', 'n', S.SAMPLERTYPE_NORMAL, 0)
    o = tex('Surface', 'm', S.SAMPLERTYPE_MASKS, 400)
    tint = node(m, 'VectorParameter', -900, -650, parameter_name='Tint', default_value=unreal.LinearColor(1, 1, 1, 1))
    rough = node(m, 'ScalarParameter', -650, 500, parameter_name='Rough', default_value=1.0)
    metal = node(m, 'ScalarParameter', -650, 700, parameter_name='Metal', default_value=1.0)
    glow = node(m, 'VectorParameter', -650, 900, parameter_name='Glow', default_value=unreal.LinearColor(0, 0, 0, 0))
    mel.connect_material_property(times(c, 'RGB', tint, -500), '', P.MP_BASE_COLOR)
    mel.connect_material_property(n, 'RGB', P.MP_NORMAL)
    mel.connect_material_property(times(o, 'G', rough, 450), '', P.MP_ROUGHNESS)
    mel.connect_material_property(times(o, 'B', metal, 650), '', P.MP_METALLIC)
    mel.connect_material_property(glow, '', P.MP_EMISSIVE_COLOR)
    if glass:
        m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        see = node(m, 'ScalarParameter', -650, 1100, parameter_name='Solid', default_value=0.4)
        # Clear from the front, solid at a glancing angle.
        rim, one, most = node(m, 'Fresnel', -650, 1300, exponent=3.0, base_reflect_fraction=0.02), node(m, 'Constant', -650, 1200, r=1.0), node(m, 'LinearInterpolate', -350, 1100)
        half = node(m, 'Multiply', -500, 1300, const_b=0.65)
        for a, b, k in ((rim, half, 'A'), (see, most, 'A'), (one, most, 'B'), (half, most, 'Alpha')):
            if not mel.connect_material_expressions(a, '', b, k): raise RuntimeError('glass: ' + k)
        mel.connect_material_property(most, '', P.MP_OPACITY)
        mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    else:
        mel.connect_material_property(o, 'R', P.MP_AMBIENT_OCCLUSION)
        mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
        mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    # Saved first: a material that did not compile here still compiles in the game.
    lib.save_loaded_asset(m)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)


def material(name, d):
    path = GAME + '/Materials/MI_' + name
    i = unreal.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset('MI_' + name, GAME + '/Materials', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(i, unreal.load_asset(GAME + '/Materials/' + ('M_Glass' if d['glass'] else 'M_Solid')))
    if d['tex']:
        for p, k in (('Color', 'c'), ('Normal', 'n'), ('Surface', 'm')):
            t = unreal.load_asset(GAME + '/Textures/T_%s_%s' % (d['tex'], k))
            if not t: raise RuntimeError('no texture ' + d['tex'] + '_' + k)
            mel.set_material_instance_texture_parameter_value(i, p, t)
    metal = d['metal'] if d['metal'] is not None else (1.0 if d['tex'] else 0.0)
    mel.set_material_instance_vector_parameter_value(i, 'Tint', unreal.LinearColor(*d['tint'], 1))
    mel.set_material_instance_vector_parameter_value(i, 'Glow', unreal.LinearColor(*(d['glow'] or (0, 0, 0)), 1))
    mel.set_material_instance_scalar_parameter_value(i, 'Rough', d['rough'])
    mel.set_material_instance_scalar_parameter_value(i, 'Metal', metal)
    if d['glass']: mel.set_material_instance_scalar_parameter_value(i, 'Solid', 1 - d['glass'])
    mel.update_material_instance(i)
    lib.save_loaded_asset(i)


def own(name, s):
    """The material described by one file in Shaders."""
    path = GAME + '/Materials/M_' + name
    if lib.does_asset_exist(path): lib.delete_asset(path)
    m = tools.create_asset('M_' + name, GAME + '/Materials', unreal.Material, unreal.MaterialFactoryNew())
    P = unreal.MaterialProperty
    m.set_editor_property('blend_mode', dict(opaque=unreal.BlendMode.BLEND_OPAQUE, masked=unreal.BlendMode.BLEND_MASKED, translucent=unreal.BlendMode.BLEND_TRANSLUCENT, additive=unreal.BlendMode.BLEND_ADDITIVE)[s['blend']])
    unlit = s['shading'] == 'unlit'
    if unlit: m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    elif s['blend'] == 'translucent': m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property('two_sided', s['twosided'])
    outs = [n for n, _ in s['out']]
    if 'Normal' in outs: m.set_editor_property('tangent_space_normal', False)
    many = 'instances' in s['usage']
    T, S = unreal.MaterialVectorCoordTransform, unreal.MaterialVectorCoordTransformSource
    here_to, here_from = (T.TRANSFORM_INSTANCE, S.TRANSFORMSOURCE_INSTANCE) if many else (T.TRANSFORM_LOCAL, S.TRANSFORMSOURCE_LOCAL)
    kinds = [unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2, unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT4]
    row = [-1800]
    params = {}

    def add(kind, **k):
        row[0] += 140
        return node(m, kind, -1500, row[0], **k)

    def through(kind, e, **k):
        n = add(kind, **k)
        mel.connect_material_expressions(e, '', n, '')
        return n

    def feed(what, vertex):
        """What to connect, under which names, and how the code gets it into shape."""
        axis = dict(ax=(1, 0, 0), ay=(0, 0, 1), az=(0, 1, 0), ix=(1, 0, 0), iy=(0, 0, 1), iz=(0, 1, 0))
        if what == 'p': return [('p_', add('LocalPosition', included_offsets=unreal.PositionIncludedOffsets.EXCLUDE_OFFSETS), '')], 'float3 p = p_.xzy * 0.01;'
        if what == 'n': return [('n_', through('Transform', add('VertexNormalWS'), transform_source_type=S.TRANSFORMSOURCE_WORLD, transform_type=here_to), '')], 'float3 n = normalize(n_.xzy);'
        if what == 'nw': return [('nw', add('VertexNormalWS'), '')], ''
        if what in axis: return [(what, through('Transform', add('Constant3Vector', constant=unreal.LinearColor(*axis[what], 1)), transform_source_type=here_from, transform_type=T.TRANSFORM_WORLD), '')], ''
        if what == 'c':
            e = add('VertexColor')
            return [('c_', e, ''), ('ca_', e, 'A')], 'float4 c = float4(c_, ca_);'
        if what == 'uv': return [('uv', add('TextureCoordinate'), '')], ''
        if what == 't': return [('t', add('Time'), '')], ''
        if what == 'v': return [('v', add('CameraVectorWS'), '')], ''
        if what == 'depth': return [('depth', add('DepthFade', fade_distance_default=7.0), '')], ''
        if what[0] == 'd':
            k = int(what[1:])
            e = [add('PerInstanceCustomData', data_index=i, const_default_value=0.5) for i in range(k)]
            # Only the vertices know which instance they belong to.
            if not vertex: e = [through('VertexInterpolator', x) for x in e]
            return [('d%d_' % i, x, '') for i, x in enumerate(e)], 'float%s d = %s;' % ('' if k == 1 else k, 'd0_' if k == 1 else 'float%d(%s)' % (k, ', '.join('d%d_' % i for i in range(k))))
        raise ValueError(what)

    def custom(part, vertex):
        wires, shape = [], []
        for what in part['in']:
            w, c = feed(what, vertex)
            wires += w
            if c: shape.append(c)
        for k, v in s['params'].items():
            if not re.search(r'\b%s\b' % k, part['code']): continue
            if k not in params: params[k] = add('ScalarParameter', parameter_name=k, default_value=v[0]) if len(v) == 1 else add('VectorParameter', parameter_name=k, default_value=unreal.LinearColor(*v, 1))
            wires.append((k, params[k], ''))
        if not vertex:
            for k in s['tex']:
                wires.append((k, add('TextureSampleParameter2D', parameter_name=k, texture=unreal.load_asset(GAME + '/Textures/T_blank_c'), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR), 'RGBA'))
        ins = []
        for n, _, _ in wires:
            i = unreal.CustomInput()
            i.set_editor_property('input_name', n)
            ins.append(i)
        e = node(m, 'Custom', -600, 600 if vertex else 0, description=name, output_type=kinds[2], inputs=ins, preamble=s['shared'] + s['before'], code='\n'.join(shape) + '\n' + part['code'])
        if not vertex:
            more = []
            for n, w in s['out']:
                o = unreal.CustomOutput()
                o.set_editor_property('output_name', n)
                o.set_editor_property('output_type', kinds[w - 1])
                more.append(o)
            e.set_editor_property('additional_outputs', more)
        for n, x, out in wires:
            if not mel.connect_material_expressions(x, out, e, n): raise RuntimeError('could not connect ' + n)
        return e

    e = custom(s['main'], False)

    def plug(out, prop):
        if not mel.connect_material_property(e, out, prop): raise RuntimeError('could not connect %s to %s' % (out, prop))

    plug('return' if outs else '', P.MP_EMISSIVE_COLOR if unlit else P.MP_BASE_COLOR)
    where = dict(Normal=P.MP_NORMAL, Rough=P.MP_ROUGHNESS, Metal=P.MP_METALLIC, Spec=P.MP_SPECULAR, AO=P.MP_AMBIENT_OCCLUSION, Glow=P.MP_EMISSIVE_COLOR, Alpha=P.MP_OPACITY_MASK if s['blend'] == 'masked' else P.MP_OPACITY)
    for n in outs: plug(n, where[n])
    if s['vertex']: mel.connect_material_property(custom(s['vertex'], True), '', P.MP_WORLD_POSITION_OFFSET)
    if 'nanite' in s['usage']: mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
    if many: mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    lib.save_loaded_asset(m)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)


def own_instance(name, d):
    path = GAME + '/Materials/MI_' + name
    i = unreal.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset('MI_' + name, GAME + '/Materials', unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    parent = unreal.load_asset(GAME + '/Materials/M_' + d['shader'])
    if not parent: raise RuntimeError('no material M_' + d['shader'])
    mel.set_material_instance_parent(i, parent)
    for k, v in d['params'].items():
        if isinstance(v, (list, tuple)): mel.set_material_instance_vector_parameter_value(i, k, unreal.LinearColor(*v, 1))
        else: mel.set_material_instance_scalar_parameter_value(i, k, v)
    if d['shader'] == 'card': mel.set_material_instance_texture_parameter_value(i, 'Face', unreal.load_asset(GAME + '/Textures/T_card_' + ('back' if name == 'card_back' else 'As')))
    mel.update_material_instance(i)
    lib.save_loaded_asset(i)


def sound(file):
    name, folder = 'S_' + os.path.splitext(file)[0], '/Game/Sounds'
    tools.import_asset_tasks([task(os.path.join(ART, 'Sounds', file), folder, name)])
    a = unreal.load_asset(folder + '/' + name)
    if not a: raise RuntimeError('nothing was imported')
    if name.startswith(('S_music', 'S_room')): a.set_editor_property('looping', True)
    lib.save_loaded_asset(a)


def meshes(scene, objects, colours=False, nanite=()):
    folder = GAME + '/' + scene
    if lib.does_directory_exist(folder): lib.delete_directory(folder)
    ui = unreal.FbxImportUI()
    for k, v in dict(automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, original_import_type=unreal.FBXImportType.FBXIT_STATIC_MESH,
                     import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False).items(): ui.set_editor_property(k, v)
    d = ui.get_editor_property('static_mesh_import_data')
    for k, v in dict(combine_meshes=False, transform_vertex_to_absolute=True, auto_generate_collision=False, generate_lightmap_u_vs=False, build_nanite=False,
                     remove_degenerates=True, convert_scene=True, convert_scene_unit=True,
                     vertex_color_import_option=unreal.VertexColorImportOption.REPLACE if colours else unreal.VertexColorImportOption.IGNORE,
                     normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():
        try: d.set_editor_property(k, v)
        except Exception as e: report['failed'].append(dict(what='import option ' + k, why=str(e)))
    tools.import_asset_tasks([task(os.path.join(ART, scene + '.fbx'), folder, scene, ui)])

    # The importer puts the file's name in front, so go by how a name ends.
    found = {}
    for path in lib.list_assets(folder, recursive=True):
        a = unreal.load_asset(path)
        if not isinstance(a, unreal.StaticMesh): continue
        name = a.get_name()
        key = next((k for k in (name, name[len(scene) + 1:]) if k in objects), None)
        if key: found[key] = a
    for key, a in found.items():
        slots = a.get_editor_property('static_materials')
        for i, s in enumerate(slots):
            slot = str(s.get_editor_property('imported_material_slot_name'))
            if slot not in all_materials: slot = objects[key][min(i, len(objects[key]) - 1)]
            a.set_material(i, unreal.load_asset(GAME + '/Materials/MI_' + slot))
        if key in nanite: step('nanite ' + key, many_triangles, a)
        lib.save_loaded_asset(a)
    lost = [k for k in objects if k not in found]
    if lost: report['failed'].append(dict(what=scene + ' objects', why='%d of %d not found: %s' % (len(lost), len(objects), lost[:20])))
    boxes = {}
    for k in ('floor_001', 'table_001', 'chair_001'):
        if k in found:
            b = found[k].get_bounding_box()
            boxes[k] = [round(v, 1) for p in (b.min, b.max) for v in (p.x, p.y, p.z)]
    report.setdefault('boxes', {}).update(boxes)
    return {k: a.get_path_name() for k, a in found.items()}


def many_triangles(a):
    # The subsystem for this does not exist in a commandlet. Setting the property builds the mesh again.
    n = a.get_editor_property('nanite_settings')
    n.set_editor_property('enabled', True)
    a.set_editor_property('nanite_settings', n)
    if not a.get_editor_property('nanite_settings').get_editor_property('enabled'): raise RuntimeError('did not stay on')


def changed(key, value):
    if memory.get(key) == value:
        report['kept'] += 1
        return False
    return True


all_materials = {}


def main():
    global memory
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX.ToLevel 0')
    store = os.path.join(SAVED, 'imported.json')
    if os.path.exists(store):
        with open(store) as f: memory = json.load(f)
    os.makedirs(DATA, exist_ok=True)
    # What is said, the letters and the like are used as they are.
    shutil.copytree(os.path.join(ART, 'Data'), DATA, dirs_exist_ok=True)
    scenes = {}
    for f in sorted(os.listdir(ART)):
        if f.endswith('.json'):
            with open(os.path.join(ART, f)) as h: scenes[f[:-5]] = json.load(h)
    for s in scenes.values(): all_materials.update(s['materials'])

    def once(key, value, f, *a):
        """Does F only if VALUE is new, and remembers it only if it worked."""
        if not changed(key, value): return
        bad = len(report['failed'])
        out = step(key, f, *a)
        if len(report['failed']) == bad: memory[key] = value
        return out

    for f in sorted(os.listdir(os.path.join(ART, 'Textures'))): once(f, digest(os.path.join(ART, 'Textures', f)), texture, f)
    for name, glass in (('M_Solid', False), ('M_Glass', True)): once(name, MASTER, master, name, glass)
    shaders = os.path.join(ROOT, 'Shaders')
    made = {}
    for f in sorted(os.listdir(shaders)):
        if not f.endswith('.hlsl'): continue
        try: s = read_shader(os.path.join(shaders, f))
        except Exception: report['failed'].append(dict(what=f, why=traceback.format_exc()[-800:])); continue
        made[f[:-5]] = VERSION + json.dumps(s, sort_keys=True)
        once('M_' + f[:-5], made[f[:-5]], own, f[:-5], s)
    # Whenever a master is new, so are its instances.
    for name, d in all_materials.items(): once('MI_' + name, made.get(d.get('shader'), MASTER) + json.dumps(d, sort_keys=True), own_instance if d.get('shader') else material, name, d)
    sounds = os.path.join(ART, 'Sounds')
    for f in sorted(os.listdir(sounds)) if os.path.isdir(sounds) else []: once('sound ' + f, digest(os.path.join(sounds, f)), sound, f)
    for name, s in scenes.items():
        out = os.path.join(DATA, name + '.json')
        assets = once(name, digest(os.path.join(ART, name + '.fbx')), meshes, name, s['objects'], s.get('colours', False), s.get('nanite', ()))
        if assets is None and os.path.exists(out):
            with open(out) as f: assets = json.load(f).get('assets')
        with open(out, 'w') as f: json.dump(dict(s, assets=assets or {}), f)
        report.setdefault('scenes', {})[name] = '%d of %d' % (len(assets or {}), len(s['objects']))
    with open(store, 'w') as f: json.dump(memory, f)


step('everything', main)
report['done'] = len(report['done'])
os.makedirs(SAVED, exist_ok=True)
with open(os.path.join(SAVED, 'import_report.json'), 'w') as f: json.dump(report, f, indent=1)
unreal.log('NOHOUSE import: %d done, %d kept, %d failed' % (report['done'], report['kept'], len(report['failed'])))
