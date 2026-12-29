"""مقطع Blender من 45 ثانية بخمس لقطات وأخطاء مزروعة: python3 make_long_clip.py OUTDIR [أرقام اللقطات]"""
import os, subprocess, sys
OUT = sys.argv[1]; pick = [int(a) for a in sys.argv[2:]] or [1, 2, 3, 4, 5]
sys.argv = [sys.argv[0], OUT, "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_blender_clips import *          # أدوات المشهد نفسها

if 1 in pick:      # 0-10: مشي عادي والكاميرا تتبع (سليم)
    scene(240); pillar(R, [(1, -6, 0), (240, 6.5, 0)]); cam([(1, -5, -6, 1.6, 0), (240, 5.5, -6, 1.6, 0)]); render("L1")
if 2 in pick:      # 10-19: شخصان يقتربان من الكاميرا (سليم)
    scene(216); pillar(R, [(1, 1, 5), (216, .5, -3)]); pillar(B, [(1, -1.2, 4), (216, -.9, -3)]); cam([(1, 0, -7, 1.6, 0), (216, 0, -8.5, 1.6, 0)]); render("L2")
if 3 in pick:      # 19-27: شخصية بعيدة جداً (خطأ)
    scene(192); pillar(G, [(1, -4, 2), (192, 5, 2)]); cam([(1, 0, -26, 1.6, 0)]); render("L3")
if 4 in pick:      # 27-36: الكاميرا تدور بسرعة عند 31.0-31.8 (خطأ)
    scene(216); pillar(R, [(1, -3, 0), (216, 4, 1)]); cam([(1, 0, -6, 1.6, 0), (96, 0, -6, 1.6, 0), (116, 0, -6, 1.6, 60), (150, 0, -6, 1.6, 60), (216, 0, -6, 1.6, 0)]); render("L4")
if 5 in pick:      # 36-45: وقوف طويل ثم قفزة عند 42.0 (ملاحظة + خطأ)
    scene(216); pillar(B, [(1, -2, 0), (144, -2, 0), (145, 1.5, 0), (216, 2.6, 0)], True); cam([(1, 0, -6, 1.6, 0), (216, .4, -5.6, 1.6, 0)]); render("L5")
