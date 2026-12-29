"""يختبر مسار التوليد كاملاً على المعالج بنموذج صغير عشوائي له البنية نفسها. لا يختبر جودة الصورة."""
import sys
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).parent.parent))
import ai_preview as ap
from diffusers import AutoencoderKLWan, UniPCMultistepScheduler, WanVACEPipeline, WanVACETransformer3DModel

torch.manual_seed(0)
vae = AutoencoderKLWan(base_dim=3, z_dim=16, dim_mult=[1, 1, 1, 1], num_res_blocks=1, temperal_downsample=[False, True, True])
tr = WanVACETransformer3DModel(patch_size=(1, 2, 2), num_attention_heads=2, attention_head_dim=12, in_channels=16, out_channels=16,
    text_dim=32, freq_dim=256, ffn_dim=32, num_layers=3, cross_attn_norm=True, qk_norm="rms_norm_across_heads",
    rope_max_seq_len=32, vace_layers=[0, 2], vace_in_channels=96)
sch = UniPCMultistepScheduler(prediction_type="flow_prediction", use_flow_sigmas=True, num_train_timesteps=1000, flow_shift=3.0)
pipe = WanVACEPipeline(tokenizer=None, text_encoder=None, vae=vae, scheduler=sch, transformer=tr)

seen, orig = [], tr.forward
def spy(*a, **k):
    seen.append(k["control_hidden_states_scale"].clone().tolist()); return orig(*a, **k)
tr.forward = spy

frames, size = ap.load_clip(sys.argv[1], 0.5, (64, 48), 17)
assert size == (64, 48) and len(frames) == 17 and frames[0].shape == (48, 64, 3)
ctrl = ap.normalise([np.random.rand(20, 30) for _ in frames], (48, 64), 0.03)
emb = (torch.randn(1, 16, 32), torch.randn(1, 16, 32))
steps = []
out = ap.generate(pipe, ctrl, emb, size, 0.9, 0.4, 5, 1, lambda i, s: steps.append((i, s)))
assert np.asarray(out).shape == (17, 48, 64, 3), np.asarray(out).shape
s = [x[0] for x in seen[::2]]                       # خطوتان من 5 بالتوجيه، ثم بلا توجيه
assert len(seen) == 10 and [round(v, 1) for v in s] == [.9, .9, 0, 0, 0], s
assert steps[-1] == (5, 5)
seen.clear(); ap.generate(pipe, ctrl, emb, size, 1.0, 1.0, 3, 1)
assert all(x[0] == 1 for x in seen)
u8 = [(np.clip(f, 0, 1) * 255).astype(np.uint8) for f in out]
ap.write(ap.side_by_side(frames, u8), "/tmp/cmp.mp4")
print("OK")

# قارئ النص وخريطة العمق: نماذج صغيرة عشوائية محفوظة محلياً بدل التحميل
import tempfile, types
import transformers as tf
from diffusers import WanPipeline
enc = tf.UMT5EncoderModel(tf.UMT5Config(vocab_size=64, d_model=32, d_kv=8, d_ff=32, num_layers=1, num_heads=2))
class Tok:
    def __call__(self, text, max_length=512, **k):
        n = len(text); return types.SimpleNamespace(input_ids=torch.ones(n, max_length, dtype=torch.long), attention_mask=torch.ones(n, max_length, dtype=torch.long))
p = WanPipeline(tokenizer=None, text_encoder=enc, vae=None, scheduler=None, transformer=None); p.tokenizer = Tok()
e = p.encode_prompt("a", ap.NEGATIVE, do_classifier_free_guidance=True, device="cpu")
assert e[0].shape == e[1].shape == (1, 226, 32) or e[0].shape == e[1].shape, [x.shape for x in e]
cfg = tf.DepthAnythingConfig(backbone_config=tf.Dinov2Config(hidden_size=16, num_hidden_layers=2, num_attention_heads=2, image_size=28, patch_size=14,
        out_features=["stage1", "stage2"], reshape_hidden_states=False), reassemble_hidden_size=16, reassemble_factors=[2, 1],
        neck_hidden_sizes=[8, 8], fusion_hidden_size=8, head_hidden_size=8, patch_size=14)
d = tempfile.mkdtemp(); tf.DepthAnythingForDepthEstimation(cfg).save_pretrained(d)
tf.DPTImageProcessor(size={"height": 28, "width": 28}).save_pretrained(d)
ap.DEPTH = d
dv = ap.normalise(ap.depth_raw(frames), (48, 64), 0.03)
assert len(dv) == 17 and dv[0].size == (64, 48) and dv[0].mode == "RGB"
print("OK encoder + depth")

# الفيديو الطويل: التقسيم، والتكملة من آخر إطارات الجزء السابق
S = ap.SCOPES
P = ap.plan(720, [160, 304, 432, 576], S[2], 49)
got = set()
for a, b, c in P:
    assert b - a <= 49 and not any(a < x < b for x in (160, 304, 432, 576))
    got |= set(range(a, b))
assert got == set(range(720)), "ناقص"
Q = ap.plan(720, [160, 304, 432, 576], S[1], 49, [500])
assert len(Q) == 5 and Q[3][0] <= 500 < Q[3][1] and Q[0][:2] == (0, 49), Q
ap.QUALITY["t"] = (64, 48, 17, 2)
long, size = ap.load_clip(sys.argv[1], 0, (64, 48), 60 * 16)
kept, og = [], ap.generate
def g2(*a, **k):
    kept.append(len(k["keep"])); return og(*a, **k)
ap.generate = g2
pr = ap.plan(len(long), [30], S[2], 17)
out, src = ap.render(long, size, [30], pr, emb, list(ap.MODES)[0], "t", 1, lambda f, m: None, lambda: pipe)
assert len(out) == len(src) == len(long), (len(out), len(src), len(long))
assert all((a == b).all() for a, b in zip(src, long)) and kept == [5 if c else 0 for *_, c in pr]
print("OK long:", len(P), "parts for 45 s full,", len(Q), "for one per shot")
