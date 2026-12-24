# أرشيف المحادثات المفتوحة | Open Conversations Archive

قارئ عربي RTL للبحث في المحادثات المنشورة علنًا ومجموعات البيانات البحثية التي توثّق التفاعل بين البشر والذكاء الاصطناعي. الموقع للقراءة والبحث فقط.

## المصادر المفهرسة مباشرة

- [TheChatArchive/TCA-004](https://huggingface.co/datasets/TheChatArchive/TCA-004): 227,192 محادثة بشرية من 23 مصدرًا.
- [TheChatArchive/TCA-003](https://huggingface.co/datasets/TheChatArchive/TCA-003): 250,374 محادثة من 30 مصدرًا، مزيج من المحادثات البشرية والمحتوى المولّد.
- [TheChatArchive/TCA-002](https://huggingface.co/datasets/TheChatArchive/TCA-002): 10,000 محادثة برمجية.
- [TheChatArchive/TCA-001](https://huggingface.co/datasets/TheChatArchive/TCA-001): 276 محادثة طويلة.
- [WildChat-4.8M](https://huggingface.co/datasets/allenai/WildChat-4.8M): 3,199,860 محادثة ChatGPT في الإصدار الموصوف.

يتم تحميل النتائج عند الطلب عبر Hugging Face Dataset Viewer، بصفحات محدودة. لا ينسخ المشروع كامل المجموعات إلى مستودع Git أو ملفات النشر، وقد تتداخل بعض المجموعات؛ لذلك لا تُجمع أعدادها باعتبارها محادثات فريدة.

## ShareChat v2

تم التحقق من الوصول إلى 15 إعدادًا خاصًا بالمنصات في ShareChat v2 باستخدام GitHub Actions وHF_TOKEN. لتمكين عرضه الحي في الموقع:

1. افتح إعدادات Environment Variables في مشروع Vercel.
2. أضف المتغير `HF_TOKEN` بقيمة Read token نفسه الذي أضفته إلى GitHub Actions.
3. حدّد Production وPreview، ثم أعد نشر المشروع.

المفتاح يُحفظ في Vercel ولا يُضمّن في ملفات الواجهة. لا ترسله في المحادثة. الإصدار v2 لا ينشر روابط المشاركة الأصلية، لذلك لا يخترع الموقع روابط لها.

## مصادر إضافية غير مفهرسة بعد

- [DevGPT v10](https://zenodo.org/records/16392320): 17,913 prompt/response و11,751 code snippets؛ CC-BY-4.0. يحتاج محولًا وفهرسًا منفصلًا.
- [LMSYS-Chat-1M](https://huggingface.co/datasets/lmsys/lmsys-chat-1m): مليون محادثة؛ يتطلب قبول اتفاقية الوصول الخاصة به بشكل مستقل.
- [OpenAssistant OASST2](https://huggingface.co/datasets/OpenAssistant/oasst2): رسائل متعددة اللغات منظمة كشجرة، وتحتاج إعادة بناء المحادثات من علاقات parent/child.

## التطوير محليًا

الموقع ثابت داخل `site/`، ووظيفة Vercel Serverless في `api/hf.js` تمرر فقط مصادر محددة إلى Dataset Viewer.

- افتح `site/index.html` عبر خادم محلي ثابت.
- `node --check api/hf.js`
- `python scripts/check_frontend.py`
- `node --check /tmp/archive-app.js`

## النزاهة والخصوصية والتراخيص

- لا يجمع المشروع محادثات خاصة أو يدخل إلى حسابات المستخدمين.
- لا يتجاوز بوابات الوصول أو اتفاقيات الترخيص.
- لا يختلق سجلات أو روابط مشاركة.
- يعرض المصدر والترخيص عند توفرهما، ويجب مراجعة شروط كل مصدر قبل إعادة الاستخدام.
- TCA-004 مخصص للاستخدام البحثي غير التجاري ككل بسبب تراخيص بعض المصادر. TCA-003 يحتوي أنواعًا مختلفة من المحتوى، ويجب قراءة ترخيص كل سجل.
