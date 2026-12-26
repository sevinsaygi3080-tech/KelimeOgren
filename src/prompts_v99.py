# prompts_v99.py
# kelime_ogren projesi — yeniden yazılmış AI prompt'ları
#
# DEĞİŞİKLİKLER (v98 → v99):
# + SYSTEM-PROMPT : Ortak system prompt sabitine taşındı (gramer kuralları artık her çağrıda tekrar gitmiyor)
# + CORE-MEANING  : Zaman gezgini persona'sı kaldırıldı, doğrudan linguistik analiz isteği yapılıyor
# + CHUNK-MIN     : "En az 3 chunk" şartı "en az 1, anlamlı olduğu kadar" olarak değiştirildi
# + TOKEN-LIMIT   : Fonksiyon bazında token limitleri optimize edildi
# + BATCH-TOML    : Batch prompt metin formatı → TOML formatına geçirildi
# + VISUAL-HINT   : Görsel ipucu prompt'u netleştirildi, iki kopya tek yerde toplandı
# + LANG-ENFORCE  : Tüm Türkçe yanıt bekleyen prompt'lara açık dil direktifi eklendi
# + RETRY-ERRORS  : Retry prompt'ta eski yanıtın kopyası kaldırıldı, sadece hatalı satırlar gönderiliyor
# ─────────────────────────────────────────────────────────────────────────────


# ═══════════════════════════════════════════════════════════════════════════════
# 0. ORTAK SYSTEM PROMPT
#    make_request() çağrıları bu sabiti `system` parametresi olarak almalı.
#    Cohere için preamble= alanına geçirin.
#    Gramer kelime örnekleri artık burada — her user prompt'ta tekrarlanmıyor.
# ═══════════════════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """Sen bir İngilizce kelime ve cümle analiz asistanısın. Türkçe konuşan öğrencilere yardım ediyorsun.

GENEL KURALLAR:
— Türkçe yanıt bekleyen her istek için YALNIZCA Türkçe kullan.
— Yapılandırılmış çıktı (TOML) bekleyen isteklerde SADECE geçerli TOML döndür; markdown, açıklama veya ek metin ekleme.
— Placeholder (<kelime>, [buraya yaz] gibi) kesinlikle kullanma; her alan somut içerikle dolu olmalı.

GRAMER KELİMELERİ İÇİN ZORUNLU KURAL:
İngilizce gramer/işlev kelimelerini Türkçeye çevirirken kelimenin kendisini ASLA yazma;
cümledeki bağlamsal Türkçe karşılığını yaz.

Örnekler (ezberle, her çağrıda tekrar gelmeyecek):
  the   → "belirli tanımlık" | "bu" | "o" | "söz konusu"
  a/an  → "bir" | "herhangi bir"
  of    → "-nın/-nin (iyelik)" | "için" | "ile"
  as    → "olarak" | "gibi" | "çünkü" | "-dıkça"
  in    → "-de/-da" | "içinde" | "-ken"
  on    → "üzerinde" | "-de/-da" | "-e doğru"
  at    → "-de/-da" | "için"
  to    → "-e/-a" | "doğru" | "-mek/-mak için"
  for   → "için" | "-dan beri (süre)" | "-e (amaç)"
  with  → "ile" | "beraber" | "-lı/-li (vasıf)"
  and   → "ve" | "ayrıca" | "-ip/-ıp"
  but   → "ama" | "fakat" | "-den başka"
  or    → "veya" | "ya da"
"""


# ═══════════════════════════════════════════════════════════════════════════════
# 1. ANA CÜMLE ANALİZİ
#    generate_enhanced_sentence_analysis() içinde kullanılır.
#    Değişiklikler:
#      — Gramer kelime listesi system prompt'a taşındı (buradan silindi, ~200 token tasarruf)
#      — Checklist Türkçe karakter tutarlılığı sağlandı
#      — chunks için "en az 1" şartı (kısa cümleler için gerçekçi)
#      — max_tokens önerisi: 3000 (4000'den düşürüldü)
# ═══════════════════════════════════════════════════════════════════════════════

def build_analysis_prompt(sentence: str) -> str:
    return f"""Aşağıdaki İngilizce cümleyi analiz et ve SADECE TOML formatında yanıt ver.

CÜMLE: "{sentence}"

========================================
ZORUNLU: Aşağıdaki TÜM bölümleri eksiksiz doldur.
========================================

original_sentence = "{sentence}"

[words]
words = [
  {{ word = "kelime1", meaning = "anlam1", element = "cümle öğesi" }},
  {{ word = "kelime2", meaning = "anlam2", element = "cümle öğesi" }}
]

KURALLAR (words):
⚠ word     = İngilizce kelime, orijinal büyük/küçük harf korunmalı ("The" → "The", "the" → "the")
⚠ meaning  = BAĞLAMDAKI Türkçe anlam — asla İngilizce kelimenin kendisi olamaz
⚠ element  = cümle öğesi (Özne, Yüklem, Nesne, Zarf, Sıfat vb.)
⚠ TÜM kelimeler eklenmeli — the, of, as, in gibi işlev kelimeleri de dahil, hiçbiri atlanmamalı
⚠ Bileşik kelimeler (tire ile): "well-endowed" → TEK kelime olarak ekle, ayırma
⚠ Köşeli parantez içi: "He [satan] only commands" → "satan" words listesine ekle (parantezsiz)

[grammar]
structure = "Subject + Verb + Object"
tense = "Present"
voice = "Active"

[translation]
turkish = "Tam Türkçe çeviri — doğal cümle düzeni (Özne + Nesne + Yüklem)"

[cümle_öğeleri]
cümle_ogeleri = [
  {{ text = "She", type = "NP", function = "Özne", translation = "O" }},
  {{ text = "would have gone to the party", type = "VP", function = "Yüklem", translation = "partiye gitmiş olurdu" }}
]

KURALLAR (cümle_öğeleri):
⚠ AMAÇ: Yapısal/gramer analizi — cümleyi NP/VP/PP bloklarına böl
⚠ text = İngilizce  |  translation = Türkçe

[chunks]
sentence_meaning = "Cümlenin bütünsel anlamı (1-2 cümle, Türkçe)"
chunks = [
  {{ number = 1, text = "would have gone", meaning = "gitmiş olurdu", type = "grammar_pattern" }},
  {{ number = 2, text = "to the party", meaning = "partiye", type = "prep_phrase" }}
]

KURALLAR (chunks):
⚠ AMAÇ: Öğrenciye öğretilecek KALIPLAR — her anlamlı grup değil, öğrenmeye değer olanlar
⚠ text = İngilizce  |  meaning = Türkçe  |  type = ZORUNLU
⚠ İzin verilen type değerleri: collocation | phrasal_verb | prep_phrase | idiom | discourse_marker | grammar_pattern
⚠ Uzunluk: 2-5 kelime arası tercih edilir
⚠ Minimum: 1 chunk (kısa cümleler için bile); maksimum: cümle uzunluğuna göre anlamlı sayıda

========================================
YANIT VERMEDEN ÖNCE BU KONTROLÜ UYGULA:
1. Tüm `meaning` alanları Türkçe mi?
2. Herhangi bir `meaning` değeri orijinal İngilizce kelimeyle aynı mı? → Düzelt
3. Tüm words[] öğelerinde `element` alanı var mı?
4. chunks[].text İngilizce, chunks[].meaning Türkçe mi?
5. TOML sözdizimi geçerli mi? (tırnak eşleşmesi, virgüller)
6. Hiç placeholder (<...>, [...]) kaldı mı? → Somut içerikle doldur

ÇIKTI: SADECE ham TOML. Başlık (#, ##), açıklama metni veya markdown ekleme.
========================================
"""

# Kullanım:
#   prompt = build_analysis_prompt(sentence)
#   response = self.make_request(prompt, max_tokens=3000, system=SYSTEM_PROMPT)


# ═══════════════════════════════════════════════════════════════════════════════
# 2. RETRY PROMPT
#    _build_retry_prompt() içinde kullanılır.
#    Değişiklikler:
#      — Eski yanıtın 800 karakterlik kopyası kaldırıldı
#      — Sadece hatalı satırlar ve eksik kelimeler gönderiliyor
#      — Gramer kelime örnekleri system prompt'tan geldiği için burada yok
# ═══════════════════════════════════════════════════════════════════════════════

def build_retry_prompt(
    sentence: str,
    errors: list,
    missing_words: list,
    wrong_chunk_texts: list,   # Türkçe karakter içeren chunk text değerleri
    wrong_meanings: list,      # meaning = "the" gibi İngilizce bırakılmış değerler
) -> str:

    error_block = "\n".join(f"  • {e}" for e in errors) if errors else "  (hata listesi boş)"

    missing_block = (
        "  " + ", ".join(f'"{w}"' for w in missing_words[:10])
        + (" ..." if len(missing_words) > 10 else "")
        if missing_words else "  (eksik kelime yok)"
    )

    chunk_block = (
        "\n".join(f'  ✗ text = "{t}"  ← Türkçe karakter var, İngilizce olmalı' for t in wrong_chunk_texts[:5])
        if wrong_chunk_texts else "  (chunk text sorunu yok)"
    )

    meaning_block = (
        "\n".join(f'  ✗ meaning = "{m}"  ← İngilizce bırakılmış, Türkçe karşılığını yaz' for m in wrong_meanings[:5])
        if wrong_meanings else "  (meaning sorunu yok)"
    )

    missing_words_str = ", ".join(f'"{w}"' for w in missing_words[:8])

    return f"""ÖNCEKİ YANINDA HATALAR VAR. Aşağıdaki hataları gider ve cümleyi BAŞTAN, eksiksiz TOML olarak yaz.

CÜMLE: "{sentence}"

━━━ TESPİT EDİLEN HATALAR ━━━
{error_block}

━━━ WORDS[] LİSTESİNE EKLENECEK KELİMELER ━━━
{missing_block}

━━━ HATALI CHUNK TEXT (İngilizce olmalı) ━━━
{chunk_block}

━━━ HATALI MEANING DEĞERLERİ (Türkçe olmalı) ━━━
{meaning_block}

━━━ DÜZELTME KURALLARI ━━━
1. words[] listesine şu kelimeleri MUTLAKA ekle: {missing_words_str}
2. chunks[].text = orijinal İngilizce (Türkçe YASAK)
3. chunks[].meaning = Türkçe (İngilizce YASAK)
4. Gramer kelimeleri (the, of, as, a, an...) için meaning alanına kelimenin kendisini YAZMA
5. Hiç placeholder (<...>, [...]) bırakma

Şimdi SADECE düzeltilmiş TOML formatında yaz:
"""

# Kullanım:
#   prompt = build_retry_prompt(
#       sentence=sentence,
#       errors=result.errors,
#       missing_words=result.missing_words,
#       wrong_chunk_texts=wrong_chunks,
#       wrong_meanings=wrong_meanings,
#   )
#   response = self.make_request(prompt, max_tokens=3000, system=SYSTEM_PROMPT)


# ═══════════════════════════════════════════════════════════════════════════════
# 3. CORE MEANING (Tohum Anlam)
#    get_cohere_core_meaning() ve get_ollama_core_meaning() için ortak prompt.
#    Değişiklikler:
#      — Zaman gezgini / pilotsuz uçak roleplay'i kaldırıldı
#      — Doğrudan linguistik analiz isteği yapılıyor
#      — Cohere ve Ollama için tek fonksiyon (provider farkı çağıran katmanda)
#      — max_tokens önerisi: 600 (1024'ten düşürüldü)
# ═══════════════════════════════════════════════════════════════════════════════

def build_core_meaning_prompt(word: str) -> str:
    return f"""'{word}' İngilizce kelimesini Türkçe konuşan bir öğrenciye öğret.
Yanıtını TÜRKÇE yaz. Aşağıdaki formatı AYNEN kullan; her alan somut içerikle dolu olmalı.

Kelime: {word}

Kullanıldığı Bağlamlar:
· [Örnek İngilizce cümle 1 — {word} doğal bağlamda]
· [Örnek İngilizce cümle 2]
· [Örnek İngilizce cümle 3]

Eş Anlamlılar: [eş anlamlı 1], [eş anlamlı 2], [eş anlamlı 3]

Zıt Anlamlılar: [zıt anlamlı 1], [zıt anlamlı 2]

Tohum Anlam (temel, indirgenemez çekirdek):
[Kelimenin özünü 1-2 cümle ile açıkla. Eş anlamlılarından nasıl ayrıştığını belirt.]

Sonuç — '{word}' için Tohum Anlam:
[1-3 kelimelik kesin Türkçe öz. Örnek: "Cezalandırıcı Darbe" / "Kapsayıcı Eylem"]
"""

# Kullanım:
#   prompt = build_core_meaning_prompt(word)
#   response = self.make_request(prompt, max_tokens=600, system=SYSTEM_PROMPT)
#
# NOT: Cohere için preamble= parametresine SYSTEM_PROMPT geçin:
#   response = self.cohere_client.chat(
#       model=self.cohere_model,
#       preamble=SYSTEM_PROMPT,
#       message=prompt,
#       max_tokens=600,
#   )


# ═══════════════════════════════════════════════════════════════════════════════
# 4. BATCH KELİME AÇIKLAMASI
#    create_batch_prompt() içinde kullanılır.
#    Değişiklikler:
#      — Metin/ayraç formatı → TOML formatına geçirildi
#      — parse_batch_response() artık tomllib ile ayrıştırabilir (regex yok)
#      — max_tokens önerisi: 2048 (10 kelime × ~200 token)
# ═══════════════════════════════════════════════════════════════════════════════

def build_batch_prompt(word_list: list) -> str:
    words_formatted = "\n".join(f"  {i+1}. {w}" for i, w in enumerate(word_list))

    return f"""Aşağıdaki {len(word_list)} İngilizce kelime için TOML formatında açıklama üret.
Yanıtını TÜRKÇE yaz. SADECE geçerli TOML döndür; başka hiçbir metin ekleme.

Kelimeler:
{words_formatted}

Her kelime için aşağıdaki TOML bloğunu kullan.
Hiçbir alanı boş bırakma; placeholder (<...>, [...]) kullanma.

[abandon]
gorsel_ipucu = "Boş bir ev hayal et — sahibi her şeyi bırakıp gitmiş."
aciklama = "Bir şeyi ya da kişiyi tamamen bırakmak, vazgeçmek anlamına gelir. Genellikle sorumluluktan kaçışı ima eder."
es_anlamlılar = ["forsake", "desert", "relinquish"]
zit_anlamlılar = ["keep", "maintain", "retain"]
ornek_cumleler = [
  "She abandoned her car in the middle of the road.",
  "He abandoned his studies to start a business.",
]

[achieve]
gorsel_ipucu = "..."
aciklama = "..."
es_anlamlılar = ["..."]
zit_anlamlılar = ["..."]
ornek_cumleler = ["...", "..."]

Şimdi yukarıdaki listedeki TÜM kelimeler için aynı formatı üret:
"""

# Kullanım:
#   prompt = build_batch_prompt(word_list)
#   response = self.make_request(prompt, max_tokens=2048, system=SYSTEM_PROMPT)
#
# parse_batch_response() güncellemesi — tomllib ile:
#
#   import tomllib, re
#   def parse_batch_response(response: str, word_list: list) -> dict:
#       try:
#           # Olası markdown fence temizle
#           clean = re.sub(r"```[a-z]*\n?", "", response).strip()
#           data = tomllib.loads(clean)
#           return {k: v for k, v in data.items() if k.lower() in [w.lower() for w in word_list]}
#       except Exception as e:
#           logger.warning(f"Batch TOML parse hatası: {e}")
#           return {}


# ═══════════════════════════════════════════════════════════════════════════════
# 5. GÖRSEL İPUCU
#    generate_visual_hint_from_ai() — tek, yetkili kopya.
#    (Satır 5547 ve 8846'daki iki farklı kopya bu fonksiyonla değiştirilmeli.)
#    Değişiklikler:
#      — Format ve uzunluk kısıtlaması eklendi
#      — Cümle bağlamı opsiyonel hale getirildi
#      — max_tokens önerisi: 200 (512'den düşürüldü)
# ═══════════════════════════════════════════════════════════════════════════════

def build_visual_hint_prompt(word: str, sentence: str = "") -> str:
    context_line = f'\nBağlam cümlesi: "{sentence}"' if sentence else ""

    return f"""'{word}' İngilizce kelimesini Türkçe konuşan bir öğrencinin kolayca hatırlayabileceği,\
 somut ve özgün bir görsel hafıza imgesi öner.{context_line}

KURALLAR:
— Yanıt TÜRKÇE, tek cümle (en fazla 25 kelime)
— Somut bir nesne, mekan veya eylem içeren metafor kullan
— Soyuk tanım değil, canlı ve akılda kalıcı bir imge yaz
— Hiçbir başlık, açıklama veya ek metin ekleme; sadece imgeyi yaz

Örnek format:
  'include' → "Bir kutu düşün — kutunun içine konan her şey 'included' edilmiştir."
  'deteriorate' → "Yağmurda bekletilen ahşap bir kapıyı düşün; her gün biraz daha çürür."

'{word}' için görsel imge:"""

# Kullanım:
#   prompt = build_visual_hint_prompt(word, sentence)
#   response = self.make_request(prompt, max_tokens=200, system=SYSTEM_PROMPT)
#   return response.strip() if response else ""


# ═══════════════════════════════════════════════════════════════════════════════
# BONUS: DİĞER FONKSIYONLAR İÇİN KÜÇÜK DÜZELTMELER
# ═══════════════════════════════════════════════════════════════════════════════

# generate_example_sentences — max_tokens 2048 → 300
EXAMPLE_SENTENCES_PROMPT = (
    "'{word}' kelimesini doğal bağlamlarda kullanan {count} farklı İngilizce cümle yaz. "
    "Her cümleyi ayrı satırda ver. Numara, madde imi veya açıklama ekleme; sadece cümleleri yaz."
)
# response = self.make_request(
#     EXAMPLE_SENTENCES_PROMPT.format(word=word, count=count),
#     max_tokens=300, system=SYSTEM_PROMPT
# )

# get_synonyms_antonyms — dil direktifi eklendi, max_tokens 2048 → 256
SYNONYMS_PROMPT = (
    "'{word}' kelimesinin İngilizce eş anlamlılarını ve zıt anlamlarını bul. "
    "Yanıtını TÜRKÇE etiketlerle, aşağıdaki formatta ver:\n"
    "Eş anlamlılar: kelime1, kelime2, kelime3\n"
    "Zıt anlamlılar: kelime4, kelime5\n"
    "Sadece bu iki satırı yaz, başka açıklama ekleme."
)
# response = self.make_request(
#     SYNONYMS_PROMPT.format(word=word),
#     max_tokens=256, temperature=0.3, system=SYSTEM_PROMPT
# )

# generate_quiz_questions — İngilizce prompt Türkçeye çevrildi
QUIZ_PROMPT = (
    "Aşağıdaki İngilizce kelimelerle {difficulty} seviyesinde 3 farklı türde soru oluştur: "
    "boşluk doldurma, tanım eşleştirme ve bağlam kullanımı.\n"
    "Kelimeler: {words}\n\n"
    "KURALLAR:\n"
    "— Sorular ve seçenekler İNGİLİZCE; açıklamalar TÜRKÇE\n"
    "— Her sorunun doğru cevabı gramer açısından kesinlikle hatasız olmalı\n"
    "— Yanlış seçenekler (distractors) makul ama açıkça yanlış olmalı\n"
    "— Çıktıdan önce her soruyu kendi kendine kontrol et"
)
# response = self.make_request(
#     QUIZ_PROMPT.format(difficulty=difficulty, words=word_sample),
#     max_tokens=1024, system=SYSTEM_PROMPT
# )

# get_ai_explanation_for_word_in_context — max_tokens 2048 → 512
WORD_IN_CONTEXT_PROMPT = (
    "Aşağıdaki cümlede '{word}' kelimesini Türkçe konuşan bir öğrenciye açıkla.\n"
    'Cümle: "{sentence}"\n\n'
    "Yanıtını TÜRKÇE yaz ve şu iki bölümü içer:\n"
    "Görsel İpucu: [Kelimeyi hatırlamak için somut bir metafor — tek cümle]\n"
    "Açıklama: [Bu cümledeki anlamı, bağlamı ve önemi — 2-3 cümle. "
    "Varsa dini, tarihsel veya duygusal bağlamı ekle.]\n\n"
    "Başka başlık veya bölüm ekleme."
)
# response = self.make_request(
#     WORD_IN_CONTEXT_PROMPT.format(word=word, sentence=sentence),
#     max_tokens=512, system=SYSTEM_PROMPT
# )


# ═══════════════════════════════════════════════════════════════════════════════
# PARAGRAF BAĞLAM ANALİZİ
#   Verilen paragraftaki kelimelerin sözlük anlamı değil, cümledeki bağlamsal
#   Türkçe anlamı parantez içinde kelimenin yanına yazılır.
#   AIAssistant.translate_paragraph_with_context() içinde kullanılır.
# ═══════════════════════════════════════════════════════════════════════════════

PARAGRAPH_CONTEXT_SYSTEM_PROMPT = """Sen bir İngilizce-Türkçe bağlam analizi asistanısın.
Görevin, verilen İngilizce paragraftaki içerik kelimelerinin o cümledeki Türkçe karşılığını parantez içinde yazmaktır.

KURALLAR:
— Yanıt olarak SADECE işlenmiş İngilizce paragrafı döndür; açıklama, başlık, madde işareti, markdown, kod bloğu veya TOML ekleme.
— İngilizce kelime sırasını ve cümle yapısını koru.
— Edat, tanımlık (a, an, the), bağlaç, yardımcı fiil ve özel isimlere parantez ekleme.
— Kelimenin sözlük anlamını değil, o cümledeki bağlamsal anlamını yaz.
"""


def build_paragraph_context_prompt(paragraph: str) -> str:
    """Paragraf bağlam analizi prompt'unu üretir.

    Args:
        paragraph: İngilizce paragraf metni

    Returns:
        AI'ya gönderilecek hazır prompt
    """
    return (
        "Aşağıdaki İngilizce paragrafı kelime kelime bağlamsal olarak anlamlandır.\n\n"
        "KESİN KURALLAR:\n"
        "1. İngilizce metnin cümle yapısını ve kelime sırasını AYNEN koru.\n"
        "2. Her içerik kelimesinden (isim, fiil, sıfat, zarf) hemen sonra parantez "
        "içinde o kelimenin BU CÜMLEDEKİ bağlamsal Türkçe anlamını yaz.\n"
        "3. Kelimenin sözlükteki genel/ilk anlamını DEĞİL, cümledeki kullanımına "
        "uygun Türkçe anlamı kullan.\n"
        "4. Edatlar, artikeller (a, an, the), bağlaçlar ve yardımcı fiiller için "
        "parantez ekleme.\n"
        "5. Özel isimlere (kişi, yer, marka) parantez ekleme.\n"
        "6. Aynı kelime farklı cümlelerde farklı anlamdaysa her cümlede o cümlenin "
        "bağlamına uygun anlamı yaz.\n"
        "7. Paragrafı Türkçeye çevirme; İngilizce metni koruyarak yalnızca kelime "
        "yanlarına bağlamsal anlam ekle.\n"
        "8. Yanıt olarak SADECE işlenmiş paragrafı ver. Açıklama, başlık, madde "
        "işareti veya markdown kullanma.\n\n"
        "ÖRNEK:\n"
        "Girdi: He runs a small shop near the river.\n"
        "Çıktı: He runs (işletiyor) a small (küçük) shop (dükkân) near "
        "the river (nehir).\n\n"
        f"PARAGRAF:\n{paragraph.strip()}\n"
    )
