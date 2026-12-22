# استوديو «الدرب المظلم» ثلاثي الأبعاد

كل شيء مصنوع بالكود (three.js)، بلا Blender وبلا أدوات مدفوعة.

| الملف | ما يفعله |
|---|---|
| `world.js` | العالم: الدرب، باب الدار، البيت من الداخل، الجد بالجلابة، القناديل، الضباب |
| `stage.js` | الكاميرا، والكلمات على الشاشة، ودوائر الدقات الثلاث، والمعالجة النهائية |
| `films/intro.js` و`films/outro.js` | المقدمة والخاتمة الثابتتان في كل حلقة. لا يتغير فيهما إلا عنوان الحلقة |
| `films/addaqqa_athalitha.js` | قصة كاملة كمثال: «الدقة الثالثة». انسخها لبناء قصة جديدة |
| `voice3d.py` | يحذف الجمل المعادة، ويكتم النفَس، وينظّف الصوت |
| `fx.py` | المؤثرات الصوتية، وتخفت وحدها تحت صوت الراوي |
| `render.py` | يصوّر الفيلم إلى MP4، ويكمل من حيث توقف |
| `models/` | النماذج المنحوتة، و`models/src` مصادرها، و`stl2bin.py` يضيف نموذجًا جديدًا |

```bash
./studio3d/setup.sh
python3 studio3d/voice3d.py voice.m4a out/voice.wav                       # صوت نظيف بلا أخطاء
python3 studio3d/fx.py studio3d/films/intro.cues.json out/intro.wav
python3 studio3d/render.py intro --title "عنوان الحلقة" --audio out/intro.wav --out out/intro.mp4
python3 studio3d/fx.py studio3d/films/outro.cues.json out/outro.wav
python3 studio3d/render.py outro --audio out/outro.wav --out out/outro.mp4
python3 studio3d/render.py FILM --stills 1,5,9                            # لقطات للمراجعة قبل التصوير
python3 studio3d/render.py FILM --fps 24 --ss 0.667 --audio out/mix.wav   # الأسرع للقصص الطويلة
```

أضف `--v` للنسخة العمودية (شورت). مدة التصوير: نحو 8 دقائق لكل دقيقة من القصة على جهاز بمعالجين.
