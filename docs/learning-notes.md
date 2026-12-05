# Öğrenme Notları: Ne yaptık, neden yaptık?

Bu dosya ekibin ortak "anlama defteri". Her adımda ne yaptığımızı, neden öyle yaptığımızı ve
nasıl doğruladığımızı yazıyoruz. Sunumdan önce üçümüzün de bunu baştan sona anlatabilmesi hedef.

## 1. Büyük resim

Ödevin formülü: **LPG + Ontoloji + Çıkarım = Bilgi Grafiği (KG)**. Üstüne de bir GraphRAG chatbot kuruyoruz.

```
Katman 3  GraphRAG chatbot   soru → (yerel LLM) Cypher → Neo4j sonucu → (yerel LLM) cevap + kaynak cümlesi
Katman 2  Çıkarım            R1: COMPANION_OF, R2: üst sınıf üyeliği     → inferred: true
Katman 1  Ontoloji (RDFS)    sınıflar, alt sınıf hiyerarşisi, domain/range ← düğümlere INSTANCE_OF ile bağlı
Katman 0  LPG                düğümler, etiketler, özellikler, ilişkiler (kaynak metinden)
```

Her katman bir alttakinin cevaplayamadığı bir soruyu cevaplanabilir hale getiriyor:

| Soru | LPG | + Ontoloji | + Çıkarım |
|---|---|---|---|
| Frodo hangi gruba üye? | ✔ (`MEMBER_OF` yazılı) | ✔ | ✔ |
| Bütün karakterleri listele | ✘ (hangi etiketin karakter olduğu yazmıyor) | Sorguda `subClassOf*` yürüyerek ✔ | ✔ (`INSTANCE_OF Character` doğrudan var) |
| Legolas'ın yol arkadaşları kim? | ✘ (`COMPANION_OF` ilişkisi yok) | ✘ | ✔ (R1 üretti) |

## 2. Adım adım

### 2.1 LPG: `cypher/01_lpg.cypher` (A)
- **Ne:** Kaynak metindeki varlıklar düğüm, aralarındaki bağlar ilişki olarak yazılır. Her düğümün bir etiketi (`:Hobbit`, `:Place`…) ve özellikleri (`name`, `aliases`, `description`…) var.
- **Neden etiketler sınıf adlarıyla birebir aynı:** 2. adımda düğümleri ontolojideki sınıflara isim üzerinden bağlıyoruz. `:Hobbit` etiketi `lotr:Hobbit` sınıfıyla eşleşmeli.
- **Bu aşamadaki sınır:** LPG için `:Hobbit` ve `:Elf` iki bağımsız kelimedir; ikisinin de karakter olduğunu bilmez. Sadece yazılanı bilir.
- **Doğrulama:** `:Resource` olmayan düğüm sayısı ≥ 15, ilişki sayısı ≥ 20.

### 2.2 Ontoloji: `ontology/build_ontology.py` → `ontology/lotr.ttl`
- **Turtle (.ttl)**, RDF üçlülerini (özne – yüklem – nesne) yazmanın okunaklı bir biçimi. Örneğin:
  ```turtle
  lotr:Hobbit a rdfs:Class ; rdfs:subClassOf lotr:Character .
  lotr:MEMBER_OF a rdf:Property ; rdfs:domain lotr:Character ; rdfs:range lotr:Group .
  ```
  İlk satır: "Hobbit bir sınıftır ve Character'ın alt sınıfıdır." İkinci satır: "MEMBER_OF bir ilişkidir; bir Character'dan bir Group'a gider."
- **rdflib**, Python'da bu üçlüleri oluşturup Turtle olarak kaydettiğimiz kütüphane. Sınıflar ve ilişkiler betiğin başındaki iki sözlükte (`CLASSES`, `PROPERTIES`) duruyor; şema değişirse yalnızca orası değişir.
- **Hiyerarşimiz:** `Hobbit, Man, Elf, Dwarf, Maia ⊑ Character`, `Wizard ⊑ Maia` (iki seviye), ayrıca `Place`, `Artifact`, `Group`.

### 2.3 Ontolojiyi Neo4j'ye yüklemek: `ontology/load_ontology.py` (rdflib-neo4j)
- rdflib-neo4j, RDF üçlülerini Neo4j'deki düğüm ve ilişkilere çevirir:
  - her kaynak (`lotr:Hobbit`, `lotr:MEMBER_OF`…) `uri` özelliği olan bir `:Resource` düğümü olur;
  - `rdf:type` etikete dönüşür: sınıflar `:Class`, ilişki tanımları `:Property` etiketi alır;
  - iki kaynak arasındaki üçlü bir ilişki olur: `rdfs:subClassOf` → `:subClassOf`, `rdfs:domain` → `:domain`, `rdfs:range` → `:range`;
  - değeri metin olan üçlü özellik olur (`rdfs:label` → `label`).
- **Neden önce bir kısıt (constraint) oluşturuluyor:** rdflib-neo4j her URI için tek bir düğüm olmasını şart koşuyor (`:Resource(uri)` benzersiz).
- **Neden n10s değil:** Ödev rdflib-neo4j'yi zorunlu tutuyor, ayrıca n10s Aura'da çalışmıyor.

### 2.4 INSTANCE_OF: `cypher/02_instance_of.cypher`
1. Her ontoloji düğümüne URI'nin `#` işaretinden sonraki kısmı `name` olarak yazılır (`…lotr#Hobbit` → `Hobbit`).
2. Her graf düğümünün etiketi, aynı adlı sınıf düğümüne `INSTANCE_OF` ile bağlanır.
- **Neden:** Veri katmanını (Frodo) şema katmanına (Hobbit sınıfı) bağlayan köprü bu. Köprü olmadan ontoloji grafta asılı duran ayrı bir ada olur.

### 2.5 Domain/range kontrolü: `cypher/03_domain_range_check.cypher`
- Her ilişki tipi için ontolojide yazan domain ve range alınır. O tipteki her ilişkinin başlangıç düğümü domain sınıfının, bitiş düğümü range sınıfının örneği mi diye bakılır.
- `-[:subClassOf*0..]->` kalıbı alt sınıfları da sayar: Frodo bir `Hobbit`, `Hobbit ⊑ Character`, dolayısıyla `MEMBER_OF`'un domain'i olan `Character` şartını sağlar.
- **İnce nokta (sunumda fark yaratır):** RDFS'te domain/range aslında bir kısıt değil, bir çıkarım kuralıdır. Açık dünya varsayımında "X MEMBER_OF Y ise X bir Character'dır" sonucu çıkarılır. Biz bunu kapalı dünya mantığıyla kontrol olarak kullanıyoruz; bu işin standart aracı SHACL.

### 2.6 Çıkarım: `cypher/04_inference.cypher`
- **R1 `COMPANION_OF` (B yazıyor):** Aynı gruba üye iki karakter yol arkadaşıdır. Simetrik olduğu için her çift tek yönde saklanır, sorgularda yönsüz eşleşir.
- **R2 alt sınıf çıkarımı (RDFS kuralı rdfs9):** `n INSTANCE_OF C` ve `C subClassOf* D` ise `n INSTANCE_OF D`. Gandalf `Wizard` olarak girildi; R2 ile `Maia` ve `Character` üyelikleri de grafa yazılıyor.
- **Neden `inferred: true` ve `rule`:** Hangi bilginin metinden, hangisinin kuraldan geldiğini izleyebilmek (provenance) için. Chatbot da cevabın kaynağını buradan söylüyor. Kural değişirse `MATCH ()-[r {inferred:true}]->() DELETE r` ile hepsi silinip yeniden üretilebilir.
- **Materialization:** Çıkarılan bilgiyi grafa yazıyoruz (sorgu anında hesaplamak yerine). Artısı: sorgular basit ve hızlı olur, bilgi şemada görünür. Eksisi: veri değişince kuralı yeniden çalıştırmak gerekir.
- **2 adımlı sorgu neden çıkarımla aynı şey değil:** "Aynı gruba üye olanlar" sorgusunu LPG'de de yazabilirdik, ama o zaman kural sorguyu yazanın kafasında kalır. Şemaya bakan bir chatbot ya da başka bir kullanıcı `COMPANION_OF` diye bir bilgi göremez. Çıkarımdan sonra bilgi grafın kendisinde durur.

### 2.7 Chatbot: `chatbot/graphrag.py` (+ `prompts.py`, `fewshot.yaml`)
Bir sorunun yolculuğu:
1. **Şema veritabanından okunur** (`load_schema`): etiketler ve özellikleri, yönleriyle ilişki kalıpları, hangi ilişkilerin çıkarıldığı, sınıf hiyerarşisi ve bütün varlık adlarıyla takma adları. Elle yazılmadığı için graf değişince prompt kendiliğinden güncellenir.
2. **Text2Cypher:** Yerel LLM'e şema, kurallar ve birkaç örnek soru-sorgu çifti (few-shot) verilir. Model `{"cypher": "..."}` biçiminde JSON döndürmeye zorlanır (Ollama `format`), `temperature` 0'dır.
3. **Doğrulama ve çalıştırma:** Sorgu yazma komutu içeriyorsa veya şemada olmayan bir etiket ya da ilişki tipi kullanıyorsa reddedilir, sözdizimi `EXPLAIN` ile denetlenir ve sorgu salt-okunur bir işlemde çalışır. Hata çıkarsa ya da sonuç boşsa sorun modele geri anlatılır ve en fazla 2 kez düzeltmesi istenir.
4. **Kaynak (provenance) kodla belirlenir:** Dönen `inferred` bayraklarına, yalnızca kuralla üretilen ilişki tiplerine (`COMPANION_OF`) ve sorgudaki sınıflara bakılır. Sonuç açık, çıkarım ya da karışık olarak etiketlenir. Bu işi LLM'e bırakmıyoruz, çünkü kod her seferinde doğru söyler.
5. **Cevap:** LLM yalnızca dönen satırlara dayanarak 1–3 cümle yazar; sonuçta olmayan arka plan bilgisi eklemesi yasak. Kaynak cümlesini cevabın sonuna kod ekler.

### 2.8 Değerlendirme: `eval/run_eval.py`
- Her sorunun ekipçe yazılmış doğru (gold) bir Cypher'ı var. Chatbot'un sorgusunun sonucu, bu sorgunun sonucuyla karşılaştırılır.
- **Dev/test ayrımı:** Prompt'u ve örnekleri dev sorularına bakarak iyileştiriyoruz; rapordaki sayılar ise hiç bakmadığımız test sorularından geliyor. Böylece prompt'u sorulara ezberletmiş olmuyoruz.
- **Metrikler:** sorgu çalıştı mı (`ran`), aynı satırlar mı döndü (`exact`), doğru değerlerin ne kadarı bulundu (`recall`), kaynak etiketi doğru mu (`prov_ok`), kaç denemede bulundu (`attempts`), ne kadar sürdü.
- **`exact` neden fazla sütuna izin veriyor:** Satır sayısı aynı olmalı ve her gold satırının değerleri, chatbot'un farklı bir satırında bulunmalı. Fazladan sütun hata sayılmıyor, çünkü gold sorgunun hangi sütunları döndürdüğü keyfi. "Who is Gandalf?" sorusuna adının yanında ırkını da döndürmek yanlış değil. İlk denemede katı eşitlik kullandığımız için doğru cevaplar 0 almıştı.
- **Deneyler:** önce model karşılaştırması, sonra her iyileştirmeyi tek tek kapatıp açarak (`--no-catalog`, `--no-fewshot`, `--no-json`, `--think`) etkisini ölçmek.

## 3. Sözlük

| Terim | Anlamı |
|---|---|
| LPG (Labeled Property Graph) | Düğümler, etiketler, özellikler ve tipli ilişkilerden oluşan graf; Neo4j'nin veri modeli |
| Ontoloji | Bir alandaki kavramların (sınıfların) ve aralarındaki ilişkilerin biçimsel tanımı |
| RDF / RDFS | Bilgiyi üçlülerle anlatan standart / sınıf ve ilişki tanımlamak için onun sözlüğü |
| Turtle (.ttl) | RDF üçlülerini yazmanın okunaklı bir dosya biçimi |
| `rdfs:subClassOf` | "Her Hobbit bir Character'dır" türünden alt sınıf ilişkisi |
| `rdfs:domain` / `rdfs:range` | Bir ilişkinin hangi sınıftan başlayıp hangi sınıfa gittiği |
| Çıkarım (inference) | Var olan bilgiden kurallarla yeni bilgi üretmek |
| Materialization | Çıkarılan bilgiyi grafa kalıcı olarak yazmak |
| Provenance | Bir bilginin nereden geldiği (metin mi, kural mı) |
| Text2Cypher | Doğal dil sorusunu Cypher sorgusuna çevirmek |
| GraphRAG | LLM'in cevabını bir graf veritabanından getirilen bilgiye dayandırması |
| Few-shot | Prompt'a birkaç örnek soru-cevap çifti koyarak modele kalıbı göstermek |
| Ollama | Açık modelleri yerelde (Mac'te veya Colab'da) çalıştıran araç |

## 4. Sunumdan önce herkesin cevaplayabilmesi gerekenler

- LPG ile KG'nin farkı nedir? Bizim graftan somut bir örnek. *(Bkz. 1. bölümdeki tablo.)*
- 2 adımlı bir sorgu yazmak neden "çıkarım" ile aynı şey değil? *(2.6)*
- `INSTANCE_OF` neden gerekli, isimler neden aynı olmak zorunda? *(2.4)*
- `inferred: true` ne işe yarıyor? Materialization ile sorgu anında hesaplamanın farkı ne? *(2.6)*
- RDFS'te domain/range aslında ne için var, biz neden kontrol amacıyla kullandık? *(2.5)*
- GraphRAG vektör tabanlı RAG'dan nasıl ayrılıyor? Text2Cypher hangi hataları yaptı, nasıl düzelttik? *(2.7, değerlendirme sonuçları)*
- Neden yerel model? Artıları (gizlilik, maliyet, çevrimdışı çalışma) ve eksileri (küçük modelin hataları, donanım sınırı). Dev/test ayrımı neden önemli? *(2.8)*
