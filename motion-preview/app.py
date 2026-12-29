"""واجهة الأداة: python3 app.py (في Colab يشغّلها الملف Motion_Preview.ipynb)"""
import tempfile

import gradio as gr

import motion_check as mc

CSS = """*{font-family:Cairo,system-ui,sans-serif}
.gradio-container, .gradio-container *{direction:rtl!important}
.prose, .prose *{text-align:right!important}
textarea{direction:ltr!important;text-align:left}
video, video *, .controls, .controls *{direction:ltr!important}"""
MODES = ["أعمدة (الذكاء يرسم الجسم)", "أجسام كاملة (يتبع الحركة كما هي)"]
STYLES = ["أشخاص حقيقيون", "شخصيات ألعاب", "ثلاثي الأبعاد كرتوني"]
QUALITY = ["سريعة", "أوضح"]
SCOPES = ["مقطع واحد قصير", "لقطة قصيرة من كل مشهد", "الفيديو كله (بطيء)"]


def check(video):
    if not video:
        raise gr.Error("ارفع فيديو Blender أولاً.")
    try:
        r = mc.analyse(video)
    except ValueError as e:
        raise gr.Error(str(e))
    return mc.report(r), mc.annotate(r, tempfile.mktemp(suffix=".mp4"))


def ai(video, scene, style, mode, quality, scope, start, seed, progress=gr.Progress()):
    if not video:
        raise gr.Error("ارفع فيديو Blender أولاً.")
    import ai_preview as ap
    try:
        return ap.preview(video, scene, style, mode, quality, scope, start, seed, lambda f, m: progress(f, desc=m))
    except (RuntimeError, ValueError) as e:
        if "out of memory" in str(e).lower():
            ap._cache["pipe"] = None
            ap.free()
            raise gr.Error("الذاكرة لم تكفِ. اختر الجودة «سريعة»، أو أعد تشغيل Colab.")
        raise gr.Error(str(e))


def build():
    with gr.Blocks(title="معاينة الحركة") as ui:
        gr.Markdown("# معاينة حركة Blender قبل Seedance\nجرّب هنا مجاناً، ولا تصرف رصيدك إلا حين تعجبك الحركة.")
        vid = gr.Video(label="فيديو Blender", sources=["upload"])
        gr.Markdown("### 1. فحص الحركة (ثوانٍ)")
        b1 = gr.Button("افحص الحركة", variant="primary")
        rep = gr.Markdown()
        ann = gr.Video(label="مواضع المشاكل بالأحمر والأصفر")
        gr.Markdown("### 2. معاينة بالذكاء الاصطناعي (دقائق، تحتاج GPU)")
        scene = gr.Textbox(label="ماذا يحدث في المشهد؟ (بالإنجليزية أفضل)", lines=2,
                           placeholder="A man in a dark djellaba walks through a narrow alley at night, a woman follows him")
        style = gr.Radio(STYLES, value=STYLES[0], label="الشكل")
        mode = gr.Radio(MODES, value=MODES[0], label="كيف صنعت الشخصيات في Blender؟")
        qual = gr.Radio(QUALITY, value=QUALITY[0], label="الجودة (كل جزء: 3 ثوانٍ في السريعة، 5 في الأوضح)")
        scope = gr.Radio(SCOPES, value=SCOPES[0], label="كم تعاين؟ (للفيديو الطويل حتى 45 ثانية اختر الثاني)")
        with gr.Accordion("خيارات أخرى", open=False):
            start = gr.Number(0, label="ابدأ من الثانية", minimum=0)
            seed = gr.Number(1, label="رقم المحاولة (غيّره لنتيجة أخرى)", precision=0)
        b2 = gr.Button("عاين الحركة", variant="primary")
        cmp_ = gr.Video(label="مقارنة: Blender والنتيجة")
        res = gr.Video(label="النتيجة وحدها")
        info = gr.Markdown()
        b1.click(check, vid, [rep, ann])
        b2.click(ai, [vid, scene, style, mode, qual, scope, start, seed], [cmp_, res, info])
    return ui


if __name__ == "__main__":
    build().queue().launch(share=True, css=CSS, theme=gr.themes.Soft(primary_hue="amber"))
