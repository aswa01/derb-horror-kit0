"""مقاطع اختبار حقيقية من Blender (pip install bpy): python3 make_blender_clips.py OUTDIR"""
import math, os, subprocess, sys
import bpy

OUT = sys.argv[1]; FPS = 24
os.makedirs(OUT, exist_ok=True)

def mat(name, rgb):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = .9
    return m

def scene(n):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"; s.cycles.samples = 4; s.cycles.use_denoising = False; s.cycles.max_bounces = 2
    s.render.resolution_x, s.render.resolution_y = 480, 270; s.render.fps = FPS
    s.frame_start, s.frame_end = 1, n
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.5, .5, .5, 1)
    s.view_settings.view_transform = "Standard"
    bpy.ops.object.light_add(type="SUN", rotation=(.7, .3, .4)); bpy.context.object.data.energy = 2.5
    g = [mat(f"g{i}", (v, v, v)) for i, v in enumerate((.25, .4, .6))]
    bpy.ops.mesh.primitive_plane_add(size=80); bpy.context.object.data.materials.append(g[1])
    for i in range(26):                     # جدران وكتل
        x = -26 + i * 2.1
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 7 + (i % 3), 1.5 + (i % 4) * .4))
        o = bpy.context.object; o.scale = (1.5, 1, 3 + (i % 4) * .8); o.data.materials.append(g[i % 3])
        bpy.ops.mesh.primitive_plane_add(size=.5, location=(x, (i % 7) - 3, .01)); bpy.context.object.data.materials.append(g[(i + 1) % 3])
    return s

def pillar(rgb, keys, linear=False):
    bpy.ops.mesh.primitive_cylinder_add(radius=.25, depth=1.75, location=(0, 0, .875))
    o = bpy.context.object; o.data.materials.append(mat("p", rgb))
    for f, x, y in keys:
        o.location = (x, y, .875); o.keyframe_insert("location", frame=f)
    if linear: interp(o, "LINEAR")
    return o

def interp(o, kind):
    act = o.animation_data.action
    cs = act.fcurves if hasattr(act, "fcurves") else [c for l in act.layers for st in l.strips for b in st.channelbags for c in b.fcurves]
    for c in cs:
        for k in c.keyframe_points: k.interpolation = kind

def cam(keys, lens=35):
    d = bpy.data.cameras.new("c"); d.lens = lens; o = bpy.data.objects.new("c", d)
    bpy.context.collection.objects.link(o); bpy.context.scene.camera = o
    for f, x, y, z, yaw in keys:
        o.location = (x, y, z); o.rotation_euler = (math.radians(88), 0, math.radians(yaw))
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)

def render(name):
    s = bpy.context.scene; d = f"{OUT}/{name}_f"; os.makedirs(d, exist_ok=True)
    s.render.image_settings.file_format = "PNG"; s.render.filepath = d + "/"
    bpy.ops.render.render(animation=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-r", str(FPS), "-i", d + "/%04d.png", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", f"{OUT}/{name}.mp4"], check=True)

R, B, G = (.8, .02, .02), (.02, .08, .8), (.02, .6, .05)
which = sys.argv[2:] or ["good", "good_walk_in", "good_handheld", "bad_far", "bad_cam", "bad_jump", "bad_fast"]
if "good" in which:         # مشي عادي 1.3 م/ث، كاميرا بطيئة تتبع
    scene(96); pillar(R, [(1, -2.5, 0), (96, 2.7, 0)]); cam([(1, -1.5, -6, 1.6, 0), (96, 1.5, -6, 1.6, 0)]); render("good")
if "bad_far" in which:      # شخصيتان بعيدتان، واحدة جامدة
    scene(96); pillar(R, [(1, -2, 0), (96, 3, 0)]); pillar(B, [(1, 4, 4.5)]); cam([(1, 0, -26, 1.6, 0)]); render("bad_far")
if "bad_cam" in which:      # كاميرا تدور 100 درجة في ثانية
    scene(72); pillar(G, [(1, 0, 0)]); cam([(1, 0, -6, 1.6, 0), (24, 0, -6, 1.6, 0), (44, 0, -6, 1.6, 60), (72, 0, -6, 1.6, 60)]); render("bad_cam")
if "bad_jump" in which:     # قفزة في إطار واحد
    scene(72); pillar(R, [(1, -2.5, 0), (36, -1, 0), (37, 1.6, 0), (72, 2.6, 0)], True); cam([(1, 0, -6, 1.6, 0)]); render("bad_jump")
if "bad_fast" in which:     # وقوف ثم انطلاق فوري بسرعة 9 م/ث
    scene(60); pillar(B, [(1, -3, 0), (30, -3, 0), (45, 2.6, 0), (60, 2.6, 0)], True); cam([(1, 0, -7, 1.6, 0)]); render("bad_fast")
if "good_walk_in" in which: # يمشي نحو الكاميرا، والكاميرا تتراجع
    scene(96); pillar(R, [(1, .3, 3), (96, .1, -2)]); pillar(B, [(1, -2, 1), (96, -1, -1.5)]); cam([(1, 0, -6, 1.6, 0), (96, 0, -7.5, 1.6, 0)]); render("good_walk_in")
if "good_handheld" in which: # كاميرا محمولة تهتز قليلاً
    scene(72); pillar(G, [(1, -1.5, 0), (72, 1.8, 1)])
    cam([(1 + 6 * i, .05 * math.sin(i * 2.1), -5 + .04 * i, 1.6 + .03 * math.cos(i * 1.7), 1.0 * math.sin(i * 1.3)) for i in range(13)]); render("good_handheld")
