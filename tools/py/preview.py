"""Quick path-traced look at objects. preview.py out.png "id,id*" ex ey ez tx ty tz fov [samples] [w] [h] [state|clay]"""
import sys, os, math, fnmatch, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, mathutils, bscene, compile as comp, worldio
A = sys.argv[1:]; out, pat = A[0], A[1].split(','); e = list(map(float, A[2:5])); t = list(map(float, A[5:8])); fov = float(A[8]); spp = int(A[9]) if len(A) > 9 else 24; w = int(A[10]) if len(A) > 10 else 960; h = int(A[11]) if len(A) > 11 else 640; st = A[12] if len(A) > 12 else 'clay'
T0 = time.time(); obs = [o for d in worldio.districts() for o in worldio.read(d)['objects'] if any(fnmatch.fnmatch(o['id'], p) for p in pat)]; g = comp.join([comp.build_object(o) for o in obs]); print(len(obs), 'objects', len(g['F']), 'tris', round(time.time() - T0, 1), 's', flush=True)
s = bscene.reset(); state = bscene.light_state('blue-hour' if st == 'clay' else st); col, emi = bscene.vertex_shading(g, state)
if st == 'clay': emi *= .02; state['sky'] = dict(state['sky'], lux=3.2, tint=[1, 1, 1], zenith_tint=None, saturation=.3, glow=None)
bscene.mesh('city', g['P'], g['F'], g['N'], col, emi, mat=bscene.material()); bscene.world(state)
c = bpy.data.cameras.new('c'); c.lens_unit = 'FOV'; c.angle = math.radians(fov); co = bpy.data.objects.new('c', c); s.collection.objects.link(co); co.location = e; co.rotation_euler = (mathutils.Vector(t) - mathutils.Vector(e)).to_track_quat('-Z', 'Y').to_euler(); s.camera = co
s.render.resolution_x, s.render.resolution_y = w, h; s.cycles.samples = spp; s.cycles.use_denoising = True; s.view_settings.view_transform = 'AgX'; s.view_settings.exposure = 0.0 if st == 'clay' else -state['exposure']['ev'] + .5; s.render.filepath = out; bpy.ops.render.render(write_still=True); print(round(time.time() - T0, 1), 's')
