# SON FREKANS — Visual Style Test: Iteration 2 Teknik Raporu

**Branch:** `visual-style-experiments` (İterasyon 1 ve mevcut çalışan motor dosyalarına dokunulmadı; tüm yeni çalışma `experiments/son_frekans_v2/` altında izole)
**Çözünürlük / Format:** `1080×1920` (9:16), kayıpsız PNG (`2143.1 KB`, `8.55 sn`), sıfır metin/logo/filigran
**Motor:** Mevcut Three.js + Canvas2D (`engine/look25d/runtime3d/look.js`) — harici AI görsel üretimi **kullanılmadı**.

## Üretilen Dosyalar ve Yeniden Yüklenebilir Sahne Verileri
- Karakter kimliği v2: `experiments/son_frekans_v2/aras_character_sheet_v2.json`
- Yeni karakter rig'i: `experiments/son_frekans_v2/aras_rig_v2.js`
- Yeni 3D sahne modülü: `experiments/son_frekans_v2/son_frekans_scene_v2.js`
- Konfigürasyon: `experiments/son_frekans_v2/config_iter2_hybrid.json`
- Çıktı PNG: `experiments/son_frekans_v2/outputs/son_frekans_iter2_hybrid.png`
- Karşılaştırma: `experiments/son_frekans_v2/outputs/son_frekans_iter1_vs_iter2.png`

Sahne `?config=/exp2/config_iter2_hybrid.json` ile aynı kamera (`fov: 52`, `pos: [0.10, 1.40, 2.86]`, `look_at: [0.12, 1.12, -0.45]`), aynı karakter transform'u (`[-0.28, 0.0, -0.74]`) ve ışık kurulumuyla doğrudan animasyona devam ettirilebilir.

## B + C + A Sentezi (Özgün Görsel Dil)

| Kaynak Yaklaşım | Alınan Özellik | İterasyon 2'de Nasıl Uygulandı? |
|---|---|---|
| **B — Scavengers Reign** (%42) | Karakter ve çevre okunaklılığı, katmanlı 2D sahne tasarımı | Açık defter, seramik kupa, kaset, mikrofon standı, 3 katmanlı yağmurlu şehir silüeti, sıcak/soğuk pencereler, yontulmuş çene-elmacık kemiği anatomisi, dikilmiş ceket cebi/kıvrımları ve ön plan kablo detayları. |
| **C — Angel's Egg** (%33) | Resimsel arka plan, tekinsiz atmosfer ve dikey kompozisyon | Duvar ve ahşap yüzeylerde boyamsı wash + ince kömür tarama (hatching), pencere arkasında soluk sis/ay ışığı perdesi, yüksek dikey pencere kayıtları ve kontrollü film greni (`0.036`). |
| **A — Interface** (%25) | Kontrollü ışık, koyu alan disiplini ve yüksek kontrast | Masa lambasından sıcak key light (`#F5BC68`) ile radyodan gelen soğuk nane-camgöbeği dial parlamasının (`#86E2CD`) yüz, omuz ve masa üzerindeki keskin ama yumuşatılmış çift-sıcaklık kontrastı. |

## İterasyon 1 Eksiklerinin Giderilme Durumu
1. **Alt üçte birlik siyah boşluk:** Giderildi. Masa ön kenarına pah (`desk_bevel`), pirinç kulplu çekmeceler, sarkan mikrofon kablosu, alt stüdyo patch-bay LED şeridi ve yumuşak `desk_front_bounce` ışığı eklendi.
2. **Lamba başlığının siyah üçgen görünümü:** Giderildi. Konik abajurun içine sıcak yansıtıcı astar (`BackSide`, `#E8B86A`) eklendi.
3. **Yuvarlak/basit vektör kafa:** Giderildi. `aras_rig_v2.js` ile Aras'ın kimliği korunarak daha keskin çene hattı, elmacık düzlemi, burun köprüsü gölgesi, üst göz kapağı kıvrımı, kısık tedirgin bakış ve katmanlı saç tutamları eklendi.
4. **Radyo sağ kenarının kadrajdan kesilmesi:** Giderildi (`fov: 52`, `z: 2.86`).
5. **Kalan dürüst sınır (İterasyon 3 adayı):** Ayrı ön plan sağ el katmanı (`fgHandMesh`) radyo önündeki Z-clipping'i engellese de kamera açısında ceket kolunun ucuyla hafif hizalama dikişi bırakıyor; uzun vadede bu tür etkileşimler için otomatik 3D→2D bilek projeksiyonu (anchor sync) eklenmesi gerekir. Ayrıca gerçek shadow map hâlâ motor seviyesinde kapalıdır.
