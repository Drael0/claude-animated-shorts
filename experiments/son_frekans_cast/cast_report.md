# SON FREKANS — Ana Karakter Tasarım Aşaması Raporu

**Branch:** `visual-style-experiments` (`experiments/son_frekans_cast/` altında izole; mevcut çalışan motor ve İterasyon 1–2 çıktıları korunmuştur.)
**Motor:** Mevcut Canvas2D parametrik rig (`shared/son_frekans_cast_rig.js`) — harici AI görsel üretimi **kullanılmadı**.

## Karakter Kadrosu Karşılaştırması

| Özellik | **Aras (23)** | **Mira (22)** | **Demir (54)** |
|---|---|---|---|
| Boy / Gövde | `1.78 m` · ince genç yetişkin (`lean_young_adult`) | `1.68 m` · zarif/dengeli (`slender_composed`) | `1.82 m` · geniş omuzlu teknisyen (`broad_heavy_technician`) |
| Yüz & Çene | Yontulmuş genç çene (`tapered_sculpted`) | Yumuşak oval-elmas (`soft_oval_diamond`) | Geniş, yorgun köşeli (`weathered_square`) |
| Saç & Yüz Detayı | Dağınık koyu saç + alın tutamı; hafif göz altı | Koyu kestane dalgalı omuz üstü bob | Kırçıllı geriye taranmış saç + kısa kırçıllı sakal, ince alın/göz altı çizgileri |
| Kıyafet & Palet | Zeytin-kömür iş ceketi (`#3D504B`) + koyu arduvaz iç tişört + göğüs cebi | Bordo-pas örgü hırka (`#6E4347`) + krem-kül boğazlı üst (`#CFC7B8`) | Kömür-arduvaz teknisyen yeleği/ceketi (`#38404A`) + toprak-gri flanel (`#6D6252`) + cep |
| Kol Simetrisi (L1/L2) | `104 / 64` (kilitli eşit) | `96 / 60` (kilitli eşit) | `110 / 68` (kilitli eşit) |

## Üretilen Kalıcı Varlıklar (`experiments/son_frekans_cast/characters/`)
Her karakter için aynı modüler yapı oluşturuldu: `identity.json`, `appearance.json`, `proportions.json`, `materials/palette.json`, `rig/rig_config.json`, `expressions/manifest.json`, `poses/manifest.json`, `references/asset_manifest.json` + **4 PNG üretim sayfası**:
- **Turnaround (4 açı):** Önden, Üç Çeyrek, Yandan, Arkadan (temiz arka görünüm, önden taşan düğme/yaka yok)
- **Yüz İfadeleri (9):** Nötr, Mutlu, Üzgün, Şaşkın, Korkmuş, Şüpheci, Öfkeli, Tedirgin, Düşünceli
- **Beden Dili (7 poz):** Ayakta, Oturma, Yürüme, Konuşma, Dinleme, Uzanma, Ani Tepki
- **Animasyon Hazırlığı:** Göz kırpma (`blink`), bakış yönü (`gazeX/gazeY`), konuşma viseme (`mouthOpen`), baş eğimi (`headTiltDeg`), nefes (`breath`) ve yürüme fazı (`walkPhase`)

## Kalite ve Tutarlılık Doğrulamaları
- `Path2D` güvenli kırpma ile yüz, saç ve gövdede **sıfır fazladan çizgi**.
- Doğal, gevşek kol duruşu (iki kol uzunluğu her karakterde birebir eşit), yan görünümde ön kol/el görünürlüğü.
- Öfkeli ve şüpheci kaş yönleri ile abartısız/olgun ağız açıklığı doğrulandı (`cast_aras_expressions.png`, `cast_mira_expressions.png`, `cast_demir_expressions.png`).
- **Ortak 3 karakter kadro görüntüsü:** `outputs/son_frekans_cast_lineup.png`.
