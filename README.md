# Mohamed · Enerji Etüt Portföyü

Enerji verimliliği saha etüdü ve teknik raporlama çalışmalarımı (2024–2026) anlatan kişisel portföy sitesi.
Saf HTML, CSS ve JavaScript; derleme adımı yok.

## Dosyalar

| Yol | İçerik |
| --- | --- |
| `index.html` | Sayfa yapısı ve metinler |
| `assets/css/style.css` | Tasarım (renkler en üstteki `:root` bloğunda) |
| `assets/js/i18n.js` | Türkçe / İngilizce dil seçimi ve İngilizce metinler |
| `assets/js/main.js` | Grafikler, kartlar, tablo ve filtreler |
| `data/portfoy.js` | Anonim tesis, il ve aylık görev verileri (`scripts/anonymize.py` üretir) |
| `data/vakalar.js` | Anonim vaka çalışmaları: etüt raporlarındaki trafo, motor ve pompa önlemleri (EVÖ) |
| `data/turkiye.js` | Türkiye il sınırları (harita) |
| `scripts/excel_to_data.py` | Portföy Excel'i → `data/portfoy.js` dönüştürücü |
| `scripts/plan_to_data.py` | Plan takvimi (Takvim sayfası) → portföy verisi güncelleyici |
| `scripts/anonymize.py` | Gerçek adlı özel veri → sitenin anonim verisi |
| `scripts/build_map.py` | İl sınırları GeoJSON → `data/turkiye.js` dönüştürücü |

## Dil

Site Türkçe ve İngilizce açılır. Türkçe metinler `index.html` içinde, İngilizce karşılıkları `assets/js/i18n.js`
dosyasındadır (`data-i18n` anahtarlarıyla eşleşir). Grafik ve kartlardaki metinler `main.js` içinde `L("Türkçe", "English")`
biçimindedir. Dil sırasıyla `?lang=tr|en` adresi, ziyaretçinin önceki seçimi ve tarayıcı diline göre belirlenir.

## Gizlilik: tesis adları anonimdir

Depo herkese açık olduğu için hiçbir müşteri ya da tesis adı depoda tutulmaz. Site her tesisi türü ve iliyle
gösterir ("Gıda tesisi 2 · İstanbul"); vaka çalışmaları yalnızca tür ve bölgeyle anlatılır.

Gerçek adlı veriler yalnızca yerelde, depoya eklenmeyen `data/private/` klasöründe durur:

| Dosya | İçerik |
| --- | --- |
| `data/private/portfoy-full.js` | Gerçek tesis adlarıyla tam portföy verisi |
| `data/private/vakalar-full.js` | Gerçek adlı vaka çalışmaları |
| `data/private/config.json` | Sektör anahtar kelimeleri ve takvim eşleştirme kuralları (müşteri adları içerir) |

Bu klasörün yedeğini kendiniz saklayın. Güncelleme betikleri önce bu dosyaları günceller, sonra
`scripts/anonymize.py` ile sitenin okuduğu anonim `data/portfoy.js` ve `data/vakalar.js` dosyalarını üretir.

## Verileri güncellemek

**Plan takviminden (önerilen):** VAT Enerji plan dosyasının "Takvim" sayfasındaki Mohamed satırlarından,
verilen tarihten itibaren saha etüdü ve rapor günlerini yeniden hesaplar; önceki kayıtları korur. Tesis
konumlarını "Rapor Takibi" sayfasından alır ve sayılmayan kayıtları (tatil, izin, eşleşmeyen tesis) listeler.

```bash
pip install openpyxl
python scripts/plan_to_data.py "VAT ENERJİ PLANN.xlsx" 2026-01-01
```

**Eski portföy Excel'inden:**

```bash
pip install openpyxl
python scripts/excel_to_data.py Mohamed_Enerji_Etut_Fabrika_Portfoyu.xlsx
```

Excel dosyası depoya eklenmez (`.gitignore`), yalnızca üretilen `data/portfoy.js` eklenir.

## Yeni vaka çalışması eklemek

`data/private/vakalar-full.js` dosyasındaki listeye yeni bir tesis ekleyin (tesis adı portföydeki adla aynı olmalı), sonra `python scripts/anonymize.py` çalıştırın. Önlem türü (`t`) `Trafo`, `Motor` veya `Pompa` olabilir; filtre düğmeleri vakadaki türlere göre oluşur. Her önlem için rapordaki
kWh/yıl, TEP/yıl, TL/yıl, CO₂ ton/yıl, yatırım ve geri ödeme değerlerini girin. Birden fazla vaka olduğunda
bölümün üstünde tesis sekmeleri kendiliğinden belirir.

## Haritayı yeniden üretmek

Harita yalnızca il sınırları değişirse yeniden üretilir; Excel güncellemesi için gerekmez.

```bash
curl -LO https://raw.githubusercontent.com/cihadturhan/tr-geojson/master/geo/tr-cities-utf8.json
python scripts/build_map.py tr-cities-utf8.json
```

Harita verisi © OpenStreetMap katkıda bulunanlar, [ODbL](https://opendatacommons.org/licenses/odbl/) lisansıyla.

## Yerelde açmak

`index.html` dosyasını tarayıcıda açmanız yeterli.

## Yayınlamak (GitHub Pages)

Depo ayarlarında **Settings → Pages → Build and deployment** altında kaynak olarak
`Deploy from a branch`, dal olarak `main` ve klasör olarak `/ (root)` seçin.
Site birkaç dakika içinde `https://sallieubah.github.io/Enerji-Et-t-Uzman-/` adresinde yayına girer.

## Önbellek

Tarayıcıların eski dosyaları göstermemesi için `index.html` içindeki CSS ve JS adreslerinde `?v=` sürüm etiketi vardır.
Bir dosyayı değiştirdiğinizde bu etiketi güncelleyin (örneğin tarih-saat: `?v=202610201400`).

## LinkedIn videosu

Saha haritası animasyonu 80 saniyelik, 1080×1350 (4:5) İngilizce bir MP4 olarak üretilir. Tesis adları gösterilmez.
Sahneler: giriş soruları → başlık → takvim üzerinde saha ve rapor yolculuğu → tam harita → bölge turu
(il başına etüt, rapor ve tesis sayıları) → il sıralaması → kapanış.

```bash
node scripts/render_video.js      # video/saha-haritasi-en.mp4
```

Kendi müziğinizi kullanmak için `scripts/fit_music.py` parçayı ölçü yapısına göre videonun süresine uydurur
(ek yerleri duyulmaz, son 3 saniye yavaşlar, ses -14 LUFS):

```bash
python scripts/fit_music.py muzik.m4a 80 video/muzik-video.wav
```

Alternatif olarak arka plan müziği `scripts/music.py` ile sentezlenir (vokalsiz, 120 BPM, Re minör; son 3 saniyede yavaşlar):

```bash
python scripts/music.py video video/muzik-video.wav     # 80 sn, videodaki dönüm noktalarıyla senkron
python scripts/music.py long  video/muzik-120s.wav      # 120 sn bağımsız sürüm
ffmpeg -i video/saha-haritasi-en.mp4 -i video/muzik-video.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest video/saha-haritasi-en-muzikli.mp4
```

Playwright ve ffmpeg gerekir. Video `data/` klasöründeki güncel verilerle çizildiği için Excel güncellendikten sonra
yeniden üretilebilir. MP4 dosyaları depoya eklenmez.
