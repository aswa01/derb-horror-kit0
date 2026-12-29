"""معاينة مجانية بالذكاء الاصطناعي: يحوّل فيديو Blender إلى أشخاص يتحركون، قبل صرف رصيد Seedance.

يعمل على GPU مجاني في Google Colab بنموذج Wan 2.1 VACE 1.3B المفتوح (Apache 2.0).
مرحلتان حتى يتسع لذاكرة T4: قارئ النص أولاً ثم يُحذف، وبعده نموذج الفيديو.
"""
import gc
import subprocess
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import torch
from PIL import Image

MODEL = "Wan-AI/Wan2.1-VACE-1.3B-diffusers"
DEPTH = "depth-anything/Depth-Anything-V2-Small-hf"
FPS = 16                                   # سرعة النموذج الأصلية

STYLES = {
    "أشخاص حقيقيون": "Photorealistic live-action film footage of real people, natural skin, cinematic light. ",
    "شخصيات ألعاب": "High-end video game cinematic, realistic game characters, Unreal Engine render. ",
    "ثلاثي الأبعاد كرتوني": "Stylized 3D animated film, cartoon characters with soft shading. ",
}
MOTION = (" Everyone moves like a real human: weight shifts from foot to foot, arms swing, clothes follow the body, "
          "feet stay planted on the ground.")
NEGATIVE = ("statue, mannequin, frozen person, cylinder, pillar, plastic, stiff robotic motion, sliding feet, floating, "
            "extra limbs, deformed hands, blurry, low quality, subtitles, text, watermark")
# الوضع: (قوة التوجيه، نسبة الخطوات التي يعمل فيها التوجيه، التمويه)
MODES = {
    "أعمدة (الذكاء يرسم الجسم)": (0.9, 0.4, 0.030),
    "أجسام كاملة (يتبع الحركة كما هي)": (1.0, 1.0, 0.0),
}
QUALITY = {"سريعة": (640, 368, 49, 20), "أوضح": (832, 480, 81, 25)}

_cache = {"prompt": None, "embeds": None, "pipe": None}


def free():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def load_clip(path, start, size, frames):
    """يأخذ المقطع بسرعة 16 إطاراً ويقصّه إلى المقاس. عدد الإطارات 4k+1 كما يشترط النموذج."""
    cap = cv2.VideoCapture(str(path))
    src = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if h > w:
        size = size[::-1]
    W, H = size
    left = max(0.0, total / src - start)
    n = min(frames, int(left * FPS))
    n = (n - 1) // 4 * 4 + 1
    if n < 17:
        raise ValueError("المقطع أقصر من ثانية بعد وقت البداية الذي اخترته.")
    out, i, want = [], 0, [int(round((start + k / FPS) * src)) for k in range(n)]
    s = max(W / w, H / h)
    while len(out) < n:
        ok, f = cap.read()
        if not ok:
            break
        while len(out) < n and want[len(out)] == i:
            g = cv2.resize(f, (max(W, round(w * s)), max(H, round(h * s))), interpolation=cv2.INTER_AREA)
            y, x = (g.shape[0] - H) // 2, (g.shape[1] - W) // 2
            out.append(cv2.cvtColor(g[y:y + H, x:x + W], cv2.COLOR_BGR2RGB))
        i += 1
    cap.release()
    n = (len(out) - 1) // 4 * 4 + 1
    return out[:n], (W, H)


def depth_video(frames, blur):
    """خريطة العمق للمقطع كله بمقياس واحد، حتى لا ترتعش بين الإطارات. القريب أبيض."""
    from transformers import pipeline
    dev = 0 if torch.cuda.is_available() else -1
    est = pipeline("depth-estimation", model=DEPTH, device=dev)
    raw = [r["predicted_depth"].squeeze().float().cpu().numpy() for r in est([Image.fromarray(f) for f in frames], batch_size=4)]
    del est
    free()
    return normalise(raw, frames[0].shape[:2], blur)


def normalise(raw, hw, blur):
    lo, hi = np.percentile(np.stack(raw), [1, 99])
    out = []
    for d in raw:
        d = cv2.resize(np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1).astype(np.float32), (hw[1], hw[0]))
        if blur:
            d = cv2.GaussianBlur(d, (0, 0), blur * min(hw))
        out.append(Image.fromarray((d * 255).astype(np.uint8)).convert("RGB"))
    return out


def encode(prompt):
    if _cache["prompt"] == prompt:
        return _cache["embeds"]
    from diffusers import WanPipeline
    from transformers import AutoTokenizer, UMT5EncoderModel
    _cache["pipe"] = None                 # لا يتسع الاثنان معاً
    free()
    enc = UMT5EncoderModel.from_pretrained(MODEL, subfolder="text_encoder", dtype=torch.bfloat16,
                                           device_map="cuda", low_cpu_mem_usage=True)
    pipe = WanPipeline(tokenizer=AutoTokenizer.from_pretrained(MODEL, subfolder="tokenizer"), text_encoder=enc,
                       vae=None, scheduler=None, transformer=None)
    with torch.no_grad():
        e = pipe.encode_prompt(prompt, NEGATIVE, do_classifier_free_guidance=True, device="cuda")
    _cache["embeds"] = tuple(x.cpu() for x in e)
    _cache["prompt"] = prompt
    del pipe, enc, e
    free()
    return _cache["embeds"]


def video_pipe():
    if _cache["pipe"] is None:
        from diffusers import AutoencoderKLWan, UniPCMultistepScheduler, WanVACEPipeline, WanVACETransformer3DModel
        dt = torch.bfloat16 if torch.cuda.get_device_capability()[0] >= 8 else torch.float16   # T4 = 7.5
        tr = WanVACETransformer3DModel.from_pretrained(MODEL, subfolder="transformer", torch_dtype=dt, device_map="cuda")
        vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32, device_map="cuda")
        sch = UniPCMultistepScheduler.from_pretrained(MODEL, subfolder="scheduler", flow_shift=3.0)
        vae.enable_tiling()
        _cache["pipe"] = WanVACEPipeline(tokenizer=None, text_encoder=None, vae=vae, scheduler=sch, transformer=tr)
    return _cache["pipe"]


def generate(pipe, control, embeds, size, strength, until, steps, seed, on_step=None, cfg=5.0):
    """التوجيه من فيديو Blender يعمل في أول `until` من الخطوات فقط، ثم يُترك النموذج يرسم الجسم وحده."""
    tr = pipe.transformer
    dev, dt = next(tr.parameters()).device, tr.dtype
    scale = torch.full((len(tr.config.vace_layers),), float(strength), device=dev, dtype=dt)
    stop = max(1, int(round(steps * until)))

    def cb(_, i, __, kw):
        if i + 1 >= stop and until < 1:
            scale.zero_()                 # المتغير نفسه الذي يقرؤه النموذج في الخطوة التالية
        if on_step:
            on_step(i + 1, steps)
        return kw

    pos, neg = (x.to(dev, dt) for x in embeds)
    return pipe(video=control, prompt_embeds=pos, negative_prompt_embeds=neg, width=size[0], height=size[1],
                num_frames=len(control), num_inference_steps=steps, guidance_scale=cfg, conditioning_scale=scale,
                generator=torch.Generator("cpu").manual_seed(int(seed)), callback_on_step_end=cb, output_type="np").frames[0]


def write(frames, path):
    h, w = frames[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(path)], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()
    return str(path)


def side_by_side(a, b):
    axis = 1 if a[0].shape[0] > a[0].shape[1] else 0      # العمودي جنباً إلى جنب، والأفقي فوق بعضه
    return [np.concatenate([x, y], axis) for x, y in zip(a, b)]


def preview(video, scene, style, mode, quality, start=0.0, seed=1, progress=None):
    say = progress or (lambda f, m: print(m))
    if not torch.cuda.is_available():
        raise RuntimeError("لا يوجد GPU. في Colab: Runtime ← Change runtime type ← T4 GPU، ثم أعد التشغيل.")
    t0 = time.time()
    w, h, n, steps = QUALITY[quality]
    strength, until, blur = MODES[mode]
    frames, size = load_clip(video, float(start), (w, h), n)
    scene = (scene or "").strip() or "A man walks calmly through the place"
    prompt = STYLES[style] + scene.rstrip(". ") + "." + MOTION
    say(0.03, "أقرأ وصف المشهد (أول مرة يحمّل النموذج، وقد يطول)")
    emb = encode(prompt)
    say(0.2, "أستخرج عمق المشهد من فيديو Blender")
    control = depth_video(frames, blur)
    say(0.25, "أحمّل نموذج الفيديو")
    pipe = video_pipe()
    out = generate(pipe, control, emb, size, strength, until, steps, seed,
                   lambda i, s: say(0.3 + 0.65 * i / s, f"أولّد الفيديو: الخطوة {i} من {s}"))
    out = [(np.clip(f, 0, 1) * 255).astype(np.uint8) for f in out]
    free()
    d = Path(tempfile.mkdtemp())
    return (write(side_by_side(frames, out), d / "compare.mp4"), write(out, d / "preview.mp4"),
            f"انتهى في {(time.time() - t0) / 60:.1f} دقيقة · {len(out) / FPS:.1f} ث · {size[0]}×{size[1]}")
