"""فحص حركة فيديو Blender قبل صرف أي رصيد. يعمل على المعالج العادي، بلا ذكاء اصطناعي.

python3 motion_check.py previz.mp4            # التقرير فقط
python3 motion_check.py previz.mp4 --out a.mp4  # مع فيديو معلَّم

يتوقع بلوكينغ رمادياً وشخصيات ملوّنة (أعمدة أو مجسمات)، كل شخصية بلون.
كل القياسات من الصورة وحدها، فهي تقريبية: السرعة نحو الكاميرا أو بعيداً عنها لا تُقاس.
"""
import argparse
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

SIDE = 640               # أطول ضلع عند التحليل
SMALL = 0.14             # ارتفاع الشخصية إلى ارتفاع الصورة: تحتها تخرج تمثالاً
FROZEN_S = 2.5           # ثوانٍ بلا حركة
STILL = 0.08             # أقل من هذا (بطول الجسم) في ثانية كاملة = واقف
RUN_V = 3.5              # أسرع من الجري العادي بكثير
START_V = 1.2            # انطلاق مفاجئ من الوقوف
GROW = 0.02              # تغيّر الحجم في ثانية كاملة
CAM_FAST = 0.8           # عرض صورة في الثانية
CAM_ROLL = 25.0          # درجات في الثانية

RED, YELLOW = "red", "yellow"


@dataclass
class Issue:
    level: str
    start: float
    end: float
    text: str
    fix: str


@dataclass
class Track:
    hue: int
    boxes: dict = field(default_factory=dict)   # frame -> (x, y, w, h)
    speed: dict = field(default_factory=dict)   # frame -> body heights / s

    @property
    def last(self):
        return max(self.boxes)

    @property
    def first(self):
        return min(self.boxes)


COLORS = [(8, "أحمر"), (22, "برتقالي"), (34, "أصفر"), (85, "أخضر"), (100, "سماوي"),
          (130, "أزرق"), (150, "بنفسجي"), (172, "وردي"), (181, "أحمر")]


def color_name(h):
    return next(n for lim, n in COLORS if h < lim)


def read_video(path, max_seconds=60):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("تعذّر فتح الفيديو. أرسله بصيغة MP4.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frames = []
    while len(frames) < max_seconds * fps:
        ok, f = cap.read()
        if not ok:
            break
        s = SIDE / max(f.shape[:2])
        frames.append(cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else f)
    cap.release()
    if len(frames) < 5:
        raise ValueError("الفيديو قصير جداً أو تالف.")
    return frames, fps


def find_hues(frames):
    """ألوان الشخصيات الموجودة في المشهد الرمادي."""
    hist = np.zeros(180)                # أعلى حضور للون في أي إطار، حتى لا تضيع شخصية تظهر في لقطة واحدة
    sat = []
    for f in frames[:: max(1, len(frames) // 90)]:
        hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
        sat.append(np.median(hsv[..., 1]))
        m = (hsv[..., 1] > 100) & (hsv[..., 2] > 45)
        hist = np.maximum(hist, np.bincount(hsv[..., 0][m], minlength=180)[:180] / m.size)
    if np.median(sat) > 70:            # ليس بلوكينغ رمادياً
        return []
    h = np.convolve(np.r_[hist[-6:], hist, hist[:6]], np.ones(7), "same")[6:-6]
    hues, h = [], h.copy()
    while h.max() > 0.0004 and len(hues) < 8:
        p = int(h.argmax())
        hues.append(p)
        for d in range(-12, 13):
            h[(p + d) % 180] = 0
    return hues


def blobs(frame, hue):
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    d = np.abs(hsv[..., 0].astype(int) - hue)
    m = ((np.minimum(d, 180 - d) <= 10) & (hsv[..., 1] > 80) & (hsv[..., 2] > 35)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 5), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    out = [tuple(int(v) for v in st[i][:4]) for i in range(1, n) if st[i][4] >= 25]
    return m, out


def camera(prev, cur, pmask):
    """حركة الكاميرا بين إطارين من الخلفية وحدها. None إن لم تكفِ النقاط."""
    pts = cv2.goodFeaturesToTrack(prev, 300, 0.005, 6, mask=pmask)
    if pts is None or len(pts) < 12:
        return None, 0.0
    nxt, ok, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, winSize=(31, 31), maxLevel=5)
    good = ok.ravel() == 1
    if good.sum() < 8:
        return None, good.mean()
    A, inl = cv2.estimateAffinePartial2D(pts[good], nxt[good], ransacReprojThreshold=2.0)
    if A is None or inl.sum() < 8:
        return None, 0.0
    return A, float(inl.sum()) / len(pts)


def spans(flags, times, min_s, gap=2):
    out, start, last = [], None, None
    for i, f in enumerate(flags):
        if f:
            start = i if start is None else start
            last = i
        elif start is not None and i - last > gap:
            out.append((start, last))
            start = None
    if start is not None:
        out.append((start, last))
    return [(times[a], times[b]) for a, b in out if times[b] - times[a] >= min_s]


def file_issues(path):
    """شروط الفيديو المرجعي في HappyWan (وثائق Alibaba Cloud، ديسمبر 2026)."""
    cap = cv2.VideoCapture(str(path))
    fps, n = cap.get(cv2.CAP_PROP_FPS) or 24, cap.get(cv2.CAP_PROP_FRAME_COUNT)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    sec, mb, out = n / fps, Path(path).stat().st_size / 1e6, []
    if sec > 45.05:
        out.append(f"المدة {sec:.1f} ث، والحد 45. قصّ {sec - 45:.1f} ث")
    if sec < 2:
        out.append(f"المدة {sec:.1f} ث، والحد الأدنى 2")
    if not 23.9 <= fps <= 60.1:
        out.append(f"السرعة {fps:.0f} إطاراً، والمقبول من 24 إلى 60")
    if min(w, h) < 240 or max(w, h) > 4096:
        out.append(f"المقاس {w}×{h}، والمقبول من 240 إلى 4096 لكل ضلع")
    if mb > 200:
        out.append(f"الحجم {mb:.0f} ميغا، والحد 200")
    return out


def analyse(path):
    frames, fps = read_video(path)
    H, W = frames[0].shape[:2]
    n = len(frames)
    t = np.arange(n) / fps
    gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
    hues = find_hues(frames)
    issues, cuts = [], []

    seen = [[blobs(f, h) for h in hues] for f in frames]
    cams, cam_v, cam_r = [None], np.zeros(n), np.zeros(n)
    for i in range(1, n):
        fig = np.zeros((H, W), np.uint8)
        for m, _ in seen[i - 1]:
            fig |= m
        bg = (cv2.dilate(fig, np.ones((13, 13), np.uint8)) == 0).astype(np.uint8) * 255
        A, kept = camera(gray[i - 1], gray[i], bg)
        diff = float(np.mean(cv2.absdiff(gray[i - 1], gray[i])))
        if diff > 18 and kept < 0.35:
            cuts.append(i)
            A = None
        cams.append(A)
        if A is not None:
            c = np.array([W / 2, H / 2])
            cam_v[i] = np.linalg.norm(A[:, :2] @ c + A[:, 2] - c) / W * fps
            cam_r[i] = abs(np.degrees(np.arctan2(A[1, 0], A[0, 0]))) * fps

    # تتبّع الشخصيات
    tracks = []
    for k, hue in enumerate(hues):
        live = []
        for i in range(n):
            if i in cuts:
                live = []
            free = list(seen[i][k][1])
            for tr in sorted(live, key=lambda q: -q.boxes[q.last][3]):
                x, y, w, h = tr.boxes[tr.last]
                if i - tr.last > 3 or not free:
                    continue
                d = [np.hypot(b[0] + b[2] / 2 - x - w / 2, b[1] + b[3] - y - h) / max(h, 12) for b in free]
                j = int(np.argmin(d))
                if d[j] < 0.6:
                    tr.boxes[i] = free.pop(j)
            for b in free:
                if b[3] > 0.03 * H and b[3] > 0.8 * b[2]:
                    tr = Track(hue, {i: b})
                    live.append(tr)
                    tracks.append(tr)

    # قفزات: مسار ينقطع في وسط الصورة ويظهر آخر باللون نفسه بعيداً عنه في الحال
    def inside(b):
        return b[0] > 3 and b[1] > 3 and b[0] + b[2] < W - 3

    # شخصية تظهر كاملة في وسط الصورة دفعة واحدة: قطعة إلى الزاوية نفسها إن لم يبق أحد من الإطار السابق، وإلا فخطأ
    def pops(q):
        if len(q.boxes) < 5 or q.first == 0 or not inside(q.boxes[q.first]):
            return False
        near = [q.boxes[i] for i in sorted(q.boxes)[1:8]]
        return all(q.boxes[q.first][k] > 0.85 * np.median([x[k] for x in near]) for k in (2, 3))

    for q in [q for q in tracks if pops(q)]:
        i = q.first
        if i in cuts or any(o.hue == q.hue and 0 < i - o.last <= 3 for o in tracks):
            continue
        if any(o.first < i <= o.last for o in tracks):
            issues.append(Issue(YELLOW, t[i], t[i], f"الشخصية ذات اللون {color_name(q.hue)} تظهر فجأة من العدم.",
                "أدخلها من طرف الصورة أو من وراء شيء، أو ابدأ بها من أول اللقطة."))
        else:
            cuts.append(i)
    cuts.sort()

    for a in tracks:
        for b in tracks:
            if a is not b and a.hue == b.hue and 0 < b.first - a.last <= 3 and b.first not in cuts \
                    and len(a.boxes) > 4 and len(b.boxes) > 4 and inside(a.boxes[a.last]) and inside(b.boxes[b.first]):
                issues.append(Issue(RED, t[a.last], t[b.first],
                    f"الشخصية ذات اللون {color_name(a.hue)} تقفز من مكان إلى آخر في لحظة واحدة.",
                    "أضف إطارات بين الموضعين، أو أخفِ الانتقال بقطع."))

    tracks = [q for q in tracks if len(q.boxes) >= max(6, 0.3 * fps)]
    for tr in tracks:
        name = f"الشخصية ذات اللون {color_name(tr.hue)}"
        idx = sorted(tr.boxes)
        hs = np.array([tr.boxes[i][3] for i in idx], float)
        size = float(np.median(hs)) / H
        k = max(2, int(round(fps * 0.17)))                 # نافذة قصيرة لتهدئة القياس
        for a in idx:
            b = a + k
            if b not in tr.boxes or any(cams[j] is None for j in range(a + 1, b + 1)):
                continue
            x, y, w, h = tr.boxes[a]
            p = np.array([x + w / 2, y + h], float)
            for j in range(a + 1, b + 1):
                p = cams[j][:, :2] @ p + cams[j][:, 2]
            x2, y2, w2, h2 = tr.boxes[b]
            cut_edge = min(x, x2) <= 2 or max(x + w, x2 + w2) >= W - 2 or max(y + h, y2 + h2) >= H - 2
            if not cut_edge:
                tr.speed[a] = float(np.hypot(x2 + w2 / 2 - p[0], y2 + h2 - p[1]) / max(h, 1) / (k / fps))
        still, f1 = [], int(round(fps))                    # الوقوف يُقاس على ثانية كاملة، فلا يخدعه بكسل واحد
        for a in idx:
            b = a + f1
            if b not in tr.boxes or any(cams[j] is None for j in range(a + 1, b + 1)):
                still.append(False)
                continue
            x, y, w, h = tr.boxes[a]
            p, zoom = np.array([x + w / 2, y + h], float), 1.0
            for j in range(a + 1, b + 1):
                p = cams[j][:, :2] @ p + cams[j][:, 2]
                zoom *= np.hypot(cams[j][0, 0], cams[j][1, 0])
            x2, y2, w2, h2 = tr.boxes[b]
            grow = abs(h2 / max(h * zoom, 1) - 1)          # يكبر أو يصغر: يمشي نحو الكاميرا أو بعيداً عنها
            still.append(np.hypot(x2 + w2 / 2 - p[0], y2 + h2 - p[1]) / max(h, 1) < STILL and grow < GROW)
        frozen = [(a, b + 1.0) for a, b in spans(still, [t[i] for i in idx], FROZEN_S - 1.0)]
        vi = sorted(tr.speed)
        v = np.array([tr.speed[i] for i in vi])
        vt = [t[i] for i in vi]

        if size < SMALL:
            issues.append(Issue(RED, t[idx[0]], t[idx[-1]],
                f"{name} صغيرة أو بعيدة: ارتفاعها {size:.0%} من الصورة. هذه تخرج غالباً كتمثال أو بحركة غريبة.",
                "قرّب الكاميرا أو الشخصية حتى تتجاوز 20% من الصورة، أو احذفها من البلوكينغ واذكرها في البرومبت."))
        for a, b in frozen:
            issues.append(Issue(YELLOW, a, b, f"{name} واقفة بلا أي حركة {b - a:.1f} ثانية.",
                "اكتب لها فعلاً صغيراً في البرومبت (تتنفس، تلتفت، تعدّل ثيابها)، وإلا خرجت جامدة."))
        for a, b in spans(v > RUN_V, vt, 0.12) if len(v) else []:
            issues.append(Issue(RED, a, b, f"{name} أسرع من الجري الطبيعي.",
                "أبطئ حركتها في Blender، أو زد مدة هذا الجزء."))
        g = max(2, int(fps * 0.25))
        for q in range(g, len(v) - g):
            if vi[q + g - 1] - vi[q - g] == 2 * g - 1 and v[q - g:q].max() < 0.1 \
                    and v[q + k - 1 if q + k - 1 < len(v) else -1] > START_V:
                issues.append(Issue(YELLOW, vt[q], vt[min(q + k, len(v) - 1)], f"{name} تنطلق فجأة كالآلة.",
                    "اجعل البداية تدريجية: Bezier بدل Linear، أو 6 إلى 10 إطارات تسارع."))
                break

    for a, b in spans(cam_v > CAM_FAST, t, 0.12):
        issues.append(Issue(RED, a, b, "الكاميرا تتحرك بسرعة كبيرة، والصورة ستخرج ضبابية.",
            "أبطئ الكاميرا إلى النصف تقريباً، أو قصّر المسافة التي تقطعها."))
    for a, b in spans(cam_r > CAM_ROLL, t, 0.12):
        issues.append(Issue(YELLOW, a, b, "الكاميرا تميل حول نفسها بسرعة.", "ثبّت ميلان الكاميرا إن لم يكن مقصوداً."))

    unknown = sum(c is None for i, c in enumerate(cams) if i and i not in cuts) / max(1, n - 1)
    issues.sort(key=lambda q: (q.level != RED, q.start))
    return dict(frames=frames, fps=fps, size=(W, H), duration=n / fps, hues=hues, tracks=tracks, cuts=cuts,
                issues=issues, camera_unknown=unknown, cam_v=cam_v, file=file_issues(path))


def report(r):
    red = [q for q in r["issues"] if q.level == RED]
    yel = [q for q in r["issues"] if q.level == YELLOW]
    if not r["tracks"]:
        head = "## ⚪ لم أجد شخصيات ملوّنة\nالفحص يعرف الشخصيات من لونها. لوّن كل شخصية في Blender بلون قوي مختلف، واترك المكان رمادياً."
        if red or yel:
            head += "\n\nفحصت حركة الكاميرا وحدها."
    elif red:
        head = f"## 🔴 لا ترسله بعد. مشاكل يجب إصلاحها: {len(red)}"
    elif yel:
        head = f"## 🟡 يمكن إرساله. ملاحظات: {len(yel)}"
    else:
        head = "## 🟢 لم أجد مشكلة في الحركة"
    out = [head, f"المدة {r['duration']:.1f} ث · {r['fps']:.0f} إطاراً في الثانية · الشخصيات: {len(r['tracks'])} · القطعات: {len(r['cuts'])}"]
    out.append("✅ الملف مقبول مرجعاً في HappyWan" if not r["file"] else "⚠️ **لا يقبله HappyWan مرجعاً:** " + "، ".join(r["file"]) + ".")
    for q in r["issues"]:
        when = f"{q.start:.1f} ث" if q.end - q.start < 0.15 else f"من {q.start:.1f} إلى {q.end:.1f} ث"
        out.append(f"{'🔴' if q.level == RED else '🟡'} **{when}:** {q.text}<br>**الحل:** {q.fix}")
    if r["camera_unknown"] > 0.3:
        out.append("ℹ️ الخلفية فارغة في أجزاء من الفيديو، فقياس الكاميرا هناك غير مؤكد. أضف خطوطاً أو كتلاً على الأرض.")
    return "\n\n".join(out)


def annotate(r, out):
    W, H = r["size"]
    W2, H2 = W // 2 * 2, H // 2 * 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W2}x{H2}",
                          "-r", f"{r['fps']}", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
                         stdin=subprocess.PIPE)
    for i, f in enumerate(r["frames"]):
        f, now = f.copy(), i / r["fps"]
        for tr in r["tracks"]:
            if i in tr.boxes:
                x, y, w, h = tr.boxes[i]
                bad = [q.level for q in r["issues"] if color_name(tr.hue) in q.text and q.start <= now <= q.end]
                c = (0, 0, 255) if RED in bad else (0, 200, 255) if bad else (80, 220, 80)
                cv2.rectangle(f, (x - 2, y - 2), (x + w + 2, y + h + 2), c, 2)
        if any("الكاميرا" in q.text and q.level == RED and q.start <= now <= q.end for q in r["issues"]):
            cv2.rectangle(f, (0, 0), (W - 1, H - 1), (0, 0, 255), 8)
        cv2.putText(f, f"{now:.1f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3)
        cv2.putText(f, f"{now:.1f}s", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        p.stdin.write(f[:H2, :W2].tobytes())
    p.stdin.close()
    p.wait()
    return str(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = analyse(a.video)
    print(report(res).replace("<br>", "\n   ").replace("**", ""))
    if a.out:
        annotate(res, a.out)
