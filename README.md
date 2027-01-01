# Saha Dışı Faktörler

*API'den Veriye: Seyirci, Kadro Yapısı ve Gol Kralları*

[![CI](https://github.com/Daisyhaxx/saha-disi-faktorler/actions/workflows/ci.yml/badge.svg)](https://github.com/Daisyhaxx/saha-disi-faktorler/actions/workflows/ci.yml)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-blue.svg)](LICENSE)

> **In English:** An end-to-end data pipeline and statistical analysis of off-pitch factors in football: 9 leagues, 11 seasons (2015/16–2025/26), 36,642 matches collected from ESPN's public API.
>
> - **Home advantage** fell by 55% in 4,100 matches played without spectators (0.46 to 0.21 points per match; 95% cluster-bootstrap CI for the drop: 30–81%). Against post-pandemic matches only, the advantage is still about 50% lower.
> - **Squad structure** is weakly related to points per match. Squads with more foreign players do better across clubs (r = 0.19), but the link disappears when each club is compared with itself (r = 0.02).
> - **Top scorers:** teams finish 2.1 places higher in seasons when they produce the league's top scorer (95% CI 1.2–3.0, 55 teams).
>
> These are observational results, not causal estimates. The rest of this README is in Turkish.

Bu projede 8 Avrupa ve 1 Güney Amerika liginin 2015/16–2025/26 sezonlarına ait verisi ESPN'in API'sinden toplandı, temizlendi ve üç araştırma sorusu için analiz edildi. Hazır bir CSV kullanılmadı. Proje, KOÜ Yazılım Kulübü AI Takımı'nda geliştirildi. Veri setinin tamamı 2.257 API yanıtından bu repodaki kodla üretildi.

**Kısaca bulgular:**

- Seyircisiz oynanan 4.100 maçta ev sahibi avantajı %55 azaldı (maç başına 0,46 puandan 0,21'e).
- Yabancı oranı yüksek takımlar daha çok puan topluyor (r = 0,19), ama aynı takımın sezonları karşılaştırılınca bu ilişki kayboluyor (r = 0,02).
- Takımlar, ligin gol kralını çıkardıkları sezonlarda ortalama 2,1 sıra daha üstte bitiriyor.

## Problem

### Seçilen API ve seçilme nedeni

Başlangıçta [football-data.org](https://www.football-data.org)'un ücretsiz planını kullanmak düşünüldü. Ancak bu plan iki temel ihtiyacı karşılamıyor:

- **Geçmiş sezonlar:** Ücretsiz planda 2022 ve öncesi sezonlar erişime kapalı. Soru 1 için 2019/20–2021/22 pandemi sezonları ve öncesi gerekiyor.
- **Kadro verisi:** Kadro (squad) bilgisi ücretli planda.

Bu yüzden **ESPN'in herkese açık ama resmi olmayan API'si** kullanıldı (`site.api.espn.com`). Bu API anahtar istemiyor ve sorular için gereken her şeyi veriyor:

- 2015'ten bu yana maç sonuçları
- **Maçların seyirci sayısı** (319 maç dışında)
- Sezona özel kadrolar (doğum tarihi, uyruk ve oynanan maç sayısıyla)
- Gol krallığı listeleri
- Puan tabloları

### Araştırma soruları

1. **Ev sahibi avantajı değişiyor mu?** Seyirci, ev sahibine ne kadar avantaj sağlıyor? Pandemi döneminde seyircisiz oynanan maçlar normal dönemle karşılaştırıldı.
2. **Kadro yapısı sezon başarısıyla ilişkili mi?** Kadronun ortalama yaşı, yabancı oyuncu oranı ve büyüklüğü, takımın topladığı puanla birlikte değişiyor mu?
3. **Gol krallarının takımları gerçekten başarılı mı?** Gol kralı çıkaran takımlar, gol kralı çıkardıkları sezonlarda ortalama kaçıncı oluyor, çıkarmadıkları sezonlarda ortalama kaçıncı oluyor?

## Veri

| | |
|---|---|
| Kaynak | ESPN API (`site.api.espn.com`, resmi olmayan, anahtarsız) |
| Çekildiği tarih | 28 Ekim 2026 (son yeni yanıt 12.06 UTC'de indi; `data/raw/espn/_last_fetch.json`) |
| Kapsam | 9 lig × 11 sezon (2015/16–2025/26) |
| Ham veri | 2.257 JSON yanıtı, gzip'li toplam 56 MB ([GitHub Release](https://github.com/Daisyhaxx/saha-disi-faktorler/releases/tag/v1.0-data)) |
| Temiz veri | 4 CSV dosyası, toplam 9 MB (`data/processed/`) |

**Ligler:**

| ESPN kodu | Lig |
|---|---|
| `eng.1` | Premier League |
| `eng.2` | Championship |
| `ger.1` | Bundesliga |
| `esp.1` | La Liga |
| `ita.1` | Serie A |
| `fra.1` | Ligue 1 |
| `ned.1` | Eredivisie |
| `por.1` | Primeira Liga |
| `bra.1` | Brasileirão Série A |

Sezon numarası başlangıç yılıdır: 2019 = 2019/20. Brasileirão'da sezon tek takvim yılında oynanıyor. Bu README'de *lig-sezon* bir ligin bir sezonu, *takım-sezon* bir takımın bir sezonu demek.

**Temizlenmiş tablolar:**

| Dosya | Satır | Sütun | Bir satır | Kullanılan alanlar |
|---|---|---|---|---|
| `matches.csv` | 36.642 | 12 | normal sezonda oynanmış bir maç | tarih, ev sahibi ve deplasman takımı, skor, sonuç (`H`/`D`/`A`), seyirci |
| `standings.csv` | 1.952 | 13 | bir takımın sezon sonu puan tablosu satırı | sıra, oynanan maç, galibiyet/beraberlik/mağlubiyet, goller, puan |
| `top_scorers.csv` | 116 | 8 | bir lig-sezonun gol kralı (eşitlikte birden çok) | oyuncu, takım, gol sayısı, kaynak (`source`) |
| `players.csv` | 63.006 | 13 | bir takımın sezon kadro listesindeki bir oyuncu | doğum tarihi, sezon ortası yaşı, uyruk, yabancı mı, pozisyon, lig maçı sayısı, takımın verisi tam mı (`team_complete`) |

## Yöntem

### Toplama (`src/saha_disi/collect.py`)

| Veri | Endpoint | İstek birimi |
|---|---|---|
| Puan tablosu | `/apis/v2/sports/soccer/{lig}/standings?season=YYYY` | lig × sezon |
| Gol krallığı | `/apis/site/v2/sports/soccer/{lig}/statistics?season=YYYY` | lig × sezon |
| Kadro | `/apis/site/v2/sports/soccer/{lig}/teams/{takım}/roster?season=YYYY` | takım × sezon |
| Maçlar ve seyirci | `/apis/site/v2/sports/soccer/{lig}/scoreboard?dates=YYYY&limit=1000` | lig × takvim yılı |

- Her istekte `timeout` ve `raise_for_status` var. İstekler arasında 1 saniye bekleniyor. 429 ve 5xx hatalarında istek artan aralıklarla yeniden deneniyor.
- Puan tablosu ve kadro yanıtlarında API'nin döndürdüğü sezon, istenen sezonla karşılaştırılıyor. Farklı bir sezon dönerse yanıt diske yazılmıyor, hata olarak raporlanıyor. Böylece yanlış sezonun verisi sonraki çalıştırmalarda analize karışmıyor. Alınamayan kadro ya da maç yılı varsa sezon özeti "tamam" yerine kaç tanesinin eksik olduğunu yazıyor.
- Ham yanıtlar olduğu gibi, gzip'li olarak kaydediliyor. Script indirilmiş dosyaları atladığı için yeniden çalıştırmak API'ye tekrar istek atmıyor ve yarıda kesilirse kaldığı yerden devam ediyor.
- Son toplama 2.233 yeni istekle, yaklaşık 53 dakikada, hatasız tamamlandı. Diğer 24 yanıt zaten diskte olduğu için yeniden istenmedi (toplam 2.257).

### Temizlik (`src/saha_disi/clean.py`, gerekçeler `notebooks/01_cleaning.ipynb`)

Her tabloda tekrar eden kayıtlar, veri tipleri, eksik değerler, tutarsız kategoriler ve aykırı değerler kontrol edildi. Her kararın gerekçesi notebook'ta yazılı. Başlıca kararlar:

- **Normal sezon:** Play-off ve baraj maçları, ESPN'in sezon tipi alanına göre ayrıldı. Kontrol olarak her lig-sezonda maç sayısının takım × (takım − 1) olduğu doğrulandı.
- **Tamamlanmamış maçlar:** 206 maç çıkarıldı. Bunların 176'sı iptal edildi (örneğin Ligue 1 ve Eredivisie 2019/20), 3'ü yarıda kaldı. 27'si ise gerçekte oynandığı halde ESPN'de durumu güncellenmemiş maçlar.
- **Seyirci:** Mart 2020 – Mayıs 2022 arasında seyirci sayısı 0 olan maçlar *seyircisiz* kabul edildi. Bu dönem dışındaki 0'lar eksik veri sayıldı (318 maç, çoğu Brasileirão 2016 ve 2018). Fiziksel olarak imkânsız bir değer de (24 bin kişilik stadyumda 146.013 seyirci) silindi. Böylece toplam 319 maçın seyirci sayısı eksik.
- **Puan:** ESPN'in puan silme (`deductions`) alanı gerçek cezaları göstermediği için atıldı. Resmi puan `points` alanından alındı.
- **Gol krallığı:** 91 lig-sezonda ESPN'in hazır listesi kullanıldı. Listesi olmayan 8 lig-sezonda gol kralı, maç detaylarındaki gol olaylarından sayıldı. Bu yöntem listesi olan 91 lig-sezonda denendi ve 87'sinde aynı gol kralını buldu.
- **Kadro:** Kadro, o sezon **en az 1 lig maçına çıkan** oyuncular olarak tanımlandı. Ham kadro listeleri hiç oynamamış gençleri de içeriyor (bir takımda 53 kişiye kadar). Maç sayısı verisi eksik olan takım-sezonlar Soru 2'nin dışında bırakıldı.
- **Yaş:** Yaş sezon ortasına göre hesaplandı: Avrupa liglerinde sezonun ikinci yılının 1 Ocak'ı, Brasileirão'da 1 Temmuz. 16 yaşından küçük ya da 50 yaşından büyük çıkan yaşlar hatalı doğum tarihi sayıldı.
- **Yabancı oyuncu:** Yabancılık uyruğa göre belirlendi; uyruk lig ülkesinden farklıysa oyuncu yabancı. İngiliz liglerinde England, Wales, Scotland ve Northern Ireland yerli sayıldı, çünkü hepsi Birleşik Krallık vatandaşı ve Galli kulüpler de bu liglerde oynuyor. Republic of Ireland yabancı sayıldı.

### Analiz (`src/saha_disi/analysis.py`, yorumlar `notebooks/02_analysis.ipynb`)

- **Soru 1:**
  - Ev sahibi avantajı, bir maçta ev sahibinin aldığı puan ile deplasman takımının aldığı puan arasındaki fark (3/1/0) olarak ölçüldü ve maç başına ortalaması alındı.
  - Kısmi seyirci için tek bir eşik seçilmedi. Her maçtaki seyirci, ev sahibinin normal dönemdeki ortanca seyircisine oranlandı ve bu doluluk oranı dilimlere ayrıldı.
  - Seyircisiz maçlar pandemi öncesi ve sonrasıyla ayrı ayrı, lig içinde de karşılaştırıldı. 5 oyuncu değişikliği kuralı pandemiden sonra da sürdüğü için ikinci karşılaştırma bu kuralı büyük ölçüde hesaba katıyor.
- **Soru 2:**
  - Her ölçü ve maç başına puan, takımın kendi lig-sezonu içinde standartlaştırıldı. Böylece ligler ve sezonlar arasındaki yapısal farklar ayıklandı.
  - Korelasyon her lig için ayrı hesaplandı. İlişkinin şekline lig-sezon içindeki beşte birlik dilimlerle bakıldı. Aynı değere sahip takımlar (örneğin aynı sayıda oyuncu kullananlar) hep aynı dilime konuldu. Eşitlikleri satır sırasına göre bozmak kadro büyüklüğünde takımların %16'sını keyfi olarak başka dilime taşır ve uç dilimler arasındaki farkı yaklaşık %20 büyütürdü.
  - Her takım bir de yalnızca kendi diğer sezonlarıyla karşılaştırıldı (takım sabit etkisi). Bütçe gibi kulüpten kulübe değişen kalıcı farklar bu karşılaştırmanın dışında kalıyor.
- **Soru 3:** Aynı takımın aynı ligdeki gol kralı çıkardığı ve çıkarmadığı sezonlarının ortalama sırası karşılaştırıldı. Ligler 18–24 takımlı olduğu için fark bir de lig boyutuna göre yüzdelik sırayla hesaplandı. Güven aralığında t dağılımı, ek olarak Wilcoxon işaretli sıra testi kullanıldı.
- **Güven aralıkları:** Belirsizlik %95 güven aralıklarıyla gösterildi. Ortalamalarda normal yaklaşım (ortalama ± 1,96 × standart hata), korelasyonlarda Fisher dönüşümü kullanıldı. İkisi de gözlemlerin bağımsız olduğunu varsayıyor. Oysa aynı takımın aynı sezondaki maçları ve aynı takımın farklı sezonları birbirine benziyor. Bu yüzden ana sonuçlar, küme bootstrap ile de kontrol edildi: birbirine benzeyen gözlemler tek tek değil, grup halinde binlerce kez yeniden örneklendi (Soru 1'de takım-sezon, takım ve lig-sezon; Soru 2'de takım grupları). Takım-sezon kümeli aralıklar 1,1–1,6 kat daha geniş çıktı, ama ana sonuç hiçbir küme düzeyinde değişmedi. Soru 3'te her takım tek bir gözlem olduğu için bu sorun daha küçük.

## Bulgular

### 1. Seyircisiz maçlarda ev sahibi avantajı yarıdan fazla azaldı

Normal dönemde ev sahibi, deplasman takımından maç başına **0,46 puan** fazla topluyor. Seyircisiz oynanan 4.100 maçta bu fark **0,21'e** düştü, yani avantaj %55 azaldı. Ev sahibi galibiyet oranı da %45,1'den %40,5'e indi. Takım-sezon kümeleriyle hesaplanan güven aralığına göre azalma yaklaşık %30 ile %81 arasında; yani düşüş net, ama büyüklüğü belirsiz.

Yalnızca pandemi sonrasının seyircili maçlarıyla karşılaştırınca da avantaj yarı yarıya düşük (0,42'ye karşı 0,21). Düşüşün yalnızca pandemiyle gelen ve kalıcı olan 5 oyuncu değişikliği kuralıyla açıklanması bu yüzden zor. Sıkışık fikstür ve seyahat koşulları gibi pandemiye özgü etkenler ise ayrılamadığı için düşüşün tamamı seyirciye bağlanamaz.

![Seyircisiz maçlarda ev sahibi avantajı](figures/q1_seyircisiz_ev_avantaji.png)

Düşüş dokuz ligin hepsinde görülüyor. En büyük düşüş Ligue 1, Premier League ve Eredivisie'de; bu liglerde seyircisiz maçlardaki avantaj sıfıra yakın. Lig başına 322–638 seyircisiz maç olduğu için tek tek lig değerleri belirsiz; örneğin Ligue 1'de değer −0,08, güven aralığı −0,37 ile 0,20 arasında.

![Doluluğa göre ev sahibi avantajı](figures/q1_doluluk_ev_avantaji.png)

Normal seyircinin %25'inden az seyirciyle oynanan maçlarda avantaj (0,50) normal seviyeye yakın. Seyircinin sayısından çok stadyumda bulunup bulunmaması önemli olabilir, ama bu yalnızca bir eğilim: kısıtlı seyirci gruplarında 300–640 maç var ve %25'e kadar grubunun güven aralığı (0,21–0,79) seyircisiz maçların ortalamasına kadar uzanıyor.

![Sezonlara göre ev sahibi avantajı](figures/q1_sezonlara_gore_ev_avantaji.png)

Seyircisiz maçlardaki değer (0,18–0,21), normal dönemde sezondan sezona görülen dalgalanmanın (0,40–0,60) çok altında. Bu yüzden düşüş genel bir eğilimle açıklanamıyor. Pandemiden sonra avantaj, pandemi öncesine göre biraz düşük kaldı: ortalama 0,51'den 0,42'ye.

### 2. Kadro yapısının başarıyla ilişkisi zayıf, yaşla tutarlı bir ilişki yok

![Kadro ölçüleri ile maç başına puan arasındaki korelasyon](figures/q2_kadro_korelasyon.png)

Analize 1.730 takım-sezon girdi.

- **Yabancı oranı:** Yabancı oranı yüksek takımlar lig içinde daha çok puan topluyor (r = 0,19). Bu ilişki 9 ligin 8'inde görülüyor; istisna Portekiz Primeira Liga. Ancak aynı takımın sezonları kendi içinde karşılaştırılınca ilişki kayboluyor (r = 0,02). Yani yabancı oranından çok kulüpler arasındaki kalıcı farkları, muhtemelen maddi gücü yansıtıyor.
- **Kadro büyüklüğü:** Daha az oyuncu kullanan takımlar daha başarılı (r = −0,18). Ancak ilişki ters yönlü olabilir: kötü giden takımlar teknik direktör değiştiriyor ve daha çok oyuncu deniyor. Takım içi karşılaştırmada ilişkinin güçlenmesi (r = −0,33) bu açıklamayla uyumlu.
- **Ortalama yaş:** Ligler genelinde tutarlı bir ilişki yok (r = −0,06). Serie A'da yaşlı kadrolar, Portekiz ve Hollanda'da genç kadrolar daha başarılı. Takım içinde ise zayıf bir pozitif ilişki var (r = 0,15).

![Dilimlere göre maç başına puan](figures/q2_kadro_dilimler.png)

En az oyuncu kullanan dilim maç başına 1,48 puan toplarken, en çok oyuncu kullanan dilim 1,26 puan topluyor. Yabancı oranında en düşük dilim 1,23, en yüksek dilim 1,46 puan topluyor. 38 maçlık bir sezonda bu farklar yaklaşık 8–9 puana denk geliyor. Aynı takımın sezonları tek küme sayıldığında da iki farkın güven aralığı sıfırdan uzak kalıyor. Yine de her bir ölçü, takımlar arasındaki puan farkının %4'ünden azını açıklıyor.

### 3. Gol kralı çıkaran takımlar o sezonlarda ortalama 2 sıra daha üstte bitiriyor

![Gol kralının takımının sırası](figures/q3_gol_krali_takim_sirasi.png)

Gol krallarının %37'si şampiyon takımdan, %77'si ilk dört takımdan çıkıyor.

![Aynı takımın gol kralı çıkardığı ve çıkarmadığı sezonlar](figures/q3_ayni_takim_karsilastirma.png)

Gol kralı çıkaran 55 takımın ortalama sırası, gol kralı çıkardıkları sezonlarda **4,9**, diğer sezonlarında **7,0**. Fark 2,1 sıra (%95 güven aralığı 1,2–3,0; Wilcoxon p < 0,001). Lig boyutuna göre düzeltilince de sonuç aynı: tablonun yaklaşık %11'i kadar daha yukarıda. 55 takımın 41'i gol kralı çıkardığı sezonlarda daha üst sırada bitirmiş. İlişkinin yönü belli değil: takım iyi oynadığı için forveti daha çok gol atıyor olabilir, ya da tersi.

## Sınırlılıklar

- **Resmi olmayan API:** ESPN API'sinin dokümanı ve yayınlanmış bir kullanım limiti yok, endpoint'ler değişebilir. Ham yanıtlar GitHub Release'te saklandığı için analiz API'ye bağlı kalmadan tekrar üretilebiliyor.
- **Oyuncu istatistiği boşlukları:** ESPN 8 lig-sezonda oyuncu istatistiği hiç tutmamış: Premier League, La Liga ve Primeira Liga 2020/21; Championship, Bundesliga ve Serie A 2018/19; Eredivisie 2019/20; Brasileirão 2019. 2 lig-sezonda ise kadro listesi boş: Ligue 1 2021/22 ve Serie A 2023/24. Bu nedenle:
  - 222 takım-sezon Soru 2'ye alınmadı.
  - 8 lig-sezonun gol kralı, maç detaylarındaki gollerden hesaplandı. Bu yöntem birkaç golü kaçırabiliyor.
- **Seyirci verisi:** ESPN eksik seyirci verisini de 0 olarak giriyor. Pandemi dönemindeki 0'ların gerçekten seyircisiz maçlar olduğu varsayıldı.
- **5 oyuncu değişikliği kuralı:** Pandemi sonrasıyla yapılan karşılaştırma bu kuralı tam olarak sabitlemiyor; Premier League 2020/21'de hâlâ 3 değişiklikle oynandı.
- **Güven aralıkları:** Grafiklerdeki aralıklar gözlemleri bağımsız saydığı için olması gerekenden biraz dar (bkz. Yöntem).
- **Hatalı doğum tarihleri:** Yalnızca 16–50 yaş aralığının dışına düşen tarihler elendi, makul bir yaşa denk gelen hatalı tarihler yakalanamıyor.
- **Uyruk:** ESPN her oyuncu için tek bir uyruk veriyor; çift vatandaşlar tek uyrukla sayıldı. Yabancı oranı oyuncuların kural statüsünü (home-grown, AB dışı oyuncu kotası) değil, uyruk çeşitliliğini ölçüyor.
- **Kadro büyüklüğü:** Bu ölçü "kullanılan oyuncu sayısı" anlamına geliyor. Lig maçı sayısına bazı liglerde play-off maçları da karışmış (1–2 maç).
- **Korelasyon:** Soru 2 ve 3'teki ilişkiler korelasyon; neden-sonuç ilişkisi göstermiyor. Soru 3'ün örneklemi 55 takımla sınırlı.

## Çalıştırma

Python 3.12 veya üstü gerekiyor. Sonuçlar Python 3.14 ve `requirements.txt` içindeki sürümlerle üretildi. API anahtarı gerekmiyor.

```bash
pip install -c requirements.txt -e ".[dev,notebook]"

python -m saha_disi.plots     # data/processed -> figures
pytest                        # testler
```

Temiz CSV'ler repoda hazır. Temizliği baştan çalıştırmak için önce ham veri arşivi indirilmeli:

```bash
python -m saha_disi.download_data   # 56 MB, GitHub Release -> data/raw/espn
python -m saha_disi.clean           # data/raw -> data/processed
```

Arşiv yerine veriyi ESPN'den toplamak da mümkün:

```bash
python -m saha_disi.collect                                       # yalnızca eksik dosyaları indirir
python -m saha_disi.collect --leagues eng.1 --seasons 2019 2020   # bazı lig ve sezonlar
```

Veriyi sıfırdan çekmek için önce `data/raw/espn/` klasörünü silin (yaklaşık 2.250 istek, 1 saat).

Testler ayrıştırma, toplama, temizlik ve istatistik kurallarını sentetik verilerle, yukarıdaki ana rakamları da repodaki CSV'lerle doğruluyor. GitHub Actions bunları `main`'e yapılan her push'ta ve her pull request'te `ruff` ile birlikte çalıştırıyor.

## Proje yapısı

```
├── src/saha_disi/
│   ├── config.py               # ligler, sezonlar, klasörler, pandemi penceresi
│   ├── storage.py              # gzip'li JSON okuma ve yazma
│   ├── collect.py              # ESPN'den ham veriyi toplar
│   ├── download_data.py        # ham veri arşivini GitHub Release'ten indirir
│   ├── parse.py                # ham JSON -> düz tablolar (temizlik kararı vermez)
│   ├── clean.py                # temizlik kuralları -> CSV
│   ├── analysis.py             # üç sorunun istatistikleri
│   └── plots.py                # grafikler
├── notebooks/
│   ├── 01_cleaning.ipynb       # temizlik kontrolleri ve kararların gerekçeleri
│   └── 02_analysis.ipynb       # analiz, grafikler ve yorumlar
├── tests/                      # pytest testleri
├── data/
│   ├── raw/espn/               # ham yanıtlar (repoda yok, arşivden indirilir)
│   └── processed/              # temizlenmiş CSV'ler
├── figures/                    # kaydedilen grafikler
└── pyproject.toml
```

## Lisans

Kod [MIT lisansı](LICENSE) ile paylaşılıyor. Lisans `data/` altındaki ESPN kaynaklı veriyi kapsamıyor; verinin hakları kaynağına ait.
