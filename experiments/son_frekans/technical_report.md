# SON FREKANS — Üç Sinematik Animasyon Stili Teknik Raporu

**Branch:** `visual-style-experiments` (mevcut çalışan dosyalara dokunulmadı; tüm deney `experiments/son_frekans/` altında izole)
**Çözünürlük / Format:** `1080×1920` (9:16), kayıpsız PNG, sıfır metin/altyazı/logo/filigran
**Motor:** Mevcut Three.js + Canvas2D (`engine/look25d/runtime3d/look.js`) — harici AI görsel üretimi **kullanılmadı**.

## Üretilen Dosyalar ve Yeniden Yüklenebilir Sahne Verileri
- Ortak karakter kimliği: `experiments/son_frekans/aras_character_sheet.json`
- Ortak karakter rig'i: `experiments/son_frekans/aras_rig.js`
- Ortak 3D sahne modülü: `experiments/son_frekans/son_frekans_scene.js`
- Render scripti: `experiments/son_frekans/render_son_frekans.mjs`
- **A — Interface:** `config_A_interface.json` → `outputs/son_frekans_A_interface.png` (`1203.4 KB`, `7.65 s`)
- **B — Scavengers Reign:** `config_B_scavengers.json` → `outputs/son_frekans_B_scavengers_reign.png` (`2399.8 KB`, `8.30 s`)
- **C — Angel's Egg:** `config_C_angels_egg.json` → `outputs/son_frekans_C_angels_egg.png` (`2423.0 KB`, `8.26 s`)
- Yan yana karşılaştırma: `outputs/son_frekans_ABC_comparison.png`

Her sahne `?config=/exp/config_*.json` parametresiyle `look.js` üzerinden aynı kamera (`fov: 52`, `pos: [0.06, 1.46, 2.75]`, `look_at: [0.10, 1.18, -0.58]`), aynı karakter transform'u (`[-0.22, 0.0, -0.78]`) ve aynı ışık konumlarından yeniden yüklenip animasyona devam ettirilebilir.

## Karşılaştırmalı Değerlendirme

1. **Hangi yaklaşım mevcut motorumuzda daha başarılı?**
   - **A (Interface)** mevcut motorun en güçlü olduğu alanı (yüksek kontrast, temiz düz yüzeyler, güçlü rim light ve sade silüet) doğrudan kullanıyor; yapay görünmeden stilize ve bilinçli bir sanat yönetimi hissi veriyor.
   - **B (Scavengers Reign)** hikâye anlatımı ve mekân canlılığı açısından en zengin kareyi veriyor (yağmurlu sıcak pencereli şehir, masa prop'ları, katmanlı renkler).
   - **C (Angel's Egg)** atmosfer ve duygu bakımından çok etkili; ancak resimsel fırça/tarama dokusunun şu anki Canvas2D `brush()`/çizgi katmanı elle boyanmış suluboya/guaj seviyesine henüz yaklaşmıyor.

2. **Hangisinde karakter kimliği daha iyi korunuyor?**
   - Üçünde de aynı `aras_character_sheet.json` ve `aras_rig.js` kullanıldığı için kimlik (saç tutamı, kaş, bakış yönü, duruş, ceket) birebir korunuyor. En net okunurluk **A (Interface)** ve **B (Scavengers Reign)** çıktılarında (sıcak–soğuk kenar ışığı kontrastı sayesinde).

3. **Hangisinde mekân ve derinlik daha iyi?**
   - **B (Scavengers Reign)**: yağmurlu şehirdeki sıcak nokta ışıklar, pencere yansımaları, masa üstü defter/kaset ve daha belirgin derinlik ayrımı sayesinde katmanlı bir 3D kontrol odası hissi veriyor.

4. **Hangisi video animasyonuna dönüştürülmeye daha uygun?**
   - **A (Interface)** ve **B (Scavengers Reign)**. A en düşük dosya boyutu (`1.2 MB`) ve en temiz yüzeylerle H.264 sıkıştırmasında sıfır "line boiling" üretir. B daha zengin ama yüksek frekanslı yağmur/doku nedeniyle biraz daha dikkatli sıkıştırma ister.

5. **Hangi yaklaşımın üretim maliyeti daha yüksek?**
   - Tek kare CPU SwiftShader render süresinde fark küçük (`7.65 s` → `8.30 s`), ancak dosya boyutu ve sanat/asset hazırlık maliyeti açısından **C (`2.42 MB`, resimsel doku/tarama)** ve **B (`2.40 MB`, prop + doku yoğunluğu)**, **A (`1.20 MB`)**'dan yaklaşık **2 kat** ağır. Gerçek video üretiminde en yüksek emek/asset maliyeti **B**'de.

6. **Üç testte de tekrarlanan sistem eksikleri (Dürüst Gözlemler)**
   - **Alt üçte birlik alan (`desk_front`) aşırı karanlık ve boş:** Dikey `9:16` kadrajın yaklaşık `%25–28`'i koyu/düz masa ön yüzeyinde kayboluyor; öne çekilmiş kablo, kontrol anahtarı veya yansıtılmış hafif zemin ışığı eklenmeli.
   - **El–nesne derinlik sırası (2D düzlem sınırı):** Aras'ın sağ eli radyo kutusunun kenarında 2D düzlem ile 3D kutu kesişiminden dolayı kısmen radyonun *arkasında* kalıyor. Etkileşimlerde ön katman el/önkol mesh'i veya yakın plan (`detail_closeup`) gerekiyor.
   - **Karakter silüetinin anatomi sınırı:** Renk, ışık ve doku değişse de üç yaklaşım aynı yuvarlak başlı 2D vektör oranını paylaşıyor. Gerçek *Scavengers Reign* veya *Angel's Egg* estetiği için ayrı çizim/oran profilleri (`head_shape`, `anatomy_profile`, `brush_outline`) motor seviyesinde tanımlanmalı.
   - **Gerçek volumetrik ışık ve gölge eksikliği:** Lamba konisi yumuşatılmış billboard düzlemi olarak çözüldü; gerçek shadow map ve volumetrik saçılım (god rays) hâlâ eksik.
   - **Tek kare render'da lamba kabı (shade) içi gölgelendirme:** Konik `ConeGeometry` bazı açılarda düz siyah üçgen gibi okunuyor; iç yüzey sıcak yansıma (emissive lining) ve daha kalın çerçeve gerekir.
