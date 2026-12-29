# معاينة حركة Blender قبل Seedance

أداة مجانية تفحص فيديو Blender (البلوكينغ) وتريك شكل الحركة قبل أن تصرف رصيدك.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/aswa01/derb-horror-kit0/blob/motion-preview/motion-preview/Motion_Preview.ipynb)

## الخطوات

1. افتح الرابط أعلاه بحساب Google، واضغط زر التشغيل ▶.
2. افتح الرابط الذي ينتهي بـ `gradio.live`، وارفع فيديو Blender.
3. **افحص الحركة:** تقرير في ثوانٍ، يعمل دون GPU.
4. **عاين الحركة:** يحوّل الفيديو إلى أشخاص حقيقيين أو شخصيات ألعاب أو كرتون ثلاثي الأبعاد.

## الفيديو الطويل (حتى 45 ثانية، كما يقبله HappyWan)

- الفحص يغطي الفيديو كله، ويخبرك هل يقبله HappyWan مرجعاً (المدة، والإطارات، والمقاس، والحجم).
- في المعاينة اختر **لقطة قصيرة من كل مشهد**: تأخذ من كل لقطة الجزء الذي فيه المشكلة. أما **الفيديو كله** فبطيء جداً على GPU المجاني.

## ماذا يكشف الفحص

| 🔴 لا ترسله | 🟡 ملاحظة |
|---|---|
| شخصية صغيرة أو بعيدة (تخرج كتمثال) | شخصية واقفة بلا حركة أكثر من ثانيتين ونصف |
| شخصية تقفز من مكان إلى آخر | انطلاق مفاجئ كالآلة |
| شخصية أسرع من الجري الطبيعي | ميلان سريع للكاميرا |
| كاميرا سريعة (صورة ضبابية) | شخصية تظهر فجأة من العدم |

يعرف الفحص الشخصيات من لونها: لوّن كل شخصية بلون قوي مختلف، واترك المكان رمادياً.

## حدود الأداة

- نموذج المعاينة هو Wan 2.1 VACE 1.3B، وليس Seedance. يريك اتجاه الحركة ومواضع الخطأ، لا الصورة النهائية.
- النموذج صغير، فالوجوه والأيدي ستكون ضعيفة. احكم على الحركة وحدها.
- لا يقيس الفحص الحركة نحو الكاميرا أو بعيداً عنها، ولا انزلاق القدمين.

## للمطوّر

```bash
pip install -r requirements.txt torch bpy
python3 motion_check.py previz.mp4 --out marked.mp4
python3 tests/make_blender_clips.py clips && python3 tests/test_checks.py clips [test_45s.mp4]
python3 tests/test_tiny.py clips/good.mp4      # مسار التوليد بنموذج عشوائي صغير
```

النماذج: [Wan 2.1 VACE](https://github.com/Wan-Video/Wan2.1) و[Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf)، ورخصتهما Apache 2.0.
