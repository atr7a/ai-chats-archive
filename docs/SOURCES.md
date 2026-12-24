# سجل مصادر أرشيف المحادثات

آخر مراجعة: 2026-12-24

## مفهرسة داخل الموقع

| المصدر | الحجم المنشور | النوع | الترخيص/الوصول |
|---|---:|---|---|
| [TheChatArchive/TCA-004](https://huggingface.co/datasets/TheChatArchive/TCA-004) | 227,192 محادثة / 1,175,840 رسالة | محادثات بشرية فعلية من 23 مجموعة | استخدام بحثي غير تجاري للمجموعة ككل بسبب تراخيص بعض المصادر |
| [TheChatArchive/TCA-003](https://huggingface.co/datasets/TheChatArchive/TCA-003) | 250,374 محادثة / 1,168,746 رسالة | مزيج من جلسات بشرية ومحتوى مولّد | تراخيص متعددة؛ يتم الاحتفاظ ببيانات المصدر |
| [TheChatArchive/TCA-002](https://huggingface.co/datasets/TheChatArchive/TCA-002) | 10,000 محادثة | محادثات برمجة وجلسات coding agents | ترخيص متعدد المصادر |
| [TheChatArchive/TCA-001](https://huggingface.co/datasets/TheChatArchive/TCA-001) | 276 محادثة طويلة | جلسات متعددة الأدوار | ترخيص متعدد المصادر |
| [allenai/WildChat-4.8M](https://huggingface.co/datasets/allenai/WildChat-4.8M) | 3,199,860 محادثة في الإصدار الموصوف | محادثات ChatGPT opt-in بعد التصفية | ODC-BY-1.0 |

الموقع يستعلم من Dataset Viewer عند الطلب ويحمّل الصفحات فقط؛ لا ينسخ كامل المجموعات إلى مستودع Git أو حزمة Vercel. قد تتداخل بعض المجموعات، لذلك لا يُجمع عدد صفوفها على أنه عدد محادثات فريدة.

## مصادر معروفة لم تُفهرس بعد

- [ShareChat v2](https://huggingface.co/datasets/sharechat-corpus/ShareChat): 264,823 محادثة و2,482,272 رسالة عبر 15 منصة. الوصول gated. نجح التحقق من صلاحية حساب Hugging Face وقراءة عينات streaming من 15 إعدادًا. يتطلب عرض المجموعة كاملة إضافة `HF_TOKEN` إلى Environment Variables في مشروع Vercel. لا تُعرض روابط المشاركة الأصلية لأن الإصدار v2 لا ينشرها.
- [DevGPT v10](https://zenodo.org/records/16392320): 17,913 prompt/response و11,751 code snippets. CC-BY-4.0. ملف ZIP حجمه نحو 926.8 MB؛ يحتاج محولًا وفهرسًا منفصلًا قبل إدخاله في البحث الحي.
- [LMSYS-Chat-1M](https://huggingface.co/datasets/lmsys/lmsys-chat-1m): مليون محادثة و25 نموذجًا. مجموعة gated وتتطلب قبول اتفاقيتها بشكل مستقل.
- [OpenAssistant OASST2](https://huggingface.co/datasets/OpenAssistant/oasst2): مجموعة متعددة اللغات من أشجار الرسائل؛ يلزم بناء المحادثات من parent/child قبل عرضها كمحادثات كاملة.

## قواعد النزاهة والخصوصية

1. لا تُجلب محادثات الحسابات الخاصة أو تتجاوز المصادقة أو الحذف.
2. لا يُنشأ رابط مشاركة أصلي غير موجود في المصدر.
3. يحتفظ كل سجل بمعرّف مصدره ورابط المجموعة والترخيص عندما تكون هذه البيانات متاحة.
4. لا تُخلط المحادثات البشرية بالمحتوى الاصطناعي دون وسم واضح.
5. لا يُستنتج أن مجموع السجلات في مجموعات متداخلة يساوي عدد محادثات فريدة.
