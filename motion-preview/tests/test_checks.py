"""python3 test_checks.py CLIPS_DIR"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import motion_check as mc

WANT = {"good": [], "good_walk_in": [], "good_handheld": [], "bad_far": ["بعيدة", "بعيدة", "واقفة"],
        "bad_cam": ["الكاميرا"], "bad_jump": ["تقفز"], "bad_fast": ["أسرع", "تنطلق فجأة"]}
LONG = Path(sys.argv[2]) if len(sys.argv) > 2 else None      # test_45s.mp4 من make_long_clip.py
if LONG:
    r = mc.analyse(LONG)
    assert [round(c / r["fps"], 1) for c in r["cuts"]] == [10, 19, 27, 36], r["cuts"]
    got = [(q.level, round(q.start), round(q.end)) for q in r["issues"]]
    want = [("red", 19, 27), ("red", 31, 32), ("red", 42, 42), ("yellow", 36, 42)]
    assert got == want, [(q.level, q.start, q.end, q.text) for q in r["issues"]]
    print("OK 45 s")
for name, want in WANT.items():
    got = [q.text for q in mc.analyse(f"{sys.argv[1]}/{name}.mp4")["issues"]]
    assert len(got) == len(want) and all(w in g for w, g in zip(want, got)), (name, got)
    print("OK", name)
