"""Blender scene set-up shared by the light baker and the preview renders."""
import bpy, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import worldio
from world import CITY, WORLD, surfaces, load, to_linear
from PIL import Image
_avg = {}
def average_albedo():
    """linear mean colour of each surface, used for light bouncing"""
    if _avg: return _avg
    # Measured once for each texture and committed with the build: every computer must get the same numbers, or finished light would count as out of date. A sheet of shop signs keeps its first average, whatever is painted on it later.
    p = os.path.join(CITY, 'build/albedo.json'); c = json.load(open(p)) if os.path.exists(p) else {}; known = len(c)
    for i, (k, s) in enumerate(surfaces().items()):
        t = s['texture']
        if t not in c:
            f = os.path.join(CITY, 'source/textures', t, 'color.jpg') if ':' not in t else os.path.join(CITY, 'build/cache/sheets', t.split(':')[1] + '_color.png')
            if os.path.exists(f): a = np.asarray(Image.open(f).convert('RGB').resize((64, 64), Image.BOX), float) / 255; c[t] = np.mean(np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4), axis=(0, 1)).tolist()
            else: c[t] = [.3, .3, .3]
        _avg[k] = [1, 1, 1] if s.get('paint') else [min(.85, v * s.get('brightness', 1)) for v in c[t]]
    if len(c) > known: json.dump(c, open(p + '.new', 'w'), indent=0); os.replace(p + '.new', p)
    return _avg
def light_state(name): return json.load(open(os.path.join(WORLD, 'lighting', name + '.json')))
def panes(g): w = np.array([bool(s.get('window')) for s in surfaces().values()]); return w[g['M']]
def vertex_shading(g, state):
    """linear albedo and emitted light (cd/m2) for every vertex"""
    S = list(surfaces().items()); av = average_albedo(); T = np.where(g['T'] <= .04045, g['T'] / 12.92, ((g['T'] + .055) / 1.055) ** 2.4); base = np.array([av[k] for k, _ in S])[g['M']]
    col = np.clip(base * T, .015, .86); wet = state.get('wetness', 0); ground = np.array([bool(s.get('ground')) for _, s in S])[g['M']]; col[ground] *= 1 - .45 * wet
    emi = np.zeros_like(col); win = np.zeros(len(col), bool)
    for i, (k, s) in enumerate(S):
        m = g['M'] == i
        if not m.any() or not s.get('glow'): continue
        L = state['glow'].get(s['glow'], 0)
        if s.get('window'):
# every window shines in the colour of the room behind it, and as many of them as the picture shows lit (rooms.json)
            rooms = list(load('materials/rooms.json')['rooms'].values()); k = np.clip(np.round(g['T'][m][:, 1] * 255).astype(int), 0, len(rooms) - 1); w = np.array([r['light'] for r in rooms])[k] * .83; some = np.array([min(1, r['lit'] * state.get('office_lit', .4)) for r in rooms])[k]
            lit = g['T'][m][:, 0]; emi[m] = (np.where(lit > .75, 1.0, np.where(lit > .25, some, 0)) * L)[:, None] * w; col[m] = .03; win |= m
        elif s.get('atlas'): emi[m] = np.array(av[k]) * L * g['S'][m][:, None]
        else: emi[m] = T[m] * L * g['S'][m][:, None]; col[m] = .5
    return col, emi
def reset(threads=0):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'
    c.max_bounces = 6; c.diffuse_bounces = 5; c.glossy_bounces = 2; c.transmission_bounces = 2; c.transparent_max_bounces = 8; c.caustics_reflective = c.caustics_refractive = False; c.use_light_tree = True; c.sample_clamp_indirect = 0; c.sample_clamp_direct = 0; c.use_adaptive_sampling = False
    if threads: s.render.threads_mode = 'FIXED'; s.render.threads = threads
    return s
GLOWS = [4.0 ** k for k in range(-2, 9)]
def material():
    """'city' for surfaces that do not shine and one 'glow' material for each range of brightness. Cycles cannot see how bright a vertex attribute is;
    with one material for everything it aims its light rays at every wall in the city instead of at the lamps, and the result is noise."""
    for i, g in enumerate(GLOWS): _material(f'glow{i}', g); _material(f'pane{i}', g)      # glow: lamps, whose direct light comes from lamps.py; pane: lit windows
    return _material('city', 0)
def _material(name, glow):
    """colour and emission come from vertex attributes. 'Tilt' picks the normal used while baking."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear()
    out = n.new('ShaderNodeOutputMaterial'); col = n.new('ShaderNodeAttribute'); col.attribute_name = 'col'; emi = n.new('ShaderNodeAttribute'); emi.attribute_name = 'emi'
    d = n.new('ShaderNodeBsdfDiffuse'); d.name = 'diffuse'; e = n.new('ShaderNodeEmission'); e.inputs['Strength'].default_value = glow; a = n.new('ShaderNodeAddShader'); l.new(col.outputs['Color'], d.inputs['Color']); k = n.new('ShaderNodeVectorMath'); k.operation = 'SCALE'; k.inputs['Scale'].default_value = 1 / (glow or 1); l.new(emi.outputs['Color'], k.inputs[0])
    if name.startswith('glow'): lp = n.new('ShaderNodeLightPath'); far = n.new('ShaderNodeMath'); far.operation = 'GREATER_THAN'; far.inputs[1].default_value = 1.5; l.new(lp.outputs['Ray Depth'], far.inputs[0]); sc_ = n.new('ShaderNodeMath'); sc_.operation = 'DIVIDE'; sc_.inputs[1].default_value = glow; l.new(far.outputs[0], sc_.inputs[0]); l.new(sc_.outputs[0], k.inputs['Scale'])
    l.new(k.outputs[0], e.inputs['Color']); l.new(d.outputs[0], a.inputs[0])
    # light sources and windows only shine outwards
    g = n.new('ShaderNodeNewGeometry'); mx = n.new('ShaderNodeMixShader'); blk = n.new('ShaderNodeBsdfDiffuse'); blk.inputs['Color'].default_value = (.05, .05, .05, 1); glow and l.new(e.outputs[0], a.inputs[1]); l.new(g.outputs['Backfacing'], mx.inputs[0]); l.new(a.outputs[0], mx.inputs[1]); l.new(blk.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], out.inputs['Surface'])
    # baking basis: T, B, N built from the normal alone, exactly as in city/runtime (see axes() in kit/mesh.py)
    def vm(op, a, b=None, v=None):
        q = n.new('ShaderNodeVectorMath'); q.operation = op; l.new(a, q.inputs[0])
        if b is not None: l.new(b, q.inputs[1])
        if v is not None: q.inputs[1].default_value = v
        return q.outputs[0]
    def sc(vec, name, val): q = n.new('ShaderNodeVectorMath'); q.operation = 'SCALE'; l.new(vec, q.inputs[0]); w = n.new('ShaderNodeValue'); w.name = name; w.outputs[0].default_value = val; l.new(w.outputs[0], q.inputs['Scale']); return q.outputs[0]
    N = g.outputs['Normal']; sp = n.new('ShaderNodeSeparateXYZ'); l.new(N, sp.inputs[0]); ab = n.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; l.new(sp.outputs[2], ab.inputs[0]); gt = n.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = .92; l.new(ab.outputs[0], gt.inputs[0])
    up = n.new('ShaderNodeCombineXYZ'); inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1; l.new(gt.outputs[0], inv.inputs[1]); l.new(gt.outputs[0], up.inputs[1]); l.new(inv.outputs[0], up.inputs[2])
    T = vm('NORMALIZE', vm('CROSS_PRODUCT', up.outputs[0], N)); B = vm('CROSS_PRODUCT', N, T); l.new(vm('ADD', vm('ADD', sc(T, 'ta', 0), sc(B, 'tb', 0)), sc(N, 'tn', 1)), d.inputs['Normal'])
    return m
def bake_into(m, im): n = m.node_tree.nodes; t = n.new('ShaderNodeTexImage'); t.image = im; n.active = t; t.select = True
def tilt(a, b, c):
    for m in bpy.data.materials:
        if m.name == 'city' or m.name[:4] in ('glow', 'pane'):
            for k, v in (('ta', a), ('tb', b), ('tn', c)): m.node_tree.nodes[k].outputs[0].default_value = v
def leaf_material():
    m = bpy.data.materials.get('leaf') or bpy.data.materials.new('leaf'); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; n.clear(); out = n.new('ShaderNodeOutputMaterial'); col = n.new('ShaderNodeAttribute'); col.attribute_name = 'col'
    d = n.new('ShaderNodeBsdfDiffuse'); t = n.new('ShaderNodeBsdfTranslucent'); a = n.new('ShaderNodeMixShader'); a.inputs[0].default_value = .4; l.new(col.outputs['Color'], d.inputs['Color']); l.new(col.outputs['Color'], t.inputs['Color']); l.new(d.outputs[0], a.inputs[1]); l.new(t.outputs[0], a.inputs[2]); l.new(a.outputs[0], out.inputs['Surface']); return m
def mesh(name, P, F, N=None, col=None, emi=None, uv=None, mat=None, pane=None):
    me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel()); nf = len(F); me.loops.add(nf * 3); me.loops.foreach_set('vertex_index', np.asarray(F, np.int32).ravel()); me.polygons.add(nf); me.polygons.foreach_set('loop_start', np.arange(nf, dtype=np.int32) * 3)
    me.polygons.foreach_set('use_smooth', np.ones(nf, bool))
    if uv is not None: u = me.uv_layers.new(name='light'); u.data.foreach_set('uv', np.asarray(uv, np.float32)[np.asarray(F).ravel()].ravel())
    for k, v in (('col', col), ('emi', emi)):
        if v is not None: a = me.attributes.new(k, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.hstack([v, np.ones((len(v), 1))]).astype(np.float32).ravel())
    me.update(calc_edges=True)
    if N is not None: me.attributes.new('custom_normal', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.asarray(N, np.float32).ravel()); me.update()       # normals_split_custom_set_from_vertices crashes on some road meshes
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    if emi is not None and mat and mat.name == 'city':
        for t in ('glow', 'pane'):
            for i in range(len(GLOWS)): me.materials.append(bpy.data.materials[f'{t}{i}'])
        e = np.asarray(emi).max(1)[np.asarray(F)].max(1); k = np.clip(np.round(np.log(np.maximum(e, 1e-6)) / np.log(4)) + 2, 0, len(GLOWS) - 1).astype(np.int32); me.polygons.foreach_set('material_index', np.where(e > .01, k + 1 + (0 if pane is None else len(GLOWS) * np.asarray(pane)[np.asarray(F)[:, 0]]), 0).astype(np.int32)); me.update()
    return ob
def set_colours(ob, col, emi):
    for k, v in (('col', col), ('emi', emi)): ob.data.attributes[k].data.foreach_set('color', np.hstack([v, np.ones((len(v), 1))]).astype(np.float32).ravel())
def world(state):
    """photographed sky, turned and graded, plus an optional sun"""
    s = state['sky']; w = bpy.data.worlds.get('sky') or bpy.data.worlds.new('sky'); bpy.context.scene.world = w; w.use_nodes = True; n, l = w.node_tree.nodes, w.node_tree.links; n.clear(); out = n.new('ShaderNodeOutputWorld')
    p = sky_image(state); im = bpy.data.images.load(p, check_existing=False); t = n.new('ShaderNodeTexEnvironment'); t.image = im; im.colorspace_settings.name = 'Non-Color'; bg = n.new('ShaderNodeBackground'); l.new(t.outputs['Color'], bg.inputs['Color']); l.new(bg.outputs[0], out.inputs['Surface']); bg.inputs['Strength'].default_value = 1; w.cycles.sampling_method = 'AUTOMATIC'
    sun = state.get('sun')
    if sun: 
        L = bpy.data.lights.new('sun', 'SUN'); L.energy = sun['lux'] ; L.color = to_linear(sun['colour_rgb']) if 'colour_rgb' in sun else (1, .8, .55); L.angle = math.radians(sun.get('size', 1.2)); o = bpy.data.objects.new('sun', L); bpy.context.scene.collection.objects.link(o); az, el = math.radians(sun['azimuth']), math.radians(sun['elevation'])
        import mathutils; d = mathutils.Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), -math.sin(el))); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
def sky_image(state):
    import sky; return sky.prepare(state)
