# Plan: INF 528 Ödev 4 — Yüzüklerin Efendisi Bilgi Grafiği ve Yerel LLM ile GraphRAG Chatbot

## Bağlam

**Ödev ne istiyor (PDF özeti).** Ödevin formülü "LPG + Ontoloji + Çıkarım = Bilgi Grafiği (KG)". Bu formülü kendi kurduğumuz bir grafikte uygulayacak, ardından KG'nin üstüne bir GraphRAG (Text2Cypher) chatbot kuracağız. Konumuz #8: Yüzüklerin Efendisi, Kardeşlik ve Orta Dünya.

| Görev | İstenen | Raporda cevaplanacak |
|---|---|---|
| 1. LPG | ~5 sayfalık metinden düz bir varlık-ilişki listesi (`Frodo -- MEMBER_OF --> Fellowship`). En az 15 düğüm ve 20 ilişki, anlamlı etiket ve özellikler. Graf Neo4j'de **kendi yazdığımız** CREATE ifadeleriyle kurulur. Bu aşamada sınıf veya ontoloji yok. | a) LPG hangi soruları doğrudan cevaplar? b) Grafta yazmayan ama mantıkla çıkarılabilen bir ilişki örneği. c) Bu soru neden henüz cevaplanamıyor? |
| 2. Ontoloji + çıkarım | rdflib ile küçük bir RDFS ontolojisi (.ttl): 2–3 sınıf, en az bir `rdfs:subClassOf`, en az 3 ilişki tipinde `rdfs:domain`/`rdfs:range`. Ontoloji **rdflib-neo4j** ile Neo4j'ye yüklenir. Her düğüm sınıfına `INSTANCE_OF` ile bağlanır; ontolojideki isimler graftaki etiket ve ilişki tipleriyle aynı olmalı. İlişkilerin domain/range'e uyup uymadığını denetleyen bir sorgu yazılır. Bir Cypher çıkarım kuralı en az 3 yeni ilişki üretir ve hepsini `inferred: true` ile işaretler. | a) Görev 1'deki soru tekrar sorulur; önce/sonra farkı verilen şablonla anlatılır. b) TTL'den bir alıntı, denetim sorgusunun sonucu ve hangi yükleme yönteminin kullanıldığı. |
| 3. GraphRAG chatbot | Google Colab'da Python ile şu akış: soru → LLM (şemadan Cypher üretir) → Neo4j → LLM (sorgu sonucuna dayanan cevap). Her cevap, açık bir ilişkiden mi yoksa çıkarılmış bir ilişkiden mi geldiğini söyler. En az 5 soru tipiyle test edilir (varlık bilgisi, ilişki, yol bulma, listeleme, karşılaştırma); testlerin en az biri açık, en az biri çıkarılmış ilişkiye dayanır. | 2–3 test ayrıntılı gösterilir (üretilen Cypher, ham sonuç, cevap). LLM'in yanlış sorgu ürettiği durumlar ve nasıl düzeltildikleri yazılır. Tüm testlerin tablosu ekte yer alır. |
| 4. Sunum | Salı 8 Aralık, 10 dakika + soru-cevap. LPG → KG önce/sonra karşılaştırması ve chatbot'tan 2–3 soru-cevap (canlı ya da kayıt). | — |

**Teslim: Pazartesi 7 Aralık 23:59.** Grup başına tek paket teslim edilir:
- GitHub linki ve kodun nasıl çalıştırılacağını anlatan bir README
- Bütün CREATE ifadelerini içeren Cypher export dosyası (LPG, INSTANCE_OF bağlantıları, çıkarım)
- .ttl dosyası ve onu Neo4j'ye yükleyen kod
- Chatbot kodu (API anahtarı içermeden)
- 3–4 sayfalık PDF rapor: 6 bölüm, ek (varlık listesi, şema, tam TTL, prompt'lar, tam test tablosu) ve yapay zekâ kullanım notu
- Sunum dosyası

**Kararlar:**
- Konu: Yüzüklerin Efendisi. Grup: 3 kişi.
- Çalışma şekli hibrit: varlık listesini ve CREATE ifadelerini ekip yazar, Python kodunu Claude yazıp açıklar.
- LLM olarak yerel model (Ollama) kullanılacak. Bu yöntem ana odak; ölçerek optimize edeceğiz.

**Ortam:**
- Mac mini M4, 16 GB bellek; GPU'nun kullanabildiği kısım ~10–11 GB.
- Ollama 0.40 kurulu ve çalışıyor, henüz model indirilmemiş.
- Python 3.13, Docker, 70 GB boş disk.
- Bugün Cumartesi 5 Aralık; teslime ~2,5 gün var.

**Asıl hedef:** Teslimin yanında, üç kişinin de her adımı ve nedenini sunumda açıklayabilmesi.

## Anlamamız gereken 5 fikir

1. **LPG yalnızca gerçekleri saklar.** Veritabanı için `:Hobbit` ve `:Elf` birbirinden bağımsız iki kelimedir. "İkisi de bir karakter" bilgisi hiçbir yerde yazmaz.
2. **Ontoloji anlamı ekler.** Bu şema düzeyinde bir bilgidir: `Hobbit subClassOf Character` ya da "`MEMBER_OF` bir Character'dan bir Group'a gider" (domain/range).
3. **Çıkarım, kuralları uygulayıp yeni ilişkiler üretir** ve bunları `inferred: true` ile işaretler. Böylece hangi bilginin metinden, hangisinin kuraldan geldiği izlenebilir. Kural değişirse çıkarılmış ilişkiler silinip yeniden üretilir.
4. **Görev 1c'nin inceliği.** "Legolas'ın yol arkadaşları kim?" sorusu LPG'de de 2 adımlı bir sorguyla (aynı gruba üye olanlar) bulunabilir. Ama bu durumda kural sorguyu yazanın kafasındadır, grafta değil. Şemaya bakan bir chatbot `COMPANION_OF` diye bir ilişki göremez. "Bütün karakterleri listele" sorusu ise LPG'de hiç cevaplanamaz, çünkü hangi etiketin karakter olduğu hiçbir yerde yazmaz.
5. **GraphRAG / Text2Cypher.** LLM bilgi uydurmaz, yalnızca soruyu sorguya çevirir; cevap veritabanından gelen gerçeklere dayanır. Zayıf nokta sorgunun kendisidir: yanlış yön, var olmayan ilişki tipi, yanlış isim. Optimizasyonun hedefi bu hatalardır.

Sunumda fark yaratacak bir ek: RDFS'te domain/range aslında doğrulama değil çıkarım içindir. Açık dünya varsayımında "X MEMBER_OF Y ise X bir Character'dır" sonucu çıkarılır. Biz bunu kapalı dünya mantığıyla, denetim amacıyla kullanıyoruz; bu tür doğrulamanın standart aracı SHACL'dir. Bu konu raporun Tartışma bölümüne girer.

## Mimari

```
Soru ─► Yerel LLM (Ollama): Text2Cypher ─► Doğrulama (salt-okunur mu? EXPLAIN) ─► Neo4j AuraDB
              ▲   hata veya boş sonuç: hata mesajı geri verilir, en fazla 2 deneme  │
              └──────────────────────────────────────────────────────────────────┘
Sonuç ─► Kaynak etiketi kodla hesaplanır (açık / çıkarım / karışık) ─► Yerel LLM: sonuca dayalı cevap + kaynak cümlesi
```

- **Neo4j AuraDB Free (bulut).** Colab'daki notebook'un ve üç kişinin bilgisayarlarının aynı veritabanına erişmesi gerekiyor; Mac'teki yerel bir Neo4j'ye Colab'dan erişilemez. rdflib-neo4j Aura'da çalışıyor, n10s çalışmıyor.
- **Ollama, Mac'te ve Colab'da aynı modelle.** Ödev chatbot'un Colab'da çalışmasını istiyor. Notebook Colab'da Ollama'yı kurup aynı açık modeli T4 GPU'da çalıştırır; Mac'te ise yerel Ollama'ya bağlanır. Kod da model de aynı olduğu için sonuçlar karşılaştırılabilir. Geliştirme ve optimizasyon Mac'te yapılır (hızlı ve ücretsiz), teslimdeki çalıştırma Colab'da.
- **Kaynak etiketini kod belirler, LLM'e bırakılmaz.** Python, sorguda geçen ilişki tiplerine ve sorgunun döndürdüğü `inferred` sütununa bakar. "Bu cevap grafın çıkarım kuralıyla üretilen COMPANION_OF ilişkisine dayanıyor." gibi cümleyi cevaba kod ekler. Böylece "her cevapta kaynak belirtilsin" şartı her zaman sağlanır.
- **Gizli bilgiler.** Aura bağlantı bilgileri Mac'te `.env` dosyasında (gitignore'da), Colab'da Colab Secrets'ta durur. Repo public olduğu için koda hiç yazılmaz.

## Graf tasarımı (ekip sözleşmesi; ilk toplantıda kesinleşir)

Kaynak metin: Wikipedia'da *The Fellowship of the Ring* romanının özeti ve Kardeşlik üyelerini anlatan madde, toplam ~5 sayfa. Linkler `data/sources.md` dosyasına yazılır.

- **Etiketler = ontoloji sınıfları.** `Hobbit, Man, Elf, Dwarf, Maia, Wizard` sınıflarının hepsi `Character`'ın alt sınıfı. `Wizard ⊑ Maia` ile iki seviyeli bir hiyerarşi elde edilir. Bunlara `Place`, `Artifact` ve `Group` eklenir. Ödev "2–3 sınıf" diyor, ama her düğümün bir sınıfı olması gerektiği için 4 üst sınıf ve ırk alt sınıfları seçtik; gerekçesi raporda yazılır.
- **Düğümler (~25–30):**
  - Karakterler: Kardeşliğin 9 üyesi, Bilbo, Elrond, Galadriel, Saruman, Sauron, Gollum
  - Yerler: Shire, Bree, Weathertop, Rivendell, Moria, Lothlórien, Amon Hen, Isengard, Mordor, Mount Doom, Gondor
  - Eşyalar: One Ring, Sting, Andúril, Phial of Galadriel
  - Grup: Fellowship of the Ring
- **Özellikler:**
  - `name`
  - `aliases` (Strider, Sam, Merry, Pippin…): chatbot'un isimleri eşleştirmesine yardım eder
  - `race` veya `type`, `title`, kısa bir `description`
  - Yerlerde `type`: region, settlement veya mountain
- **İlişkiler (~40):**
  - `MEMBER_OF` (Character→Group)
  - `CARRIES`, `PREVIOUSLY_CARRIED` (Character→Artifact)
  - `FORGED_BY` (Artifact→Character), `FORGED_IN` (Artifact→Place)
  - `FROM`, `RULES` (Character→Place)
  - `LOCATED_IN` (Place→Place)
  - `ROUTE_TO {order}`: yolculuk sırası, Shire→Bree→Weathertop→Rivendell→Moria→Lothlórien→Amon Hen
  - `LEADS` (Character→Group)
  - `DIED_AT`, `FELL_AT`
- **domain/range tanımlanacak ilişkiler:** `MEMBER_OF`, `CARRIES`, `FROM`, `RULES`, `LOCATED_IN`, `COMPANION_OF`.
- **Ontoloji ile grafın eşleşmesi.** TTL'deki yerel adlar (`lotr#Hobbit`, `lotr#MEMBER_OF`) graftaki etiket ve ilişki tipleriyle birebir aynıdır. Yüklemeden sonra sınıf düğümlerine URI'deki `#` işaretinden sonraki kısım `name` olarak yazılır ve `INSTANCE_OF` bu ad üzerinden kurulur.
- **Çıkarım kuralları:**
  - **R1 `COMPANION_OF`** (ödevin önerisi): aynı gruba üye iki karakter yol arkadaşıdır. 9 üyeden 36 ilişki çıkar. İlişki simetrik olduğu için tek yönde saklanır (`a.name < b.name`) ve yönsüz sorgulanır.
  - **R2 RDFS alt sınıf çıkarımı:** `(n)-[:INSTANCE_OF]->(:Class)-[:subClassOf*1..]->(üst)` kalıbından `INSTANCE_OF (üst) {inferred:true}` üretilir. Bu kural ontolojinin kendisini kullanır ve "Gandalf bir Maia mı?", "Bütün karakterleri listele" gibi soruları mümkün kılar. Formüldeki "Ontoloji + Çıkarım" birleşimini en net bu kural gösterir.
- **Soru tipleri kapsanıyor mu:**
  - Varlık bilgisi: "Who is Gandalf?"
  - İlişki: "What is the relationship between Legolas and Gimli?" (çıkarılmış ilişki)
  - Yol bulma: "How can one get from Frodo to Mordor?" (PDF'teki örneğin kendisi)
  - Listeleme: "Which characters are members of the Fellowship?" (açık ilişki) ve "Which Maiar appear?" (çıkarılmış ilişki)
  - Karşılaştırma: "Who carries more artifacts, Frodo or Aragorn?"

## Repo yapısı

```
README.md             nasıl çalıştırılır (Aura kurulumu, Mac/Colab, adım sırası)
requirements.txt      neo4j, rdflib, rdflib-neo4j, ollama, python-dotenv, pandas, pyyaml
.env.example          NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD / OLLAMA_HOST / LLM_MODEL
data/                 sources.md, entities_relationships.md (düz liste)
cypher/               01_lpg · 02_instance_of · 03_domain_range_check · 04_inference · full_export.cypher
ontology/             build_ontology.py → lotr.ttl, load_ontology.py (rdflib-neo4j, uniqueness constraint dahil)
chatbot/              graphrag.py (pipeline), graphrag_chatbot.ipynb (Colab + Mac)
eval/                 questions.yaml (dev/test soruları + doğru Cypher), run_eval.py, results/
docs/                 learning-notes.md (Türkçe: ne yaptık, neden), ai-use-log.md
report/  slides/
```

## İş bölümü ve takvim

Roller (isimleri siz eşleyin): **A = Veri ve LPG**, **B = Ontoloji ve çıkarım**, **C = Chatbot ve değerlendirme**. Sunumdan önce herkes bir başkasının bölümünü anlatabilecek hale gelir.

**Cumartesi 5 Aralık (bugün)**
- Hep birlikte (45 dk):
  - Yukarıdaki şema sözleşmesini kesinleştirin.
  - Diğer iki kişiyi GitHub reposuna collaborator olarak ekleyin.
  - Biriniz AuraDB Free instance açsın ve bağlantı bilgilerini özelden paylaşsın. Parola yalnızca bir kez gösterilir, indirilen dosyayı saklayın.
- Claude:
  - Repo iskeletini, `requirements.txt` ve `.env.example` dosyalarını ve `docs/` klasörünü kurar; commit + push.
  - Aday modelleri indirmeye başlar.
  - Ontoloji ve pipeline iskeletlerini sözleşmeye göre yazar.
- A: Metni seçer, `entities_relationships.md` ve `01_lpg.cypher` dosyalarını yazar, Aura'da çalıştırıp sayıları doğrular. Claude gözden geçirir.
- B: Claude'un yazdığı `build_ontology.py` taslağı üzerinden ontolojiyi çalışır: hangi üçlü neyi anlatıyor.
- C: Mac'te Ollama ve pipeline'ı deneme sorularıyla çalıştırır.

**Pazar 6 Aralık**
- B:
  - TTL'i üretir ve `load_ontology.py` ile yükler.
  - Yükleyicinin ne oluşturduğunu inceler (`MATCH (n:Resource) RETURN n`).
  - `INSTANCE_OF` bağlantılarını kurar.
  - Domain/range denetimini çalıştırır: Claude sorguyu taslak olarak yazar, B açıklar. Çıkarımdan sonra bir kez daha çalıştırır, çünkü kuralın ürettiği ilişkiler de ontolojiye uymalı.
  - R1'i kendisi yazar (4 satır, işin kalbi), ardından R2.
  - Önce/sonra karşılaştırmasını çalıştırır ve ekran görüntülerini alır.
- A:
  - Görev 1'in cevaplarını (a–c) yazar.
  - `eval/questions.yaml` için ~24 soru ve her birinin doğru Cypher'ını hazırlar (veriyi en iyi A bilir).
  - Raporun 1. bölümünü yazar.
- C + Claude: Öğleden sonra model ve prompt deneyleri (aşağıda). Akşam **dondurma**: graf, model ve prompt bundan sonra değişmez.

**Pazartesi 7 Aralık**
- C: Final test setini Mac'te ve Colab'da (temiz runtime, "Run all") çalıştırır; test tablosunu çıkarır, demo kaydını yapar.
- Herkes:
  - Rapor: A 1. bölümü, B 2. bölümü, C 3. ve 4. bölümleri yazar; 5–6. bölümler, ek ve yapay zekâ notu birlikte.
  - Slaytlar, README ve `full_export.cypher`.
- **Teslim hedefi 20:00**, 23:59'a kadar tampon kalsın.

**Salı 8 Aralık:** Sabah süre tutarak prova (10 dk), ardından sunum. Aura bağlantısını sunumdan önce test edin; canlı demo bozulursa kayıt hazır olsun.

## Yerel modelle Text2Cypher optimizasyonu (ana odak)

**Aday modeller (16 GB'a sığanlar):**
- `qwen3:8b`: 16 GB Mac rehberlerinde en sık önerilen model; düşünme modu açılıp kapatılabiliyor.
- `qwen2.5-coder:7b`: kod odaklı.
- `tomasonjo/llama3-text2cypher-demo`: Text2Cypher için ince ayar yapılmış; eski ama referans olarak işe yarar.
- `qwen2.5-coder:14b`: bellek yeterse.

gpt-oss:20b ve 30B MoE modeller 16 GB'a rahat sığmıyor. İşe başlarken Ollama kütüphanesinde 14B'den küçük daha yeni bir model var mı diye bakılır; varsa en fazla biri eklenir.

**Değerlendirme seti:** ~24 soru, 6 tip (5 zorunlu tip + sınıf/ontoloji soruları). Her soru açık ya da çıkarılmış ilişki olarak etiketlenir ve ekibin yazdığı doğru Cypher ile eşleşir. Sorular dev (~8) ve test (~16) olarak ikiye ayrılır: prompt ve few-shot örnekleri yalnızca dev sorularıyla ayarlanır, rapordaki sayılar test sorularından gelir. Böylece prompt test sorularına ezberletilmemiş olur.

**Metrikler:**
- Üretilen sorgu hatasız çalışıyor mu?
- Sonuç doğru Cypher'ın sonucuyla aynı mı? (Satırlar değer kümesi olarak karşılaştırılır.)
- Kaynak etiketi doğru mu?
- Kaç denemede doğru sorguya ulaşıldı, ne kadar sürdü?

Yol sorularında ve cevabın kalitesinde ayrıca elle kontrol yapılır.

**Sırayla denenecek iyileştirmeler** (her biri test setinde ölçülür, fayda sağlamayan bırakılır):
1. Model karşılaştırması: sabit bir temel prompt'la 3–4 aday.
2. Sade ve yönlü şema: `(:Hobbit)-[:MEMBER_OF]->(:Group)` biçiminde, örnek değerlerle. Çıkarılmış ilişkiler ve `INSTANCE_OF`/`subClassOf` kullanımı ayrıca not edilir.
3. İsim kataloğu: graf küçük olduğu için bütün düğüm adları ve takma adlar prompt'a girer. Küçük modeller isim uydurmak yerine buradan kopyalar.
4. Few-shot örnekler: dev havuzundan, her soru tipinden 4–6 örnek.
5. Yapılandırılmış çıktı: Ollama'nın `format` parametresiyle `{"cypher": "..."}` JSON şeması ve `temperature 0`.
6. Doğrulama ve kendini düzeltme: yazma komutları reddedilir, sözdizimi `EXPLAIN` ile denetlenir, şemada olmayan etiket ve ilişki tipleri yakalanır. Hata veya boş sonuçta hata mesajı modele geri verilir, en fazla 2 tekrar.
7. Qwen3'ün düşünme modu açık ve kapalı (doğruluk ve süre karşılaştırması).

Opsiyonel: Aynı test seti bir bulut modeline sohbet arayüzünden elle sorulup "küçük yerel model ve büyük model" kıyaslaması yapılabilir; Tartışma bölümü için iyi malzeme olur.

Her deneyin sonucu `eval/results/` altına CSV olarak yazılır; raporun 4. bölümü ve ek 5 doğrudan buradan çıkar.

Mac notu: Model çalışırken Docker Desktop'ı kapatın, çünkü bellek ayırıyor. 14B denenirse `num_ctx` 8k ile sınırlanır.

## Doğrulama

- LPG: `:Resource` etiketi olmayan düğüm sayısı ≥ 15, `inferred` olmayan ilişki sayısı ≥ 20.
- Her LPG düğümünün en az bir `INSTANCE_OF` bağlantısı var; bağlantısız düğüm sorgusu 0 döner.
- Domain/range denetimi 0 ihlal verir. İhlal çıkarsa raporda açıklanır.
- `MATCH ()-[r {inferred:true}]->() RETURN type(r), count(*)` sorgusu R1 için en az 3 (beklenen 36), R2 için 0'dan büyük sonuç verir.
- `run_eval.py` test setinde 5 zorunlu tipin hepsini kapsar; en az bir açık ve bir çıkarılmış ilişki sorusu doğru cevaplanır; tablo dışa aktarılmıştır.
- Colab'da temiz bir runtime'da "Run all", Secrets ile uçtan uca çalışır.
- Repo: `git grep` ile parola veya bağlantı adresi sızıntısı yok. Bir ekip arkadaşı README'yi izleyerek temiz bir klondan her şeyi çalıştırabiliyor.
- Rapor 3–4 sayfa + ek; sunum 10 dakikayı aşmıyor.

## Sunumdan önce herkesin cevaplayabilmesi gerekenler

- LPG ile KG'nin farkı nedir? Bizim graftan somut bir örnek.
- 2 adımlı bir sorgu yazmak neden "çıkarım" ile aynı şey değil?
- `INSTANCE_OF` neden gerekli, isimler neden aynı olmak zorunda?
- `inferred: true` ne işe yarıyor? Kuralın ürettiği bilgiyi grafa yazmakla (materialization) sorgu anında hesaplamak arasındaki fark ne?
- RDFS'te domain/range aslında ne için var, biz neden denetim amacıyla kullandık?
- GraphRAG, vektör tabanlı RAG'dan nasıl ayrılıyor? Text2Cypher hangi hataları yaptı, nasıl düzelttik?
- Neden yerel model? Artıları (gizlilik, maliyet, çevrimdışı çalışma) ve eksileri (küçük modelin hataları, donanım sınırı) neler? Dev/test ayrımı neden önemli?

## Plan onaylanınca ilk yapacaklarım

1. Repo iskeletini kurmak (yukarıdaki yapı, README taslağı, `requirements.txt`, `.env.example`, `docs/learning-notes.md`, `docs/ai-use-log.md`), sonra commit + push.
2. `.venv` oluşturup paketleri yüklemek; aday modelleri `ollama pull` ile indirmek (~15–25 GB).
3. `ontology/build_ontology.py`, `chatbot/graphrag.py` ve `eval/run_eval.py` iskeletlerini sözleşmeye göre, her bölümün açıklamasıyla yazmak.
4. Sizden beklediklerim: Aura bağlantı bilgilerinin yerel `.env` dosyasına girilmesi; A'nın varlık listesi ve `01_lpg.cypher` taslağı.

## Kaynaklar

- rdflib-neo4j (kurulum, uniqueness constraint, Aura desteği): https://github.com/neo4j-labs/rdflib-neo4j
- Ollama'daki Text2Cypher modelleri: https://ollama.com/search?q=cypher
- 16 GB Mac'te hangi modellerin sığdığına dair rehberler: https://modelfit.io/blog/best-llm-macbook-air-m4-16gb/ , https://localaimaster.com/mac/best-llm-16gb-mac
