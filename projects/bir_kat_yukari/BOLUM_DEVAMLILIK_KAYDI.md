# Bir Kat Yukarı — Bölüm & Final Devamlılık Kaydı

Bu dosya seri boyunca **her bölümde ne olduğunu ve özellikle son sahnenin nasıl bittiğini** kaydeder. Yeni bir bölüm üretilmeden önce bu dosya ve `series_bible.json` mutlaka kontrol edilir.

- **Aktif Üretim Hattı:** Saf **V4.3 Canvas 2D** (`/home/antigravity/bir-kat-yukari-v4-3/v43_engine_core.js`)
- **Aktif Branch:** `engine-v6-25d-series-memory`
- **Anlatıcı:** Tek ana anlatıcı (`elevenlabs_liam_tr_v4`) — diğer karakter replikleri aynı ses + hafif ortam/reverb filtresiyle aktarılır.
- **Altyazı:** `tr-TR` (`toLocaleUpperCase('tr-TR')`), `ctx.textAlign = 'left'`, kelime vurgulu.
- **Değişmez Render Kuralları:** `1080×1920`, `30 fps`, `crf 23`, `-tune animation`, `AAC 192 kbps`, `rot: 0`, `fade: 0`, `neck_mode: 'none'`, komik büyük `"O"` ağız yok, kapanış `end_card` **yok**, gerçek stok CC0 SFX (`sub_bass_impact` ve `room_tone` **kullanılmaz**).

---

## Kilitli Karakterler & Ortak Asset'ler (1:1 Zorunlu)

| Varlık | Birebir Referans / Görsel Kural |
|---|---|
| **Mert** | Ten `#F0DAC0`, saç `#4A3224`, petrol mavisi ceket `#2D6B75`, uyku üstü `#6F7F90`, pantolon `#2C303D`, boyun çıkıntısı yok |
| **Apartman Görevlisi** | Ten `#E0C3A4`, kırçıllı saç `#6E6A66` (`parted`), bıyıklı, yelek `#5A554A`, gömlek `#B9B2A2` |
| **Bölüm 1 Telefon Fotoğrafı & UI (EP1 = EP2)** | `shared_assets/photo_6b_ep1_screen_clean.png` (`584×760`, `2×`, EP1'in kendi `drawPhonePOV()` çıktısı; silüetsiz yedek: `photo_6b_ep1_screen_clean_nosil_backup.png`). Telefon çerçevesi `324×572` (`translate(W/2, H*0.44)`), üst çubukta `08:42` solda + pil sağda + ortada `Dün Gece • 02:13`, alt video ilerleme çubuğu **yok** (yalnızca ince gösterge çizgisi). Sol kapı kenarındaki silüet ana resme **ince/gizli (`alpha: 0.42`)** işli; EP2 açılışı sabit `1.0x`, inceleme anında silüete `1.0x → 3.25x` yakınlaşma. |
| **Yatak Odası Geometrisi (EP1 = EP2 = EP3)** | Pencere `74,118,178×250` + tül perde, sağ raf `310,176,104×12`, altın kulplu komodin + lamba `398,496`, mavi yatak `74,558,314×178`. Gündüz (EP1/EP2) sıcak krem; gece (EP3) ay ışıklı mavi pencere + yanan sıcak lamba. |
| **1998 Çerçeveli Fotoğraf Arkası (EP2 = EP3)** | Yatay ahşap çerçeve `412×320` (`#4A3220`), koyu fon `#1D1916`, eskitilmiş karton `#D8CBB0`, `-2°` eğik serif el yazısı `“Yedinci kata ilk kez çıkan kişi sen değilsin.” — 1998`. (Ayrı çizgili kağıt **değil**.) |
| **14.03.1984 Fotoğrafı (EP3)** | Sepya border içinde Mert'in yüzü, kırmızı damga `14.03.1984`. |
| **02:13 / 6B Kağıt Notu (EP3)** | Kahverengi defter kapağı üzerinde küçük sarımsı yırtık kağıt: `02:13` / `6B`. |
| **Daire Numarası** | Mert'in katında **6B**, komşu **6A**; asansörün fazladan çıktığı kat **7** (kırmızı gösterge). |

### Yeni Bölüm Üretmeden Önce Zorunlu Kontrol Listesi
1. Önceki bölümün **son sahne nesnelerini** (telefon ekranı, çerçeve, not kağıdı, kıyafet, kapı durumu) doğrudan önceki bölümün **gerçek render kodundan/karesinden** al; yeniden baştan çizme.
2. Tekrar kullanılan **mekânların** (yatak odası, koridor, bodrum, asansör) geometrisini ve mobilya konumlarını birebir kopyala; yalnızca zaman/ışık tonunu değiştir.
3. Fotoğraf/ekran içi gizli detaylar (ör. silüet) varsa **ana resme** kalıcı işle; sonraki bölümde sonradan beliren yapay katman ekleme.
4. Video ilerleme çubuğu gibi yanıltıcı UI elemanları koyma; sabit fotoğraf sahnelerinde yalnızca anlatı gerektiriyorsa hedefli yakınlaşma yap.
5. Bölüm bittiğinde **özellikle son sahneyi ve yeni kilitli asset'leri** bu dosyaya ekle.

---

## Bölüm 1 — Final Kaydı (Onaylı Referans: V4.3)
- **Video:** `bir_kat_yukari_v4_3_FINAL_90s.mp4` (`540×960`, `30 fps`, `90.57 sn`)
- **Proje:** `/home/antigravity/bir-kat-yukari-v4-3/` (`episode1_v43.html`, `v43_engine_core.js`, `render_v43.mjs`)
- **Bölümde Ne Oldu?**
  1. Mert eski apartmanın asansörüne biner; düğmeler sararmış, ayna çatlamıştır.
  2. 6. kata basar ama asansör kırmızı `7` göstererek fazladan bir kat yukarı çıkar.
  3. 7. katta koridora çıktığında kendi dairesi `6B`'nin altından soğuk mavi ışık ve TV sesi gelir.
  4. Kapı aralığından içeride koltukta oturan kendi doppelgänger'ını görür; yüzü tekinsizce gülümser ve *"Bu sefer asansöre binme"* der.
  5. Mert arkasını döndüğünde asansör kapıları kırmızı `7` göstergesiyle kapanır.
- **SON KISIM / KAPANIŞ DURUMU (Bölüm 2'ye devreden):**
  - **Konum:** Mert'in yatak odası (`bedroom_morning`), uyku kıyafeti (`sleep_top: #6F7F90`).
  - **Saat:** Sabah `08:42`.
  - **Elindeki / Aktif Nesne:** Telefon (`phone`).
  - **Kapı Durumu:** `6B` kapalı.
  - **Final Görüntü & Cliffhanger:** Telefonda dün gece `02:13` tarihli **6B fotoğrafı** (`photo_6b_ep1_end.png`) görünür — fotoğraf **daire 6B kapısının içinden** çekilmiştir.
  - **Açık İpuçları:** `elevator_goes_to_7`, `double_inside_6b`, `photo_taken_from_inside`.

---

## Bölüm 2 — Final Kaydı (Güncel Tutarlı Referans: V4.3 Continuity-Locked)
- **Video:** `bir_kat_yukari_ep2_v43_consistent_FINAL.mp4` (`540×960`, `30 fps`, `86.00 sn`, `20.01 MB`, `-14.9 LUFS`, `-0.8 dBFS`)
- **Önceki Arşiv Sürümü:** `bir_kat_yukari_ep2_v5_FINAL_85s.mp4` (silinmeden korundu)
- **Proje:** `/home/antigravity/bir-kat-yukari-ep2-v5/` (`episode2_v43_consistent.html`, `render_ep2_v43_consistent.mjs`, `locked_ep1_photo.png`)
- **Devamlılık Doğrulaması:**
  - Açılış ve telefon sahnelerindeki ekran (`08:42`, `Dün Gece • 02:13`) doğrudan Bölüm 1 sonundaki kilitli **`photo_6b_ep1_screen_clean.png`** fotoğrafını kullanıyor (`LOCKED EP1 PHOTO LOADED: true`), alt ilerleme çubuğu kaldırıldı ve fotoğraf sabit ölçekte (`imgZoom = 1.0`, yakınlaştırmasız) gösteriliyor.
  - Yatak odası (`drawBedroom`) Bölüm 1 V4.3 yatak odası ile birebir 1:1 aynı (sıcak krem duvar, arka pencere/tül perde, sağ raf, altın kulplu komodin + lamba, mavi yatak ve sabah güneş ışını; Bölüm 2'de Mert'in elinde telefon + hafif mavi ekran ışığı korunuyor).
- **Bölümde Ne Oldu?**
  1. Mert sabah `08:42`'de elindeki **Bölüm 1 `6B` fotoğrafını** inceler; kapı aralığında gölge bir figür fark eder.
  2. Apartman görevlisi Mert'i uyarır; eski kiracının ortadan kaybolduğu ortaya çıkar.
  3. Mert bodrumdaki depoda **`1998`** tarihli eski bir çerçeve ve el yazısı not bulur (`"Yedinci kata ilk kez çıkan kişi sen değilsin." — 1998`).
- **SON KISIM / KAPANIŞ DURUMU (Bölüm 3'e devreden):**
  - **Konum:** Merdiven boşluğu (`stairwell`).
  - **Saat / Tarih:** `25 Ara • 21:14`.
  - **Elindeki / Aktif Nesneler:** Telefon (`phone`) + eski çerçeve (`vintage_frame_1998`).
  - **Kapı Durumu:** `6B` kapalı.
  - **Final Görüntü & Cliffhanger:** Bilinmeyen numaradan yeni bir **asansör fotoğrafı** gelir (Mert kırmızı `7` göstergesinin altında asansör içinde); fotoğrafın tarihi **yarındır (`26 Ara • 02:13`)**.
  - **Açık İpuçları:** `reflection_figure_inside_glass`, `caretaker_warning`, `former_tenant_disappeared`, `vintage_note_1998`, `tomorrow_photo_26_ara`.

---

## Bölüm 3 — Final Kaydı (Güncel Tutarlı Referans: V4.3 Continuity-Locked)
- **Video:** `bir_kat_yukari_ep3_v43_consistent_FINAL.mp4` (`540×960`, `30 fps`, `119.33 sn`, `23.50 MB`, `-14.4 LUFS`, `-0.8 dBFS`)
- **Proje:** `/home/antigravity/bir-kat-yukari-ep3/` (`episode3_v43_consistent.html`, `build_ep3_pipeline.py`, `render_ep3.mjs`, `ep3_engine_core.js`)
- **Devamlılık Doğrulaması:**
  - Açılış (`0.0–9.8 sn`) doğrudan Bölüm 2 sonundaki `1998` el yazısı nota bağlanıyor (*"Yedinci kata ilk kez çıkan kişi sen değilsin."*).
  - Bodrumdaki yüzleşme sahnesinde kilitli **Apartman Görevlisi** (bıyık, kırçıllı yan ayrık saç, yelek) ve kilitli **Mert** tasarımları birebir korundu; MP3'ün içindeki `57.42 sn` kapı sesi çiftlenmedi.
  - Gece okuma sahnesindeki yatak odası (`bedroom_night`) Bölüm 1 ve 2 yatak odası ile **1:1 aynı geometriye** sahip (gece aydınlatmalı: ay ışıklı pencere + sıcak yanan komodin lambası).
- **Bölümde Ne Oldu?**
  1. Mert `1998` notunu aklından çıkaramayıp ertesi sabah apartmanın bodrumundaki tozlu arşive iner.
  2. Kutulardan **`14.03.1984`** tarihli (Mert doğmadan önceki) bir fotoğraf çıkar — fotoğraftaki yüz Mert'in kendisidir.
  3. Eski defterde asansörün kendi kendine durması, boş koridordan ayak sesleri, kendi sesini başka odadan duyma ve *"Onu gördüm. Ama bu kez beni tanımıyordu."* satırlarını okur.
  4. Bodrum kapısı açılır; apartman görevlisi *"Sana buraya inmemen gerektiğini söylemiştim"* der, eski kiracı içinse *"O da senin gibi cevap arıyordu"* diye karşılık verir.
  5. Defterin arasından küçük bir kağıt çıkar: **`02:13`** / **`6B`**.
  6. O gece odasında defterin son uyarısını okur: *"Eğer kendi sesini duyarsan sakın cevap verme."*
- **SON KISIM / KAPANIŞ DURUMU (Bölüm 4'e devreden):**
  - **Konum:** Mert'in kendi dairesi `6B` içi, karanlık boş odanın aralık kapısının önü (`empty_room_twist`), gece, uyku kıyafeti (`sleep_top: #6F7F90`).
  - **Aktif Nesne:** Eski defter (yatakta/odada) ve daire içindeki karanlık boş oda.
  - **Kapı Durumu:** Daire dış kapısı `6B` kapalı; **daire içindeki boş odanın kapısı hafif aralık** ve içinden soğuk camgöbeği ışık sızıyor.
  - **Final Görüntü & Cliffhanger:** Fısıltıyla *"Mert, kapıyı aç."* sesi gelir. Ses **Mert'in kendi sesidir** — ve kapının dışından değil, **dairenin içindeki boş odadan** gelmektedir (karanlık aralıkta iki küçük parlak göz belirir).
  - **Açık İpuçları:** `photo_1984_mert_face`, `former_tenant_notebook`, `slip_0213_6b`, `warning_dont_answer_own_voice`, `own_voice_inside_empty_room`.

---

## Bölüm 4 — Final Kaydı (Güncel Tutarlı Referans: V4.3 1080p)
- **Video:** `bir_kat_yukari_ep4_v43_FINAL_1080p_crf23.mp4` (`1080×1920`, `30 fps`, `164.30 sn`, `9.8 MB`, `-14.1 LUFS`, `-0.7 dBFS`, `blackdetect: NONE`)
- **Proje:** `/home/antigravity/bir-kat-yukari-ep4/` (`episode4_v43_consistent.html`, `build_ep4_pipeline.py`, `render_ep4_1080p_chunk.mjs`, `ep4_engine_core.js`)
- **Devamlılık Doğrulaması:**
  - Açılış (`0.0–9.4 sn`) doğrudan Bölüm 3 final karesiyle (`empty_room_twist`: aralık boş oda kapısı, soğuk camgöbeği ışık, iki küçük göz) **1:1 aynı**.
  - Gece defter sahnesi (`notebook_sketch`) Bölüm 3 defteriyle, gece yatak odası (`bedroom_night`) Bölüm 1/2/3 yatak odasıyla **1:1 aynı**.
  - Telefon ses kaydı arayüzü (`SES KAYDI #04`) Bölüm 1/2 telefon çerçevesi ile aynı; `sub_bass_impact` **yok**, kapanış `end_card` **yok**.
  - **Yeni Kilitli Yan Karakter — Uzun Süredir Yaşayan Komşu:** Ten `#E8CEB2`, kırçıllı gri saç `#7E7A74` (`parted`), bıyıksız, koyu zeytin kazak `#4F5A48` (Apartman Görevlisi'nden net ayrışır).
- **Bölümde Ne Oldu?**
  1. Mert boş odanın kapısını yavaşça açar; oda bomboştur, pencere kapalıdır ve perdeler kıpırdamıyordur.
  2. Telefonunda **`SES KAYDI #04`** başlatır; tam durduracakken fısıltı gelir: *"Bu sefer beni duydun."* Kaydı dinlediğinde kendi sesinden *"Asansöre binme."* uyarısını duyar.
  3. Ertesi gün apartmanda uzun süredir yaşayan **komşu**, 7. kat sorulunca yüzü değişip *"O katı gördüysen artık görmemiş gibi davranamazsın"* diyerek uzaklaşır.
  4. O akşam defterde asansör çiziminin yanında şu notu bulur: *"Bazı geceler asansör seni götürmez. Seni hatırladığın yere geri getirir."*
  5. Koridorda asansör kapıları boş olarak aralanır, gösterge kırmızı **`7`**'de durur. Mert binmez; koridor aynasında arkasında karanlık bir silüet görür, dönünce kimse yoktur.
- **SON KISIM / KAPANIŞ DURUMU (Bölüm 5'e devreden):**
  - **Konum:** Mert'in yatak odası (`bedroom_night`), gece `02:13`, uyku kıyafeti (`sleep_top: #6F7F90`).
  - **Aktif Nesne:** Telefon — **`SES KAYDI #04`** (`6B • Boş Oda`).
  - **Kapı Durumu:** Daire `6B` kapalı; boş oda kontrol edildi ve boştu.
  - **Final Görüntü & Cliffhanger:** Kaydı son kez dinlerken en sonda neredeyse fısıltı kadar uzak ikinci bir ses duyulur: ***"Onu bu kez de buldun."*** (`164.30 sn` doğrudan ses kaydı dalga formunda biter).
  - **Açık İpuçları:** `voice_recording_04_own_voice`, `neighbor_warning_cant_unsee`, `elevator_returns_to_memory`, `mirror_silhouette_vanished`, `second_whisper_found_him_again`.

---

## Yeni Bölüm Şablonu (Bölüm 5+)
```markdown
## Bölüm X — Final Kaydı
- **Video:** ...
- **Bölümde Ne Oldu?**
  1. ...
- **SON KISIM / KAPANIŞ DURUMU (Bölüm X+1'e devreden):**
  - **Konum:** ...
  - **Saat / Tarih:** ...
  - **Elindeki / Aktif Nesneler:** ...
  - **Kapı Durumu:** ...
  - **Final Görüntü & Cliffhanger:** ...
  - **Açık İpuçları:** ...
  - **Yeni Kilitli Asset (varsa):** ...
```
