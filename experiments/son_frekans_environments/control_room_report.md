# SON FREKANS — Character Lock & Eski Radyo İstasyonu: Ana Kontrol Odası Raporu

**Branch:** `visual-style-experiments` (`experiments/son_frekans_environments/` altında izole; karakter asset'lerine ve ana motora dokunulmadı)
**Motor:** Mevcut Three.js + Canvas2D (`engine/look25d/runtime3d/look.js`) — harici AI görsel üretimi **kullanılmadı**.

## 1. Karakter Kilidi
- `experiments/son_frekans_environments/character_lock.json` ile **Aras**, **Mira** ve **Demir**'in tüm onaylanmış JSON dosyaları ve `son_frekans_cast_rig.js` modülü SHA-256 ile kilitlendi (`read-only`).

## 2. Kurulan Yeniden Kullanılabilir Mekân Sistemi
- **Ortak istasyon paleti:** `locations/radio_station/shared_station_palette.json` (gelecek 4 istasyon alanı da aynı palet ve malzeme dilini kullanacak)
- **Kontrol odası tanımı (reloadable):** `locations/radio_station/control_room.json` (oda sınırları, ön/orta/arka katmanlar, tekrar kullanılabilir prop konumları, karakter ölçek/anchor noktaları, 2 aydınlatma preset'i, 4 kamera açısı)
- **360° 3D Sahne Oluşturucu:** `shared/control_room_builder.js`
- **Tekrar kullanılabilir prop'lar:** Analog mikser konsolu (VU metre + fader'lar), vintage masa radyosu (nane ışıklı kadran), sıcak iç astarlı akrobat lamba, makara-bant (`reel-to-reel`) teyp, bant arşiv rafı, akustik duvar panelleri, gözetleme pencereli stüdyo kapısı, `ON-AIR` kutusu, yağmurlu 3 katmanlı şehir penceresi, patch-bay LED şeridi.

## 3. Render Testleri (`1080×1920` Kayıpsız PNG)
Toplu değerlendirme: `outputs/control_room/control_room_review_sheet.png`

| Kamera / Mod | Süre | Boyut | Durum |
|---|---|---|---|
| `establishing_night` (Geniş Plan + 3 Karakter) | `6.71 s` | `1659 KB` | **HAZIR** — Mira (`1.68 m`), Aras (`1.78 m`), Demir (`1.82 m`) doğru ölçekte ve kesilmeden tek kadrajda |
| `desk_medium_aras` (Orta Plan + Konsol + Radyo) | `6.48 s` | `1842 KB` | **HAZIR** — Yüz, ifade (`TEDİRGİN`), mikser ve radyo kadranı net |
| `reverse_angle_booth` (Ters Açı — Kapı + Bant Rafı) | `6.68 s` | `810 KB` | **İYİLEŞTİRME ADAYI** — Kapı ve pirinç kol net, anten temizlendi; ancak bant arşiv rafı karanlıkta/sağ sınır dışında kalıyor (özel raf dolgu ışığı ve `look_at.x` ayarı gerekir) |
| `broadcast_live_mood` (`CANLI YAYIN` / `ON-AIR`) | `6.61 s` | `1684 KB` | **HAZIR** — Geometri değişmeden yalnızca ışık preset'i değişimiyle kırmızı `ON-AIR` yayın gerilimi |

## 4. Sonraki Adım
Ana kontrol odası onayın sonrası sırayla diğer 4 istasyon alanına geçilecek:
1. Yayın ve kayıt odası
2. Eski kayıt arşivi
3. Koridor ve giriş
4. Binanın dış görünümü
