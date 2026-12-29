"""python3 test_checks.py CLIPS_DIR"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import motion_check as mc

WANT = {"good": [], "good_walk_in": [], "good_handheld": [], "bad_far": ["بعيدة", "بعيدة", "واقفة"],
        "bad_cam": ["الكاميرا"], "bad_jump": ["تقفز"], "bad_fast": ["أسرع", "تنطلق فجأة"]}
for name, want in WANT.items():
    got = [q.text for q in mc.analyse(f"{sys.argv[1]}/{name}.mp4")["issues"]]
    assert len(got) == len(want) and all(w in g for w, g in zip(want, got)), (name, got)
    print("OK", name)
