"""«عيشة قنديشة» in 3D for Blender 4.2+ / 5.x (EEVEE).

Runs in the background, next to anim.json (made by blender/bake.py from silhouette/kandicha.py):
    blender -b --factory-startup --python kandicha_3d.py -- blend  OUTDIR
    blender -b --factory-startup --python kandicha_3d.py -- stills OUTDIR 3 12 22.6     (times in seconds)
    blender -b --factory-startup --python kandicha_3d.py -- anim   OUTDIR [percent]
It builds the moonlit valley (river, reeds, palms, dead tree, douar, mountains, moon, mist), the hooded man with
his lantern and Aicha Kandicha (white haik, flowing hair, goat legs under the hem), animates every frame from
anim.json, saves aicha_kandicha_3d.blend and renders stills or a silent MP4 (captions and sound are added
afterwards, like the other versions).
"""
import bmesh
import bpy
import json
import math
import os
import random
import sys
import time

import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MODE = argv[0] if argv else 'blend'
OUT = argv[1] if len(argv) > 1 else os.path.dirname(os.path.abspath(__file__))
HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, 'anim.json'), encoding='utf-8'))
FR, FPS = D['frames'], D['fps']
NF = len(FR)
K, G0 = 0.006, 900.0
CAM_Y, CAM_Z, TILT, F_PX = -12.0, 0.94, math.radians(5.71), 2000.0
TAU = 2 * math.pi
LOGF = open(os.path.join(OUT, 'log_%s.txt' % MODE), 'w', encoding='utf-8')
T0 = time.time()


def log(*a):
    s = '[%6.1fs] ' % (time.time() - T0) + ' '.join(str(x) for x in a)
    print(s)
    LOGF.write(s + '\n')
    LOGF.flush()


def X(px):
    return (px - 1000.0) * K


def Zc(py):
    return (G0 - py) * K


REF = Vector((X(960.0), CAM_Y, CAM_Z))


def ray(u, v):
    d = Vector((u - 960.0, F_PX, 540.0 - v))
    c, s = math.cos(TILT), math.sin(TILT)
    return Vector((d.x, d.y * c - d.z * s, d.y * s + d.z * c)).normalized()


def unproject(u, v, y_world):
    d = ray(u, v)
    return REF + d * ((y_world - REF.y) / d.y)


# ------------------------------------------------------------------ scene, helpers
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
SC.name = 'Aicha Kandicha'
SC.render.fps = FPS
SC.frame_start, SC.frame_end = 1, NF
SC.render.resolution_x, SC.render.resolution_y = 1920, 1080
COLL = SC.collection
try:
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
except Exception as e:
    log('interp pref', e)


def set_interp(kind):
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = kind
    except Exception:
        pass


def material(name, col, rough=0.8, metal=0.0, emit=None, estr=0.0, alpha=False, sheen=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*col, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for nm in ('Specular IOR Level', 'Specular'):
        if nm in p.inputs:
            p.inputs[nm].default_value = spec
            break
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1.0)
        p.inputs['Emission Strength'].default_value = estr
    if sheen and 'Sheen Weight' in p.inputs:
        p.inputs['Sheen Weight'].default_value = sheen
    if alpha:
        for attr, val in (('surface_render_method', 'DITHERED'), ('blend_method', 'HASHED')):
            try:
                setattr(m, attr, val)
                break
            except Exception:
                pass
        for attr in ('use_transparent_shadow',):
            try:
                setattr(m, attr, True)
            except Exception:
                pass
    m.diffuse_color = (*col, 1.0)
    return m


def bsdf(m):
    return m.node_tree.nodes.get('Principled BSDF')


def new_obj(name, bm, mat=None, parent=None, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth and len(me.polygons):
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    if mat:
        me.materials.append(mat)
    if parent:
        ob.parent = parent
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    COLL.objects.link(ob)
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


def lathe(name, prof, seg=28, sy=1.0, mat=None, parent=None, ox=0.0, cap_top=True):
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new((ox + r * math.cos(TAU * k / seg), r * sy * math.sin(TAU * k / seg), z)) for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap_top:
        c = bm.verts.new((ox, 0, prof[-1][1] + 0.01))
        for k in range(seg):
            bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], c))
    return new_obj(name, bm, mat, parent)


def sphere(name, r, loc=(0, 0, 0), scale=(1, 1, 1), mat=None, parent=None, seg=24, rings=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0] + loc[0], v.co.y * scale[1] + loc[1], v.co.z * scale[2] + loc[2]))
    return new_obj(name, bm, mat, parent)


def cone(name, r0, r1, length, loc=(0, 0, 0), direction=(0, 0, -1), mat=None, parent=None, seg=12, cap=True):
    """Truncated cone from loc along direction (r0 at loc, r1 at the far end)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=length)
    d = Vector(direction).normalized()
    rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    for v in bm.verts:
        p = Vector((v.co.x, v.co.y, v.co.z + length / 2))
        v.co = rot @ p + Vector(loc)
    return new_obj(name, bm, mat, parent)


def box(name, size, loc=(0, 0, 0), mat=None, parent=None, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0] + loc[0], v.co.y * size[1] + loc[1], v.co.z * size[2] + loc[2]))
    return new_obj(name, bm, mat, parent, smooth)


def skin(name, pts, radii, edges=None, mat=None, parent=None, sub=1):
    bm = bmesh.new()
    lay = bm.verts.layers.skin.verify()
    vs = [bm.verts.new(p) for p in pts]
    bm.verts.ensure_lookup_table()
    for v, r in zip(vs, radii):
        v[lay].radius = (r, r)
    vs[0][lay].use_root = True
    for a, b in (edges or [(i, i + 1) for i in range(len(pts) - 1)]):
        bm.edges.new((vs[a], vs[b]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    ob.modifiers.new('Skin', 'SKIN')
    if sub:
        m = ob.modifiers.new('Smooth', 'SUBSURF')
        m.levels = m.render_levels = sub
    if mat:
        me.materials.append(mat)
    if parent:
        ob.parent = parent
    return ob


def rdp(vals, tol):
    v = np.asarray(vals, np.float64)
    keep = {0, len(v) - 1}
    stack = [(0, len(v) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        idx = np.arange(a + 1, b)
        lin = v[a] + (v[b] - v[a]) * (idx - a) / (b - a)
        err = np.abs(v[a + 1:b] - lin)
        j = int(err.argmax())
        if err[j] > tol:
            m = a + 1 + j
            keep.add(m)
            stack += [(a, m), (m, b)]
    return sorted(keep)


def animate(owner, prop, vals, tol=1e-3, index=-1):
    for i in rdp(vals, tol):
        if index >= 0:
            getattr(owner, prop)[index] = vals[i]
        else:
            setattr(owner, prop, vals[i])
        owner.keyframe_insert(prop, index=index, frame=i + 1)


def animate_socket(sock, vals, tol=1e-3):
    for i in rdp(vals, tol):
        sock.default_value = vals[i]
        sock.keyframe_insert('default_value', frame=i + 1)


def animate_hide(ob, hidden):
    set_interp('CONSTANT')
    last = None
    for i, h in enumerate(hidden):
        if h != last:
            ob.hide_render = h
            ob.keyframe_insert('hide_render', frame=i + 1)
            ob.hide_viewport = False
            last = h
    set_interp('LINEAR')


RED = [f['red'] for f in FR]


def mix_rgba(tree):
    """A colour Mix node and its (factor, A, B, result) sockets, found by type (indices moved between versions)."""
    m = tree.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    ins = [x for x in m.inputs if x.enabled or True]
    fac = next(x for x in m.inputs if x.name == 'Factor' and x.type == 'VALUE')
    a = next(x for x in m.inputs if x.name == 'A' and x.type == 'RGBA')
    b = next(x for x in m.inputs if x.name == 'B' and x.type == 'RGBA')
    out = next(x for x in m.outputs if x.type == 'RGBA')
    return m, fac, a, b, out


def descends(o, root):
    while o is not None:
        if o == root:
            return True
        o = o.parent
    return False


# ------------------------------------------------------------------ world: night sky turning blood red, stars, haze
log('world')
W = bpy.data.worlds.new('Night')
SC.world = W
try:
    W.use_nodes = True
except Exception:
    pass
nt = W.node_tree
nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
nt.links.new(tc.outputs['Generated'], sep.inputs[0])
mr = nt.nodes.new('ShaderNodeMapRange')
mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -0.02, 0.55
nt.links.new(sep.outputs['Z'], mr.inputs['Value'])


def ramp(stops):
    r = nt.nodes.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        e = el.new(p)
        e.color = (*c, 1)
    nt.links.new(mr.outputs['Result'], r.inputs['Fac'])
    return r


rn = ramp([(0.0, (0.060, 0.115, 0.150)), (0.25, (0.018, 0.035, 0.070)), (1.0, (0.002, 0.004, 0.016))])
rr_ = ramp([(0.0, (0.55, 0.06, 0.03)), (0.3, (0.16, 0.012, 0.012)), (1.0, (0.02, 0.0, 0.004))])
mix, mfac, ma, mb, mout = mix_rgba(nt)
nt.links.new(rn.outputs['Color'], ma)
nt.links.new(rr_.outputs['Color'], mb)
bg = nt.nodes.new('ShaderNodeBackground')
nt.links.new(mout, bg.inputs['Color'])
bg.inputs['Strength'].default_value = 1.0
vor = nt.nodes.new('ShaderNodeTexVoronoi')
vor.inputs['Scale'].default_value = 260.0
nt.links.new(tc.outputs['Generated'], vor.inputs['Vector'])
lt = nt.nodes.new('ShaderNodeMath')
lt.operation = 'LESS_THAN'
lt.inputs[1].default_value = 0.035
nt.links.new(vor.outputs['Distance'], lt.inputs[0])
up = nt.nodes.new('ShaderNodeMath')
up.operation = 'MULTIPLY'
nt.links.new(lt.outputs[0], up.inputs[0])
gt = nt.nodes.new('ShaderNodeMath')
gt.operation = 'GREATER_THAN'
gt.inputs[1].default_value = 0.08
nt.links.new(sep.outputs['Z'], gt.inputs[0])
nt.links.new(gt.outputs[0], up.inputs[1])
st = nt.nodes.new('ShaderNodeBackground')
st.inputs['Color'].default_value = (0.9, 0.92, 1.0, 1)
nt.links.new(up.outputs[0], st.inputs['Strength'])
add = nt.nodes.new('ShaderNodeAddShader')
nt.links.new(bg.outputs[0], add.inputs[0])
nt.links.new(st.outputs[0], add.inputs[1])
wo = nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(add.outputs[0], wo.inputs['Surface'])
animate_socket(mfac, RED)

# ------------------------------------------------------------------ moon and moonlight
log('moon')
mx, my, mrad = D['moon']
mdir = ray(mx, my)
mpos = REF + mdir * 2000.0
moon_m = material('Moon', (0, 0, 0), emit=(1.0, 0.96, 0.84), estr=1.6)
mtree = moon_m.node_tree
p = bsdf(moon_m)
nz = mtree.nodes.new('ShaderNodeTexNoise')
nz.inputs['Scale'].default_value = 3.0
cr = mtree.nodes.new('ShaderNodeValToRGB')
cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = 0.45, 0.62
cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (0.55, 0.52, 0.46, 1), (1, 1, 1, 1)
mtree.links.new(nz.outputs['Fac'], cr.inputs['Fac'])
mmix, mmfac, mma, mmb, mmout = mix_rgba(mtree)
mma.default_value = (1.0, 0.95, 0.82, 1)
mmb.default_value = (1.0, 0.22, 0.12, 1)
mul, mufac, mua, mub, muout = mix_rgba(mtree)
mul.blend_type = 'MULTIPLY'
mufac.default_value = 1.0
mtree.links.new(mmout, mua)
mtree.links.new(cr.outputs['Color'], mub)
mtree.links.new(muout, p.inputs['Emission Color'])
animate_socket(mmfac, RED)
moon = sphere('Moon', 2000.0 * math.tan(mrad / F_PX), loc=mpos, mat=moon_m, seg=48, rings=24)
moon.visible_shadow = False
sun_d = bpy.data.lights.new('Moonlight', 'SUN')
sun_d.energy = 0.9
sun_d.angle = math.radians(1.5)
sun = bpy.data.objects.new('Moonlight', sun_d)
COLL.objects.link(sun)
sun.rotation_euler = (-mdir).to_track_quat('-Z', 'Y').to_euler()
for c in range(3):
    animate(sun_d, 'color', [(0.62, 0.72, 1.0)[c] + ((1.0, 0.32, 0.22)[c] - (0.62, 0.72, 1.0)[c]) * r for r in RED], 1e-3, c)
animate(sun_d, 'energy', [0.9 + 0.6 * r for r in RED], 1e-3)
fill_d = bpy.data.lights.new('FillMoon', 'SUN')
fill_d.energy = 0.22
fill_d.angle = math.radians(8)
fill = bpy.data.objects.new('FillMoon', fill_d)
COLL.objects.link(fill)
fill.rotation_euler = Vector((0.25, 1.0, -0.45)).normalized().to_track_quat('-Z', 'Y').to_euler()
for c in range(3):
    animate(fill_d, 'color', [(0.55, 0.64, 0.95)[c] + ((0.95, 0.30, 0.24)[c] - (0.55, 0.64, 0.95)[c]) * r for r in RED], 1e-3, c)

# ------------------------------------------------------------------ land: near bank, river, far bank, hills, mountains
log('land')
earth = material('Earth', (0.030, 0.026, 0.022), rough=1.0, spec=0.2)
bm = bmesh.new()
nx, ny = 160, 36
xs, ys = np.linspace(-28, 40, nx), np.linspace(-9.0, 1.55, ny)
grid = []
rng = np.random.RandomState(3)
ph = rng.uniform(0, TAU, 6)
for j, y in enumerate(ys):
    row = []
    for i, x in enumerate(xs):
        z = 0.6 * (0.05 * math.sin(x * 1.3 + ph[0]) + 0.04 * math.sin(x * 0.7 + y * 1.1 + ph[1]) + 0.03 * math.sin(y * 2.3 + ph[2]))
        z -= 0.045 * max(0.0, -y - 0.3)
        if y > 1.05:
            z -= (y - 1.05) * 0.45
        row.append(bm.verts.new((x, y, z)))
    grid.append(row)
for j in range(ny - 1):
    for i in range(nx - 1):
        bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
new_obj('NearBank', bm, earth)
water = material('River', (0.006, 0.012, 0.02), rough=0.06, spec=0.8)
wt = water.node_tree
wn = wt.nodes.new('ShaderNodeTexNoise')
wn.inputs['Scale'].default_value = 6.0
wn.inputs['Detail'].default_value = 4.0
wmap = wt.nodes.new('ShaderNodeMapping')
wtc = wt.nodes.new('ShaderNodeTexCoord')
wt.links.new(wtc.outputs['Object'], wmap.inputs['Vector'])
wmap.inputs['Scale'].default_value = (1.0, 4.0, 1.0)
wt.links.new(wmap.outputs['Vector'], wn.inputs['Vector'])
wb = wt.nodes.new('ShaderNodeBump')
wb.inputs['Strength'].default_value = 0.12
wt.links.new(wn.outputs['Fac'], wb.inputs['Height'])
wt.links.new(wb.outputs['Normal'], bsdf(water).inputs['Normal'])
wmap.inputs['Location'].default_value = (0, 0, 0)
wmap.inputs['Location'].keyframe_insert('default_value', frame=1)
wmap.inputs['Location'].default_value = (2.5, 0.6, 0)
wmap.inputs['Location'].keyframe_insert('default_value', frame=NF)
box('River', (90, 12, 0.02), loc=(6, 7.0, -0.14), mat=water)
farb = material('FarBank', (0.012, 0.016, 0.018), rough=1.0, spec=0.2)
box('FarBank', (90, 6, 0.3), loc=(6, 15.0, -0.05), mat=farb)


def ridge_mesh(name, pts2d, depth, back, mat, below=6.0):
    """A hill line unprojected from 2D ridge points to world depth y, extruded backwards."""
    bm = bmesh.new()
    top = [unproject(x, y, depth) for x, y in pts2d]
    row0 = [bm.verts.new((p.x, depth - 2.0, p.z - below)) for p in top]
    row1 = [bm.verts.new((p.x, depth, p.z)) for p in top]
    row2 = [bm.verts.new((p.x, depth + back, p.z * 0.85)) for p in top]
    for a, b in ((row0, row1), (row1, row2)):
        for i in range(len(top) - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return new_obj(name, bm, mat)


hill_m = material('Hills', (0.010, 0.016, 0.022), rough=1.0, spec=0.1)
ridge_mesh('MidHills', D['mid'], 28.0, 10.0, hill_m, below=4.0)
mount_m = material('Mountains', (0.0, 0.0, 0.0), rough=1.0, emit=(0.030, 0.050, 0.075), estr=1.0, spec=0.0)
mmix2, m2fac, m2a, m2b, m2out = mix_rgba(mount_m.node_tree)
m2a.default_value = (0.030, 0.050, 0.075, 1)
m2b.default_value = (0.11, 0.015, 0.02, 1)
mount_m.node_tree.links.new(m2out, bsdf(mount_m).inputs['Emission Color'])
animate_socket(m2fac, RED)
ridge_mesh('Mountains', D['far'], 520.0, 200.0, mount_m, below=80.0)

# ------------------------------------------------------------------ douar on the far slope
log('village')
adobe = material('Adobe', (0.05, 0.045, 0.04), rough=1.0, spec=0.1)
win_m = material('Window', (0, 0, 0), emit=(1.0, 0.62, 0.25), estr=6.0)
def ridge_y(x):
    return D['mid'][min(range(len(D['mid'])), key=lambda k: abs(D['mid'][k][0] - x))][1]


for x, w, h in D['houses']:
    ground = unproject(x + w / 2.0, ridge_y(x + w / 2.0) + 6, 130.0)
    scale = 130.0 + 12.0
    ww, hh = w / F_PX * scale, h / F_PX * scale
    box('House', (ww, ww * 0.9, hh + 12), loc=(ground.x, 130.0, ground.z + (hh - 12) / 2), mat=adobe)
for k, (x, w, h) in enumerate(D['houses'][1::2]):
    g = unproject(x + w * 0.35 + 2.5, ridge_y(x) + 6 - h * 0.62 + 3, 129.0)
    box('WindowLight', (0.45, 0.1, 0.45), loc=(g.x, 129.0, g.z), mat=win_m)
mxm, mw, mh = D['minaret']
g = unproject(mxm + mw / 2.0, ridge_y(mxm) + 6, 130.0)
s_ = 142.0 / F_PX
box('Minaret', (mw * s_, mw * s_, mh * s_ + 12), loc=(g.x, 130.0, g.z + (mh * s_ - 12) / 2), mat=adobe)
box('MinaretTop', (mw * s_ * 1.3, mw * s_ * 1.3, 0.8), loc=(g.x, 130.0, g.z + mh * s_ + 0.3), mat=adobe)

# ------------------------------------------------------------------ palms on the dunes
log('palms')
trunk_m = material('PalmTrunk', (0.035, 0.028, 0.022), rough=1.0, spec=0.1)
frond_m = material('PalmFrond', (0.010, 0.030, 0.018), rough=0.9, spec=0.2)
for (x, h, lean, seed) in D['palms']:
    near = [q for q in D['mid'] if abs(q[0] - x) < 30]
    yb = (near[0][1] if near else 700) + 8
    depth = 26.0
    base = unproject(x, yb, depth)
    top2 = unproject(x + lean * h, yb - h, depth)
    H = top2.z - base.z
    r = random.Random(seed)
    pts = []
    for k in range(9):
        u = k / 8
        pts.append((base.x + (top2.x - base.x) * u ** 1.6, depth, base.z + H * u))
    skin('PalmTrunk', pts, [0.20 - 0.08 * k / 8 for k in range(9)], mat=trunk_m)
    top = Vector(pts[-1])
    bm = bmesh.new()
    for j in range(13):
        phi = j * TAU / 13 + r.uniform(-0.15, 0.15)
        L = H * r.uniform(0.33, 0.45)
        prev = None
        rib = []
        for k in range(12):
            u = k / 11
            rr = L * u
            hz = L * (0.45 * u - 1.25 * u * u) * r.uniform(0.9, 1.1)
            rib.append(top + Vector((math.cos(phi) * rr, math.sin(phi) * rr * 0.8, hz)))
        for k in range(1, 11):
            a, b = rib[k], rib[k + 1]
            tdir = (b - a).normalized()
            side = Vector((-math.sin(phi), math.cos(phi) * 0.8, 0)).normalized()
            ll = L * 0.36 * (1 - k / 13) + 0.06
            for sgn in (-1, 1):
                tip = a + (side * sgn * 0.8 + tdir * 0.4 + Vector((0, 0, -0.55))).normalized() * ll
                v1, v2, v3 = bm.verts.new(a), bm.verts.new(a + tdir * 0.06), bm.verts.new(tip)
                bm.faces.new((v1, v2, v3))
        for k in range(11):
            a, b = rib[k], rib[k + 1]
            n = Vector((-math.sin(phi), math.cos(phi), 0)) * 0.025
            bm.faces.new((bm.verts.new(a - n), bm.verts.new(b - n), bm.verts.new(b + n), bm.verts.new(a + n)))
    new_obj('PalmCrown', bm, frond_m, smooth=False)

# ------------------------------------------------------------------ reeds
log('reeds')
reed_m = material('Reed', (0.022, 0.026, 0.016), rough=0.9, spec=0.2)
cat_m = material('Cattail', (0.035, 0.02, 0.01), rough=1.0, spec=0.1)


rng = random.Random(21)
RB, HB = bmesh.new(), bmesh.new()


def plant(x, y, h):
    """One reed (thin tapered stalk, sometimes a cattail) added to the shared reed meshes."""
    rx, ry, rz = rng.uniform(-0.18, 0.18), rng.uniform(-0.25, 0.25), rng.uniform(0, TAU)
    from mathutils import Euler, Matrix
    M = Matrix.Translation((x, y, -0.02)) @ Euler((rx, ry, rz)).to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, h, 1))
    tmp = bmesh.new()
    bmesh.ops.create_cone(tmp, cap_ends=False, segments=5, radius1=0.010, radius2=0.002, depth=1.0)
    for v in tmp.verts:
        v.co.z += 0.5
    bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
    me = bpy.data.meshes.new('tmp')
    tmp.to_mesh(me)
    tmp.free()
    RB.from_mesh(me)
    if rng.random() < 0.3:
        tmp = bmesh.new()
        bmesh.ops.create_uvsphere(tmp, u_segments=8, v_segments=6, radius=0.02)
        for v in tmp.verts:
            v.co = Vector((v.co.x, v.co.y, v.co.z * 3.2 + 0.86))
        bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        tmp.to_mesh(me)
        tmp.free()
        HB.from_mesh(me)
    bpy.data.meshes.remove(me)


for _ in range(260):
    plant(rng.uniform(-14, 22), rng.uniform(0.55, 1.45), rng.uniform(0.35, 1.05))
for _ in range(120):
    plant(rng.uniform(-30, 45), rng.uniform(12.2, 13.5), rng.uniform(0.6, 1.4))
for _ in range(40):
    side = rng.choice([-1, 1])
    plant(rng.uniform(-6, 6) + side * rng.uniform(0, 3), rng.uniform(-4.2, -3.2), rng.uniform(0.5, 1.2))
new_obj('Reeds', RB, reed_m, smooth=False)
new_obj('Cattails', HB, cat_m)

# ------------------------------------------------------------------ the dead tree
log('tree')
bark = material('Bark', (0.025, 0.018, 0.014), rough=0.95, spec=0.2)
vid, pts, rad, edges = {}, [], [], []
TREE_X = X(D['tree'][0][0])


def vkey(x, y):
    return (round(x, 1), round(y, 1))


def vadd(x, y, w):
    k = vkey(x, y)
    if k not in vid:
        vid[k] = len(pts)
        depth = 0.9 + 0.35 * math.sin(x * 0.05 + y * 0.03) * min(1.0, abs(y - D['tree'][0][1]) / 200.0)
        pts.append((X(x), depth, Zc(y)))
        rad.append(max(0.008, w * K * 0.5))
    else:
        rad[vid[k]] = max(rad[vid[k]], w * K * 0.5)
    return vid[k]


for (x0, y0, x1, y1, w) in D['tree']:
    a, b = vadd(x0, y0, w), vadd(x1, y1, w * 0.8)
    if a != b:
        edges.append((a, b))
pts[0] = (pts[0][0], pts[0][1], pts[0][2] - 0.08)
rad[0] = rad[0] * 1.6
skin('DeadTree', pts, rad, edges, bark, sub=1)

# ------------------------------------------------------------------ mist: translucent glowing cards, drifting, thinner for the close-up
log('mist')


def mist_card(name, y, z0, height, amax, strength, scale, seed):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        try:
            setattr(m, attr, val)
            break
        except Exception:
            pass
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial')
    tr = t.nodes.new('ShaderNodeBsdfTransparent')
    em = t.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength
    cm, cfac, ca, cb, cout = mix_rgba(t)
    ca.default_value = (0.62, 0.70, 0.86, 1)
    cb.default_value = (0.85, 0.26, 0.20, 1)
    t.links.new(cout, em.inputs['Color'])
    animate_socket(cfac, RED)
    ms = t.nodes.new('ShaderNodeMixShader')
    t.links.new(tr.outputs[0], ms.inputs[1])
    t.links.new(em.outputs[0], ms.inputs[2])
    t.links.new(ms.outputs[0], out.inputs['Surface'])
    tc = t.nodes.new('ShaderNodeTexCoord')
    mp = t.nodes.new('ShaderNodeMapping')
    t.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (scale, scale * 2.0, scale * 2.5)
    nz = t.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Detail'].default_value = 3.0
    try:
        nz.noise_dimensions = '4D'
    except Exception:
        pass
    if 'W' in nz.inputs:
        nz.inputs['W'].default_value = seed
    t.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    nr = t.nodes.new('ShaderNodeMapRange')
    nr.inputs['From Min'].default_value, nr.inputs['From Max'].default_value = 0.36, 0.72
    t.links.new(nz.outputs['Fac'], nr.inputs['Value'])
    sp = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(tc.outputs['Object'], sp.inputs[0])
    gr = t.nodes.new('ShaderNodeMapRange')
    gr.inputs['From Min'].default_value, gr.inputs['From Max'].default_value = z0, z0 + height
    gr.inputs['To Min'].default_value, gr.inputs['To Max'].default_value = 1.0, 0.0
    t.links.new(sp.outputs['Z'], gr.inputs['Value'])
    a1 = t.nodes.new('ShaderNodeMath')
    a1.operation = 'MULTIPLY'
    t.links.new(nr.outputs['Result'], a1.inputs[0])
    t.links.new(gr.outputs['Result'], a1.inputs[1])
    a2 = t.nodes.new('ShaderNodeMath')
    a2.operation = 'MULTIPLY'
    t.links.new(a1.outputs[0], a2.inputs[0])
    t.links.new(a2.outputs[0], ms.inputs['Fac'])
    animate_socket(a2.inputs[1], [amax * (1 - 0.8 * f['rv']) for f in FR], 1e-3)
    mp.inputs['Location'].default_value = (0, 0, 0)
    mp.inputs['Location'].keyframe_insert('default_value', frame=1)
    mp.inputs['Location'].default_value = (-1.5 - seed * 0.3, 0, 0)
    mp.inputs['Location'].keyframe_insert('default_value', frame=NF)
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in ((-34, y, z0), (46, y, z0), (46, y, z0 + height), (-34, y, z0 + height))]
    bm.faces.new(vs)
    ob = new_obj(name, bm, m, smooth=False)
    ob.visible_shadow = False
    return ob


mist_card('MistFront', -1.3, -0.05, 0.75, 0.32, 0.20, 0.35, 1.0)
mist_card('MistNearWater', 1.7, -0.12, 1.1, 0.55, 0.26, 0.30, 2.0)
mist_card('MistRiver', 5.0, -0.12, 1.5, 0.55, 0.28, 0.22, 3.0)
mist_card('MistFarBank', 11.0, -0.1, 2.2, 0.6, 0.30, 0.16, 4.0)
mist_card('HazeDunes', 21.0, -1.5, 7.0, 0.5, 0.22, 0.08, 5.0)

# ------------------------------------------------------------------ the man
log('man')
wool = material('Djellaba', (0.10, 0.055, 0.025), rough=0.95, spec=0.2, sheen=0.3)
wool_dark = material('DjellabaShade', (0.07, 0.04, 0.02), rough=0.95, spec=0.2)
skin_m = material('Skin', (0.30, 0.19, 0.13), rough=0.7)
trousers = material('Trousers', (0.03, 0.025, 0.02), rough=0.9, spec=0.2)
man = empty('Man')
torso = empty('Torso', (0, 0, 0.552), man)
HIP = 0.552
legs = []
for k, (hx, hy) in enumerate(((0.018, -0.08), (-0.03, 0.08))):
    piv = empty('Leg%d' % k, (hx, hy, HIP), man)
    cone('LegMesh%d' % k, 0.034, 0.03, 0.50, (0, 0, 0), (0, 0, -1), trousers, piv)
    box('Foot%d' % k, (0.15, 0.075, 0.05), (0.05, 0, -0.52), trousers, piv)
    legs.append(piv)
robe = lathe('Robe', [(0.31, 0.27 - HIP), (0.29, 0.45 - HIP), (0.25, 0.75 - HIP), (0.20, 1.05 - HIP), (0.165, 1.30 - HIP),
                      (0.12, 1.39 - HIP), (0.06, 1.42 - HIP)], seg=32, sy=0.72, mat=wool, parent=torso, ox=-0.01)
robe.shape_key_add(name='Basis')
tk = robe.shape_key_add(name='Trail')
for i, v in enumerate(robe.data.vertices):
    z = v.co.z + HIP
    if z < 0.95:
        tk.data[i].co.x = v.co.x - (0.95 - z) / 0.68 * 0.17
hood = sphere('Hood', 0.165, (-0.03, 0, 1.585 - HIP), (1.08, 0.95, 1.12), wool_dark, torso)
bm = bmesh.new()
bm.from_mesh(hood.data)
kill = [f for f in bm.faces if f.calc_center_median().x > 0.03 and f.calc_center_median().z < 1.665 - HIP]
bmesh.ops.delete(bm, geom=kill, context='FACES')
bm.to_mesh(hood.data)
bm.free()
cone('HoodTip', 0.05, 0.004, 0.10, (-0.15, 0, 1.66 - HIP), (-0.9, 0, 0.35), wool_dark, torso)
sphere('Face', 0.112, (0.035, 0, 1.545 - HIP), (1, 0.92, 1.05), skin_m, torso)
cone('Nose', 0.022, 0.004, 0.05, (0.14, 0, 1.55 - HIP), (1, 0, -0.25), skin_m, torso)
arms = []
for k, yy in enumerate((-0.19, 0.19)):
    piv = empty('Shoulder%d' % k, (0.0, yy, 1.332 - HIP), torso)
    cone('Sleeve%d' % k, 0.062, 0.088, 0.53, (0, 0, 0), (0, 0, -1), wool, piv)
    sphere('Hand%d' % k, 0.042, (0, 0, -0.575), (1, 1, 1), skin_m, piv)
    arms.append(piv)
mxs = [X(f['mx']) for f in FR]
animate(man, 'location', mxs, 4e-4, 0)
animate(man, 'location', [-f['bob'] * K for f in FR], 2e-4, 2)
animate(man, 'rotation_euler', [0.0 if f['fac'] > 0 else math.pi for f in FR], 1e-3, 2)
animate(torso, 'rotation_euler', [f['lean'] for f in FR], 5e-4, 1)
for k, piv in enumerate(legs):
    th = [f['la'] * math.sin(f['phi'] + k * math.pi) for f in FR]
    animate(piv, 'rotation_euler', [-v for v in th], 1e-3, 1)
    animate(piv, 'location', [HIP + f['lift'] * K * max(0.0, math.cos(f['phi'] + k * math.pi)) for f in FR], 2e-4, 2)
animate(arms[0], 'rotation_euler', [-f['af'] for f in FR], 1e-3, 1)
animate(arms[1], 'rotation_euler', [-f['ab'] for f in FR], 1e-3, 1)
animate(tk, 'value', [min(1.0, f['trail'] / 26.0) for f in FR], 2e-3)

# ------------------------------------------------------------------ the lantern
log('lantern')
iron = material('Iron', (0.02, 0.017, 0.014), rough=0.45, metal=0.7)
glass = material('LanternGlass', (0.9, 0.6, 0.3), rough=0.3, emit=(1.0, 0.58, 0.24), estr=10.0)
lant = empty('Lantern')
for sx in (-1, 1):
    for sy in (-1, 1):
        box('Bar', (0.008, 0.008, 0.11), (sx * 0.042, sy * 0.042, 0), iron, lant)
box('Top', (0.1, 0.1, 0.014), (0, 0, 0.06), iron, lant)
box('Bottom', (0.1, 0.1, 0.016), (0, 0, -0.062), iron, lant)
cone('Cap', 0.07, 0.01, 0.05, (0, 0, 0.066), (0, 0, 1), iron, lant, seg=4)
cone('Handle', 0.004, 0.004, 0.09, (0, 0, 0.1), (0, 0, 1), iron, lant, seg=6)
box('Glass', (0.074, 0.074, 0.1), (0, 0, 0), glass, lant)
for ob in [o for o in bpy.data.objects if o.parent == lant]:
    ob.visible_shadow = False
pl_d = bpy.data.lights.new('LanternLight', 'POINT')
pl_d.color = (1.0, 0.6, 0.28)
pl_d.shadow_soft_size = 0.03
try:
    pl_d.use_shadow = True
except Exception:
    pass
pl = bpy.data.objects.new('LanternLight', pl_d)
COLL.objects.link(pl)
pl.parent = lant
animate(lant, 'location', [X(f['lx']) for f in FR], 3e-4, 0)
animate(lant, 'location', [-0.24 if f['lh'] else -0.24 for f in FR], 1e-3, 1)
animate(lant, 'location', [Zc(f['ly']) for f in FR], 3e-4, 2)
animate(lant, 'rotation_euler', [f['lr'] for f in FR], 1e-3, 1)
animate(pl_d, 'energy', [25.0 * f['lf'] for f in FR], 0.05)
animate_socket(bsdf(glass).inputs['Emission Strength'], [12.0 * f['lf'] for f in FR], 0.05)

# ------------------------------------------------------------------ Aicha Kandicha
log('woman')
WX = X(D['woman_x'])
haik = material('Haik', (0.80, 0.78, 0.74), rough=0.85, sheen=0.5, alpha=True)
wskin = material('HerSkin', (0.55, 0.38, 0.28), rough=0.6, alpha=True)
hair_m = material('Hair', (0.008, 0.007, 0.008), rough=0.35, alpha=True, spec=0.6)
fur = material('GoatFur', (0.16, 0.10, 0.06), rough=1.0, alpha=True, spec=0.2)
hoof = material('Hoof', (0.01, 0.009, 0.008), rough=0.3, alpha=True)
eye_m = material('RedEyes', (0.2, 0.0, 0.0), emit=(1.0, 0.08, 0.03), estr=0.0, alpha=True)
woman = empty('Woman', (WX, 0.35, 0))
woman.rotation_euler = (0, 0, math.pi)
dress = lathe('Haik', [(0.40, 0.0), (0.37, 0.22), (0.31, 0.58), (0.23, 0.98), (0.165, 1.28), (0.12, 1.40), (0.06, 1.45)],
              seg=40, sy=0.78, mat=haik, parent=woman, cap_top=True)
dmod = dress.modifiers.new('Folds', 'DISPLACE')
tex = bpy.data.textures.new('Folds', 'CLOUDS')
tex.noise_scale = 0.12
dmod.texture = tex
dmod.strength = 0.03
dress.shape_key_add(name='Basis')
lk = dress.shape_key_add(name='Lift')
for i, v in enumerate(dress.data.vertices):
    z = v.co.z
    if z < 0.78:
        ang = math.atan2(v.co.y / 0.78, v.co.x)
        f = 0.44 + 0.56 * (0.5 + 0.5 * math.cos(ang))
        w = ((0.78 - z) / 0.78) ** 1.15
        lk.data[i].co.z = z + 0.52 * f * w
        lk.data[i].co.x = v.co.x * (1 + 0.12 * w)
        lk.data[i].co.y = v.co.y * (1 + 0.12 * w)
for k, ox in enumerate((-0.096, 0.048)):
    yy = 0.07 if k == 0 else -0.07
    leg_pts = [(ox, yy, 0.75), (ox + 0.10, yy, 0.50), (ox - 0.09, yy, 0.29), (ox + 0.045, yy, 0.09), (ox + 0.05, yy, 0.035)]
    skin('GoatLeg%d' % k, leg_pts, [0.065, 0.05, 0.042, 0.028, 0.03], mat=fur, parent=woman)
    box('Hoof%d' % k, (0.095, 0.065, 0.055), (ox + 0.07, yy, 0.027), hoof, woman, smooth=False)
neck = empty('Neck', (0.0, 0, 1.42), woman)
cone('NeckMesh', 0.042, 0.038, 0.12, (0.005, 0, -0.02), (0, 0, 1), wskin, neck)
sphere('Head', 0.108, (0.012, 0, 0.165), (1.0, 0.9, 1.08), wskin, neck)
cone('HerNose', 0.02, 0.003, 0.04, (0.11, 0, 0.165), (1, 0, -0.3), wskin, neck)
cap = sphere('HairCap', 0.116, (0.0, 0, 0.175), (1.02, 0.95, 1.08), hair_m, neck)
bm = bmesh.new()
bm.from_mesh(cap.data)
kill = [f for f in bm.faces if f.calc_center_median().x > 0.035 and f.calc_center_median().z < 0.25]
bmesh.ops.delete(bm, geom=kill, context='FACES')
bm.to_mesh(cap.data)
bm.free()
for k in range(7):
    L = 0.95 + 0.05 * k
    bm = bmesh.new()
    lay = bm.verts.layers.deform.verify()
    n = 30
    z0 = 0.24 - k * 0.022
    y0 = -0.05 + k * 0.016
    prev = None
    for i in range(n + 1):
        u = i / n
        x = -0.07 - u * L
        z = z0 - u * (0.10 + 0.03 * k)
        w = 0.055 * (1 - 0.8 * u)
        a, b = bm.verts.new((x, y0, z - w / 2)), bm.verts.new((x, y0, z + w / 2))
        a[lay][0] = b[lay][0] = u ** 1.3
        if prev:
            bm.faces.new((prev[0], a, b, prev[1]))
        prev = (a, b)
    hob = new_obj('Hair%d' % k, bm, hair_m, neck)
    hob.vertex_groups.new(name='flow')
    wv = hob.modifiers.new('Wind', 'WAVE')
    wv.use_x, wv.use_y = True, False
    wv.height, wv.width, wv.narrowness, wv.speed = 0.05, 0.42, 1.2, -0.012 - 0.002 * k
    wv.start_position_x = 0.0
    wv.time_offset = -k * 6
    wv.vertex_group = 'flow'
    wv.use_normal = False
for k, yy in enumerate((-0.035, 0.035)):
    sphere('Eye%d' % k, 0.013, (0.098, yy, 0.18), (1, 1, 1), eye_m, neck, seg=10, rings=6)
sh = empty('HerShoulder', (0.05, 0.15, 1.36), woman)
upper = empty('UpperArm', (0, 0, 0), sh)
upper.rotation_euler = (0, -0.85, 0)
cone('UpperArmMesh', 0.045, 0.034, 0.30, (0, 0, 0), (0, 0, -1), haik, upper)
elbow = empty('Elbow', (0, 0, -0.30), upper)
fore = empty('Forearm', (0, 0, 0), elbow)
cone('ForearmMesh', 0.026, 0.022, 0.26, (0, 0, 0), (0, 0, 1), wskin, fore)
sphere('HerHand', 0.03, (0, 0, 0.28), (1, 0.7, 1.2), wskin, fore)
animate(fore, 'rotation_euler', [f['bk'] + 0.85 for f in FR], 2e-3, 1)
alpha = [f['wa'] for f in FR]
for m in (haik, wskin, hair_m, fur, hoof):
    animate_socket(bsdf(m).inputs['Alpha'], alpha, 2e-3)
animate_socket(bsdf(eye_m).inputs['Alpha'], [a if f['we'] > 0 else 0.0 for a, f in zip(alpha, FR)], 2e-3)
animate_socket(bsdf(eye_m).inputs['Emission Strength'], [60.0 * f['we'] for f in FR], 0.1)
animate(lk, 'value', [f['wl'] for f in FR], 1e-3)
animate(woman, 'scale', [f['wst'] for f in FR], 1e-3, 2)
jit = []
rj = random.Random(5)
for i, f in enumerate(FR):
    jit.append(WX + (rj.uniform(-5, 5) * K if f['wj'] else 0.0))
animate(woman, 'location', jit, 1e-4, 0)
snap = []
for i in range(NF):
    t = i / FPS
    snap.append(0.0 if t < 23.38 else math.radians(85) * min(1.0, (t - 23.38) / 0.08) + math.radians(8) * math.exp(-(t - 23.38) * 9) * math.sin((t - 23.38) * 40))
animate(neck, 'rotation_euler', snap, 1e-3, 2)
for ob in [o for o in bpy.data.objects if o.type == 'MESH' and descends(o, woman)]:
    animate_hide(ob, [a < 0.01 for a in alpha])

# embers when she vanishes
ember_m = material('Ember', (0.2, 0.02, 0.0), emit=(1.0, 0.28, 0.06), estr=40.0)
ember = sphere('EmberProto', 0.012, (0, -50, -50), (1, 1, 1), ember_m, seg=8, rings=5)
ember.hide_render = False
emitter = sphere('EmberSource', 0.25, (WX, 0.35, 1.0), (1, 0.8, 2.6), None, seg=12, rings=8)
ps = emitter.modifiers.new('Embers', 'PARTICLE_SYSTEM').particle_system
pset = ps.settings
f0 = int(24.45 * FPS) + 1
pset.count, pset.frame_start, pset.frame_end, pset.lifetime = 420, f0, f0 + 8, 45
pset.emit_from = 'VOLUME'
pset.normal_factor = 0.0
pset.object_align_factor = (0, 0, 0.9)
pset.factor_random = 1.2
pset.effector_weights.gravity = -0.25
pset.render_type = 'OBJECT'
pset.instance_object = ember
pset.particle_size = 1.0
pset.size_random = 0.6
emitter.show_instancer_for_render = False

# backlight behind her legs at the reveal
bl_d = bpy.data.lights.new('RevealLight', 'AREA')
bl_d.size = 1.6
bl_d.color = (1.0, 0.36, 0.2)
bl = bpy.data.objects.new('RevealLight', bl_d)
COLL.objects.link(bl)
bl.location = (WX + 0.1, 2.2, 0.45)
bl.rotation_euler = (math.radians(-90), 0, 0)
animate(bl_d, 'energy', [160.0 * f['rv'] for f in FR], 0.5)

# ------------------------------------------------------------------ camera: the same moves as the 2D film
log('camera')
cam_d = bpy.data.cameras.new('Camera')
cam_d.sensor_fit = 'HORIZONTAL'
cam_d.sensor_width = 36.0
cam_d.clip_start, cam_d.clip_end = 0.1, 6000.0
cam = bpy.data.objects.new('Camera', cam_d)
COLL.objects.link(cam)
SC.camera = cam
cam.location = (0, CAM_Y, CAM_Z)
cam.rotation_euler = (math.radians(90) + TILT, 0, 0)
F0 = F_PX / 1920.0 * 36.0
animate(cam, 'location', [X(f['cx']) for f in FR], 2e-4, 0)
animate(cam_d, 'lens', [F0 * f['cz'] for f in FR], 0.02)
animate(cam_d, 'shift_y', [-f['cz'] * (f['cy'] - 540.0) / 1920.0 for f in FR], 2e-4)

# ------------------------------------------------------------------ render settings
log('render settings')
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
    try:
        SC.render.engine = eng
        break
    except Exception:
        pass
ee = SC.eevee
for attr, val in (('taa_render_samples', 8), ('use_raytracing', False), ('ray_tracing_method', 'SCREEN'),
                  ('volumetric_tile_size', '8'), ('volumetric_samples', 48), ('volumetric_start', 0.5), ('volumetric_end', 70.0),
                  ('use_volumetric_shadows', False), ('use_shadows', True), ('shadow_ray_count', 1), ('shadow_step_count', 4),
                  ('use_gtao', True), ('gtao_distance', 0.6), ('use_bloom', False)):
    try:
        setattr(ee, attr, val)
    except Exception as e:
        log('eevee setting skipped', attr, type(e).__name__)
try:
    SC.view_settings.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'AgX - Punchy', 'Medium High Contrast'):
        try:
            SC.view_settings.look = look
            break
        except Exception:
            pass
except Exception as e:
    log('colour management', e)
SC.view_settings.exposure = 1.0
SC.render.use_motion_blur = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'aicha_kandicha_3d.blend'))
log('saved blend', len(bpy.data.objects), 'objects')


def render_still(t, path, pct=50):
    SC.render.resolution_percentage = pct
    SC.frame_set(min(NF, int(round(t * FPS)) + 1))
    SC.render.image_settings.file_format = 'JPEG'
    SC.render.image_settings.quality = 90
    SC.render.filepath = path
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    log('still', t, 'took %.1fs' % (time.time() - t1))


if MODE == 'stills':
    pct = 50
    for v in argv[2:]:
        if v.startswith('pct='):
            pct = int(v[4:])
    for v in argv[2:]:
        if not v.startswith('pct='):
            render_still(float(v), os.path.join(OUT, 'still_%05.1f.jpg' % float(v)), pct)
elif MODE == 'anim':
    res = argv[2] if len(argv) > 2 else '1920x1080'
    SC.render.resolution_x, SC.render.resolution_y = [int(v) for v in res.split('x')]
    SC.render.resolution_percentage = 100
    if len(argv) > 4:
        SC.frame_start, SC.frame_end = int(argv[3]), int(argv[4])
    ims = SC.render.image_settings
    try:
        ims.media_type = 'VIDEO'
    except Exception:
        pass
    ims.file_format = 'FFMPEG'
    ff = SC.render.ffmpeg
    ff.format = 'MPEG4'
    ff.codec = 'H264'
    for attr, val in (('constant_rate_factor', 'HIGH'), ('ffmpeg_preset', 'GOOD'), ('gopsize', 15), ('audio_codec', 'NONE')):
        try:
            setattr(ff, attr, val)
        except Exception as e:
            log('ffmpeg setting skipped', attr, e)
    SC.render.filepath = os.path.join(OUT, 'render_3d_')
    t1 = time.time()
    bpy.ops.render.render(animation=True)
    log('animation done in %.1f min' % ((time.time() - t1) / 60))
log('done')
