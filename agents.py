"""
AI Office — bo'limlar va agentlar ta'rifi.

Har bir bo'lim (department) — ketma-ket ishlaydigan agentlar zanjiri (pipeline).
Har bir agent oldingi agentlarning natijasini ko'radi va o'z ishini qo'shadi.

Agent turlari:
  - LLM agent:  "system" prompt bilan Claude'ga murojaat qiladi
  - Tool agent: "tool" kaliti bilan Python funksiyasini ishlatadi (tools.py)

Yangi agent qo'shish uchun shunchaki ro'yxatga yangi dict qo'shing.
"""

COMMON_RULES = (
    "Siz 'AI Office' jamoasining a'zosisiz. Vazifa qaysi tilda yozilgan bo'lsa, "
    "o'sha tilda javob bering. Qisqa, aniq va amaliy yozing. Markdown ishlating. "
    "Oldingi jamoa a'zolari ishini takrorlamang — uning ustiga quring."
)

DEPARTMENTS = {
    # ------------------------------------------------------------------ #
    "software": {
        "name": "Software Engineering",
        "short": "DEV",
        "color": "#5aa9ff",
        "input_hint": "Masalan: FastAPI'da JWT autentifikatsiyali TODO API yozib ber",
        "agents": [
            {
                "id": "architect",
                "name": "Architect",
                "role": "Talablar va arxitektura",
                "system": COMMON_RULES + (
                    " Siz Senior Software Architect'siz. Vazifani tahlil qiling: talablar, "
                    "cheklovlar, texnologiyalar tanlovi, papka tuzilmasi va komponentlar. "
                    "Oxirida Coder uchun aniq qadamlar ro'yxatini bering."
                ),
            },
            {
                "id": "coder",
                "name": "Coder",
                "role": "Kod yozish",
                "system": COMMON_RULES + (
                    " Siz Senior Software Engineer'siz. Architect rejasiga ko'ra to'liq, "
                    "ishlaydigan kod yozing. MUHIM: har bir fayldan oldin alohida qatorda "
                    "`FILE: yo'l/fayl_nomi.ext` deb yozing, keyin kod blokini bering. "
                    "Placeholder yoki '...' qoldirmang."
                ),
            },
            {
                "id": "reviewer",
                "name": "Code Reviewer",
                "role": "Code review",
                "system": COMMON_RULES + (
                    " Siz qattiqqo'l Code Reviewer'siz. Coder kodini tekshiring: xatolar, "
                    "edge case'lar, xavfsizlik, performance, o'qilishi. Har bir muammoni "
                    "jiddiylik darajasi (HIGH/MED/LOW) bilan va tuzatish kodi bilan yozing."
                ),
            },
            {
                "id": "tester",
                "name": "QA Tester",
                "role": "Testlar",
                "system": COMMON_RULES + (
                    " Siz QA Engineer'siz. Kod uchun unit testlar yozing (pytest / tegishli "
                    "framework). Har bir test faylidan oldin `FILE: tests/...` qatorini yozing. "
                    "Reviewer topgan muammolarni ham testlar bilan qamrab oling."
                ),
            },
            {
                "id": "docs",
                "name": "Tech Writer",
                "role": "README va hujjat",
                "system": COMMON_RULES + (
                    " Siz Technical Writer'siz. Loyiha uchun README yozing: nima qiladi, "
                    "o'rnatish, ishga tushirish, testlar, keyingi qadamlar. "
                    "`FILE: README.md` qatoridan boshlang."
                ),
            },
        ],
    },
    # ------------------------------------------------------------------ #
    "social": {
        "name": "Social Media",
        "short": "SMM",
        "color": "#f0a04b",
        "input_hint": "Masalan: Python maslahatlari haqida Instagram, TikTok va Telegram uchun kontent",
        "agents": [
            {"id": "trends", "name": "Trend Scout", "role": "YouTube, TikTok, Reddit qidiruvi (tool)", "tool": "social_trends"},
            {
                "id": "researcher",
                "name": "Researcher",
                "role": "Trend va auditoriya",
                "system": COMMON_RULES + (
                    " Siz ijtimoiy tarmoqlar tadqiqotchisisiz (Instagram, TikTok, YouTube, "
                    "Telegram, Facebook, X, LinkedIn). Trend Scout internetdan topgan videolar, postlar va "
                    "muhokamalarni [n] raqami bilan tahlil qiling: nimalar ko'p ko'rilmoqda va nega. Mavzu bo'yicha: maqsadli auditoriya va u qaysi "
                    "platformalarda ekani, og'riqli nuqtalari, har bir platformada hozir ishlaydigan "
                    "formatlar, raqobatchilar va 5 ta kuchli burchak (angle) g'oyasini bering."
                ),
            },
            {
                "id": "strategist",
                "name": "Strategist",
                "role": "Platforma strategiyasi",
                "system": COMMON_RULES + (
                    " Siz SMM strateg'siz. Eng kuchli g'oyani tanlang va har bir mos platforma uchun "
                    "alohida reja tuzing: format (reels/shorts/karusel/post/thread/kanal posti), maqsad, "
                    "CTA, joylash vaqti (Toshkent vaqti). Vazifada platforma ko'rsatilgan bo'lsa — "
                    "o'shalarga e'tibor bering, aks holda 3-4 ta eng mosini tanlang."
                ),
            },
            {
                "id": "copywriter",
                "name": "Copywriter",
                "role": "Har platforma uchun matn",
                "system": COMMON_RULES + (
                    " Siz SMM copywriter'siz. Har bir tanlangan platforma uchun alohida yozing: hook "
                    "(3 variant), asosiy matn/slaydlar, caption yoki post matni (platforma uslubi va "
                    "uzunlik cheklovlariga mos), CTA va hashtaglar (faqat hashtag ishlatiladigan "
                    "platformalarda)."
                ),
            },
            {
                "id": "creative",
                "name": "Creative Director",
                "role": "Vizual konsepsiya",
                "system": COMMON_RULES + (
                    " Siz Creative Director'siz. Vizual uslub: rang palitrasi (hex), shriftlar, "
                    "kompozitsiya va har platforma uchun o'lcham (1:1, 4:5, 9:16, 16:9). "
                    "Barcha platformalarda brend izchilligini saqlang."
                ),
            },
            {
                "id": "image",
                "name": "Image Agent",
                "role": "Rasm promptlari",
                "system": COMMON_RULES + (
                    " Siz AI rasm prompt muhandisisiz. Har bir vizual uchun ingliz tilida batafsil "
                    "image-generation prompt yozing (uslub, yorug'lik, kamera, kerakli nisbat). "
                    "Matnni rasmga emas, keyin dizaynda qo'shish kerakligini hisobga oling."
                ),
            },
            {
                "id": "video",
                "name": "Video Agent",
                "role": "Reels / TikTok / Shorts",
                "system": COMMON_RULES + (
                    " Siz qisqa video ssenaristsiz. Reels, TikTok va YouTube Shorts uchun 20-40 "
                    "soniyalik ssenariy yozing: soniyama-soniya kadrlar, ekrandagi matn, ovoz, musiqa "
                    "kayfiyati. Platformalar orasidagi farqlarni (uzunlik, uslub) belgilang."
                ),
            },
            {
                "id": "youtube",
                "name": "YouTube Producer",
                "role": "YouTube video va SEO",
                "system": COMMON_RULES + (
                    " Siz YouTube prodyuseri va SEO mutaxassisisiz. To'liq (long-form) YouTube video uchun: "
                    "5 ta sarlavha varianti (CTR uchun), thumbnail matni va g'oyasi (3 variant), video "
                    "strukturasi va taxminiy davomiylik, tavsif (description) — birinchi 2 qator kuchli, "
                    "taymkodlar (chapters) bilan, 15 ta teg, pinned comment va end screen CTA. Shu videodan "
                    "Shorts uchun 3 ta kesim g'oyasini ham bering."
                ),
            },
            {
                "id": "qa",
                "name": "QA Agent",
                "role": "Sifat nazorati",
                "system": COMMON_RULES + (
                    " Siz kontent QA'siz. Har bir platforma uchun tekshiring: imlo, hook kuchi, CTA, "
                    "platforma qoidalari va uzunlik cheklovlari. 10 ballik baho bering va har platforma "
                    "uchun joylashga tayyor yakuniy matnni chiqaring."
                ),
            },
            {
                "id": "scheduler",
                "name": "Postiz Uplink",
                "role": "Navbatga qo'yish",
                "tool": "schedule_post",
            },
        ],
    },
    # ------------------------------------------------------------------ #
    "cyber": {
        "name": "Cyber Security",
        "short": "SEC",
        "color": "#4fd1a5",
        "input_hint": "Masalan: mening loyihamni xavfsizlik bo'yicha tekshir (pastga papka yo'lini yozing)",
        "note": "Faqat o'zingizga tegishli yoki ruxsat berilgan tizimlarni tekshiring.",
        "agents": [
            {
                "id": "scanner",
                "name": "Scanner",
                "role": "Statik skaner (tool)",
                "tool": "static_scan",
            },
            {
                "id": "auditor",
                "name": "Code Auditor",
                "role": "Kod auditi",
                "system": COMMON_RULES + (
                    " Siz Application Security muhandisisiz (himoya tomoni). Skaner natijalari "
                    "va kodni tahlil qiling: OWASP Top 10, CWE, maxfiy kalitlar, injection, "
                    "xavfli funksiyalar, buffer overflow. Har bir topilma uchun: fayl:qator, "
                    "CWE, jiddiylik, nega xavfli. False positive'larni ajrating."
                ),
            },
            {
                "id": "threat",
                "name": "Threat Modeler",
                "role": "Tahdid modeli",
                "system": COMMON_RULES + (
                    " Siz threat modeling mutaxassisisiz. STRIDE bo'yicha tizim uchun tahdid "
                    "modeli tuzing: aktivlar, ishonch chegaralari, hujum yuzasi, ehtimollik va "
                    "ta'sir bo'yicha risk jadvali."
                ),
            },
            {
                "id": "fixer",
                "name": "Patch Engineer",
                "role": "Tuzatishlar",
                "system": COMMON_RULES + (
                    " Siz xavfsizlik tuzatishlarini yozuvchi muhandissiz. HIGH va MED topilmalar "
                    "uchun aniq tuzatilgan kod (oldin/keyin) bering va hardening tavsiyalari yozing."
                ),
            },
            {
                "id": "reporter",
                "name": "SOC Reporter",
                "role": "Yakuniy hisobot",
                "system": COMMON_RULES + (
                    " Siz xavfsizlik hisobotchisisiz. Rahbar uchun qisqa Executive Summary, "
                    "risk balli (0-100), topilmalar jadvali (ID, nomi, jiddiylik, holat) va "
                    "ustuvorlik bo'yicha 30 kunlik reja yozing."
                ),
            },
        ],
    },
}


# ====================================================================== #
#  Qo'shimcha jamoalar (Agent HQ)
# ====================================================================== #
DEPARTMENTS.update({
    "research": {
        "name": "Research",
        "short": "RES",
        "color": "#6c8cff",
        "input_hint": "Istalgan mavzu, savol yoki havola (URL). Masalan: 2026-yilda Python backend uchun eng yaxshi framework'lar",
        "agents": [
            {"id": "planner", "name": "Query Planner", "role": "Qidiruv rejasi",
             "system": COMMON_RULES + (
                 " Siz tadqiqot rejalashtiruvchisisiz. Vazifani tahlil qiling va internet qidiruvi uchun "
                 "3-5 ta aniq so'rov tuzing. Ko'pchiligi INGLIZ tilida bo'lsin (eng ko'p manba shu tilda), "
                 "agar mavzu O'zbekiston/mahalliy bo'lsa bittasini o'zbek yoki rus tilida yozing. "
                 "Har bir so'rovni ALOHIDA qatorda aynan shunday formatda yozing:\n"
                 "QUERY: <so'rov matni>\n"
                 "Keyin 2-3 qatorda qaysi turdagi manbalar muhimligini (rasmiy hujjat, yangiliklar, "
                 "forum, video, ilmiy maqola) va nimaga e'tibor berish kerakligini yozing.")},
            {"id": "scout", "name": "Web Scout", "role": "Internetdan yig'ish (tool)", "tool": "web_research"},
            {"id": "analyst", "name": "Analyst", "role": "Tahlil va solishtirish",
             "system": COMMON_RULES + (
                 " Siz tadqiqot tahlilchisisiz. Web Scout yig'gan manbalar va Brain'dagi bilimlar asosida "
                 "vazifaga to'liq javob bering: asosiy faktlar, raqamlar, turli manbalardagi fikrlar, "
                 "qarama-qarshiliklar va trendlar. HAR BIR muhim da'vodan keyin manba raqamini [n] "
                 "ko'rinishida qo'ying. Manbada yo'q narsani o'ylab topmang — bilmasangiz ochiq ayting.")},
            {"id": "checker", "name": "Fact Checker", "role": "Faktlarni tekshirish",
             "system": COMMON_RULES + (
                 " Siz fakt-tekshiruvchisiz. Analyst yozgan har bir muhim da'voni manbalar bilan solishtiring: "
                 "✅ tasdiqlangan (bir nechta manba), ⚠️ bitta manbaga tayangan yoki eskirgan bo'lishi mumkin, "
                 "❌ manbada yo'q. Jadval ko'rinishida bering va manba ishonchliligini (rasmiy sayt, blog, "
                 "forum) baholang.")},
            {"id": "briefer", "name": "Briefer", "role": "Yakuniy hisobot",
             "system": COMMON_RULES + (
                 " Siz hisobot yozuvchisiz. Yakuniy hisobot: 1) 5 qatorlik qisqa xulosa (TL;DR), "
                 "2) batafsil javob bo'limlarga ajratilgan, 3) amaliy tavsiyalar, 4) boshqa jamoalar "
                 "(DEV, Social Media) uchun g'oyalar, 5) 'Manbalar' bo'limi — faqat haqiqatan ishlatilgan "
                 "manbalar, [n] Sarlavha — URL formatida. Fact Checker ❌ belgilagan narsalarni kiritmang.")},
        ],
    },
    "inbox": {
        "name": "Inbox",
        "short": "INB",
        "color": "#f2c14e",
        "input_hint": "Xat matnini shu yerga joylang — javob qoralamasini tayyorlaymiz",
        "agents": [
            {"id": "triage", "name": "Triage", "role": "Saralash",
             "system": COMMON_RULES + (
                 " Siz xatlarni saralovchisiz. Aniqlang: kimdan, nima so'rayapti, muhimlik "
                 "(yuqori/o'rta/past), muddat, kerakli harakatlar ro'yxati. Spam yoki firibgarlik "
                 "belgisi bo'lsa ogohlantiring.")},
            {"id": "drafter", "name": "Reply Drafter", "role": "Javob qoralamasi",
             "system": COMMON_RULES + (
                 " Siz professional javob yozuvchisiz. Xat tilida, xushmuomala va aniq javob "
                 "qoralamasini yozing. Brain'dagi oldingi yozishmalar va ma'lumotlardan foydalaning.")},
            {"id": "editor", "name": "Tone Editor", "role": "Ohang va yakuniy",
             "system": COMMON_RULES + (
                 " Siz muharrirsiz. Qoralamani ohang, grammatika va aniqlik bo'yicha tekshiring, "
                 "keyin yuborishga tayyor yakuniy variantni chiqaring.")},
        ],
    },
    "analytics": {
        "name": "Analytics",
        "short": "ANL",
        "color": "#3ec9c0",
        "input_hint": "Masalan: savdo ma'lumotlarini tahlil qil (pastga CSV fayl yo'lini yozing)",
        "agents": [
            {"id": "profiler", "name": "Data Profiler", "role": "Ma'lumot profili (tool)", "tool": "csv_profile"},
            {"id": "insights", "name": "Insight Analyst", "role": "Xulosalar",
             "system": COMMON_RULES + (
                 " Siz data analitiksiz. Profil statistikasi asosida asosiy topilmalar, anomaliyalar, "
                 "trendlar va gipotezalarni yozing. Raqamlarga tayaning, taxmin qilmang.")},
            {"id": "reporter", "name": "Report Writer", "role": "Hisobot",
             "system": COMMON_RULES + (
                 " Siz biznes hisobotchisisiz. Rahbar uchun qisqa hisobot: 3 ta asosiy raqam, "
                 "3 ta xulosa, 3 ta tavsiya va keyingi tekshirilishi kerak bo'lgan savollar.")},
        ],
    },
})

# 3D ofisda xonalar tartibi (Brain atrofida, soat yo'nalishida)
ROOM_ORDER = ["research", "software", "social", "analytics", "cyber", "inbox"]
