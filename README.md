# Kişisel Dijital Zaman Analizi

Bu yerel MVP; GitHub etkinliği, AI kullanım metrikleri, uygulama bazında ekran süresi, ders takvimi ve hava durumunu aynı UTC zaman çizgisinde birleştirir. Grafana veriyi toplamaz; PostgreSQL’den okur ve gösterir. İlk açılışta yalnızca açıkça etiketlenmiş sentetik demo verisi görünür.

## Grup

Deniz Karasakal · Tuna Taçkın — MIS 233 final projesi. Panelin başlığında "Developed by Deniz Karasakal & Tuna Taçkın" yazar.

## Talep ettiğimiz bonuslar

| Bonus | Nerede | Nasıl denenir |
|---|---|---|
| AI (1–10) + VBB | `plugin/src/insights.ts`, `plugin/src/AiSummary.tsx` | Studio görünümünde "Haftalık özet" kutusu. İstatistikleri (duygu ile uyku/GitHub/müzik/ekran arasındaki Pearson r ve permütasyon p değeri, uyku ortası, yağışlı ve kuru saatler) panel kendisi hesaplar. Claude (`claude-opus-5-5`) yalnızca bu olgu metinlerini sözcüğe döker (tarayıcıdan doğrudan Messages API, SDK yok). Yanıttaki her sayı olgularla karşılaştırılır ve "n/n sayı veriyle doğrulandı" diye gösterilir. API anahtarı yalnızca tarayıcının localStorage'ında durur. Anahtar yoksa çevrimdışı özet çalışır. |
| WebSocket (+5) | `collector/mood_api.py` (`/mood/stream`), `plugin/src/useLiveMood.ts` | Duygu servisi her yeni kaydı WebSocket ile yayınlar. Panel sayfa yenilenmeden günceller ve "● canlı" yazar. Yalnızca izinli Grafana origin'i bağlanabilir. Standart kütüphane ile yazıldı (RFC 6455). |
| Data source (+5) | `datasource/` (`digital-time-mood-datasource`) | Duygu servisinin `/mood/entries` ucunu okur. Sorgu parametreleri: veri seti (kişisel/sentetik) ve gösterim (her kayıt / günlük ortalama, boş gün = bilinmiyor). Servis kapalıysa "Duygu servisine ulaşılamadı… make up" gibi anlaşılır bir hata verir. "Save & test" sağlık kontrolü yapar. |
| Dokümantasyon (+1) | Bu README, `docs/decision-log.md` | Kurulum, bonus tablosu, grup üyeleri. |

Yöntemin ayrıntısı: [`docs/ai-method.md`](docs/ai-method.md). Plugin'in ekranlarda adımızla çalıştığı görüntüler:

![Duygu blokları ve 3B hafta, panelde "Developed by Deniz Karasakal & Tuna Taçkın"](docs/screenshots/studio-mood-3d-week.jpg)

![AI özeti: modelin uydurduğu 42 sayısı doğrulanmadı diye işaretleniyor; altta ısı haritası](docs/screenshots/ai-invented-number-flagged-and-heatmap.jpg)

![AI özeti: 6/6 sayı veriyle doğrulandı](docs/screenshots/ai-weekly-summary.jpg)

Demo videosu: teslimde Moodle'a yüklenecek (YouTube bağlantısı eklenecek).

## İlk kurulum

Gerekenler: Docker Desktop, Node.js 22 veya üstü, npm 10 veya üstü. Docker daemon çalışır durumda olmalı.

1. `.env.example` dosyasını `.env` olarak kopyala ve yerel parolaları doldur. Örneğin parola üretmek için `openssl rand -hex 24` kullanılabilir. `.env` Git’e eklenmez.
2. Panel eklentisini oluştur: `cd plugin && npm install && npm run build`.
3. Repository kökünde `docker compose up -d` çalıştır.
4. Grafana’yı `http://localhost:3000` adresinde aç. Giriş bilgileri `.env` içindeki `GRAFANA_ADMIN_USER` ve `GRAFANA_ADMIN_PASSWORD` değerleridir.
5. Grafana’da **Dashboards → Browse → Personal analytics → Kişisel Dijital Zaman Analizi** yolunu aç. `Dataset` değişkeni `synthetic` olarak gelir. Varsayılan aralık son 7 İstanbul takvim günüdür; gerçek kişisel kaynakları `personal` veri kümesinde incele.

Uygulama `127.0.0.1` arayüzüne bağlanır; dış ağa dashboard olarak yayımlanmaz. Grafana dashboard’u 5 dakikada bir sorgular. Bu, collector’ların veri kaynağına 5 dakikada bir çağrı yaptığı anlamına gelmez.

### Mevcut veritabanını güncelleme

Docker volume’undaki veritabanı daha önce oluşturulduysa `docker compose up` yeni init SQL’lerini tekrar çalıştırmaz. Bu değişikliklerden sonra bir defa `make migrate` çalıştır. Komut şemayı tekrar uygular ve sentetik demo satırlarını ekler; volume silmez. Dashboard eklentisi değiştiğinde `make build-plugin` ve ardından `docker compose restart grafana` çalıştır.

## Haftalık ısı haritası

İlk panel günleri satır, İstanbul yerel saatlerini sütun olarak gösterir. Ölçüt seçicisinde GitHub olayları, AI tokenları, uygulama ekran süresi, ders aralığı, Spotify parça sayısı, Spotify dinlenen süre ve Mac uyku aralığı bulunur. UTC saklanır; görünüm `Europe/Istanbul` saatine çevrilir. Boş hücre için o saat hakkında veri yoktur; yalnız bilinen kaynak kapsamındaki sıfır değer `0` görünür. Isı haritası verimlilik puanı üretmez.

## Veri ekleme

### Ders takvimi (ICS)

ICS dosyası repository dışında kalır ve konteynere salt okunur bağlanır:

```sh
make import-calendar CALENDAR_ICS_PATH=/tam/yol/semester-schedule.ics
```

Varsayılan aralık 1 Eylül 2026’dan bugüne kadardır; `START_DATE` ve `END_DATE` ile değiştirilebilir. Importer yalnızca ders etiketi ve başlangıç/bitiş aralığını saklar. Açıklama, konum, katılımcı ve organizatör alanları atılır. Kaynak dosya kendiliğinden silinmez; başarılı import sayısını gördükten sonra dışa aktarılan geçici kopyayı silebilirsin.

### GitHub

`.env` içinde kullanıcı adını ve yalnızca gerekli okuma izinlerine sahip token’ı ayarla; ardından:

```sh
make sync-github
```

Adapter desteklenen event türlerini, repository adını ve GitHub event timestamp’ini alır; başlıkları, commit mesajlarını, issue/PR gövdelerini kaydetmez. Private repo etkinlikleri için [GitHub user events endpoint’ini](https://docs.github.com/en/rest/activity/events?apiVersion=2022-11-28) `example-user` hesabına ait bir token ile çağır ve fine-grained token’da Events kullanıcı iznini `read` ver. GitHub bu akışta yalnız son 30 günü ve en fazla 300 olayı sunuyor; Eylül 2026’dan başlatılan aralık bu nedenle `partial` olur ve eski tarihler boş etkinlik sayılmaz. Push timestamp’i push etkinliğinin zamanıdır; commit’in yazıldığı zamanla aynı olmak zorunda değildir. Token yok, dolayısıyla private etkinlik erişimi bu ortamda canlı denenmedi.

### Spotify dinleme geçmişi ve türler

İki yol vardır:

1. **Günlük yakın geçmiş:** Spotify Developer Dashboard’da bir uygulama oluşturup Redirect URI olarak tam `http://127.0.0.1:8888/callback` adresini ekle. `.env` içindeki `SPOTIFY_CLIENT_ID` ve `SPOTIFY_REDIRECT_URI` değerlerini ayarla. Geliştirici modunda uygulama sahibinin aktif Premium hesabı gerekir. `make spotify-auth` çalıştırıp tarayıcıda salt okunur izni onayla. Akış Spotify’ın [Authorization Code + PKCE](https://developer.spotify.com/documentation/web-api/tutorials/code-pkce-flow) yöntemini kullanır; yalnız `user-read-recently-played` izni ister, Client Secret istemez ve refresh token’ı yerel `.env` dosyasına yazar. Ardından `make sync-spotify` ile ilk senkronizasyonu yap. [API bir istekte en fazla 50 parça](https://developer.spotify.com/documentation/web-api/reference/get-recently-played) döndürür; ilk bağlantıda yalnız bu yakın dönem alınır ve `partial` işaretlenir, daha sonra `make daily-refresh` cursor’dan devam eder. API parça zamanını verir fakat dinlenen süreyi vermez; süre uydurulmaz.
2. **Geçmiş dinleme verisi:** Spotify hesap gizlilik sayfasından **Extended Streaming History** arşivini indir. ZIP’i repository dışında tut ve `make import-spotify-history SPOTIFY_HISTORY_ZIP="/tam/yol/Spotify-extended-history.zip"` çalıştır. Yalnız ses parçası geçmişindeki zaman, parça/sanatçı adı ve dinlenen milisaniye alınır. IP adresi, ülke, user-agent, platform, atlama nedeni ve diğer export alanları atılır. Süre, Spotify’ın stream timestamp’i üzerinden saatlik toplama yazılır; bunu saatlere bölüştürüp tahmini başlangıç/bitiş saati üretmeyiz. Varsayılan başlangıç `2025-01-01` İstanbul tarihidir; `START_DATE` ile değiştirebilirsin. Raw ZIP otomatik silinmez; kontrol ettikten sonra kendin silebilirsin.

Her kaynak kendi sabit kayıt kimliğiyle tekrar çalıştırıldığında idempotenttir. API ile export aynı Spotify URI ve timestamp’i verirse birleşir, export’taki gerçek süre korunur; kaynakların timestamp’i farklıysa importer bunları tahminle birleştirmez. Spotify katalog API’sindeki tür alanları kullanılmaz; MusicBrainz’e yalnız sanatçı adı sorgulanır ve benzersiz tam ad eşleşmesi aranır. [MusicBrainz hız sınırına](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting) uymak için istekler en fazla saniyede birdir. Topluluk etiketleri eksik veya belirsiz olabilir. Tür grafiğinde bir parça birden çok türe sayılabilir; bunlar birbirini dışlayan paylar değildir. Tür sorguları Spotify’daki dinleme zamanı ve parça adını MusicBrainz’e göndermez.

### AI kullanım CSV’si

İçe aktarılan CSV’de izinli alanlar `id,timestamp,date,model,input_tokens,output_tokens,total_tokens,cost,cost_currency,credits_used,credit_unit` şeklindedir. Her satır için sağlayıcı adı verilir:

```sh
docker compose --profile tools run --build --rm \
  -v "/tam/yol/ai-usage.csv:/input/usage.csv:ro" \
  collector import-ai-csv /input/usage.csv --provider "OpenRouter"
```

Prompt ve yanıt sütunları varsa importer bunları yok sayar ve veritabanına yazmaz. Bütün token alanları eksikse `NULL` kalır; token, maliyet ve kredi birimleri birbirine eklenmez. OpenRouter için önce `.env` içine yönetim anahtarı koyup `make openrouter-meta` ile o hesapta gerçekten kullanılabilir metrikleri keşfet. Bu anahtarla sorgu/ingestion bu prototipte henüz bağlanmadı. Yönetim anahtarı normal API anahtarından farklı yetkiye sahip olabilir.

Manus, Gemini web, Antigravity, Cline ve Codex’in yerel kullanım verileri için formatı doğrulanmış bir export/yerel günlük entegrasyonu henüz yok. Bu MVP’de kişisel kullanım dosyası verilmeden bu kaynaklar `pending` kalır; `import-ai-csv` ortak, metadata-only fallback yoludur.

### Ekran süresi CSV’si

Beklenen alanlar `id,date,application,category,duration_seconds,operating_system,start,end` şeklindedir:

```sh
docker compose --profile tools run --build --rm \
  -v "/tam/yol/screen-time.csv:/input/screen-time.csv:ro" \
  collector import-screen-csv /input/screen-time.csv
```

`start`/`end` yoksa veri gün toplamı olarak saklanır; belirli bir saat aralığına dağıtılmaz. Böyle satırlar uygulama bazlı toplam panelinde gösterilir, saatlik çizelgeye taşınmaz. Kategori örnekleri `social_media`, `education`, `development`, `communication`, `entertainment`, `productivity`, `utilities` ve `uncategorized`.

macOS Screen Time için doğrulanmış resmî CSV export’u bulunmadığından macOS bağlantısı yapılmadı. Android `UsageStatsManager` tabanlı küçük yardımcı uygulama sonraki fazda. Elinde resmî export yoksa bu paneller boş kalır; sıfır süre veya verimsizlik çıkarımı yapılmaz.

### Mac güç ve uyku kayıtları

`make import-mac-power-log` komutu Mac’te `pmset -g log` çalıştırır ve çıktıyı doğrudan yerel Docker collector’a aktarır; ham güç günlüğü dosyaya/repository’ye yazılmaz. Yalnız `Entering Sleep state` satırlarının açık süre alanı saklanır; DarkWake, uykuya geçememiş Sleep etiketleri ve süresi olmayan satırlar atlanır. Bu Mac’in güç durumudur: uyanık olmak çalıştığını, uyku aralığı biyolojik uyku düzenini kanıtlamaz. `pmset` tanılama geçmişi tam saklama garantisi vermediğinden kaynak durumu `partial` kalır. Mac’te `daily-refresh` çalıştırılırsa bu toplama adımı önce otomatik yapılır.

### Hava durumu

`.env` içinde `WEATHER_LOCATION_LABEL`, `WEATHER_LATITUDE` ve `WEATHER_LONGITUDE` ayarla. Sample location için yaklaşık bir koordinat kullan; tatil/seyahat tarihleri için `location_periods` tablosuna ayrı dönem eklenebilir. Kaynak reanalysis verisini `historical_reanalysis`, gelecek saatleri `forecast` olarak ayırır.

```sh
make weather-history START_DATE=2025-01-01 END_DATE=2026-12-01
docker compose --profile tools run --build --rm collector weather-forecast --days 7
docker compose --profile tools run --build --rm collector set-location \
  --location-id holiday-2026 --label "Holiday" --latitude 38.42 --longitude 27.14 \
  --start-date 2026-12-20 --end-date 2026-12-27
```

`set-location` tarihleri İstanbul yerel tarihidir; başlangıç ve bitiş gününün tamamını kapsar. `.env` içindeki varsayılan Sample location konumu diğer dönemleri doldurur; varsayılan konum yoksa tanımsız aralık için hava verisi indirilmez.

Hava verisi bağlamsal katmandır; davranışla neden-sonuç ilişkisi göstermez. Tarihsel API’nin son günleri gecikmeli tamamlanabilir ve yağış olasılığı geçmiş reanalysis için yoksa `NULL` kalır.

## Günlük yenileme

Collector komutları tekrar çalıştırılabilir ve source ID üzerinden upsert yapar. `make install-daily-refresh` macOS LaunchAgent’ını kurar; her gün 07:00’da (Mac’in yerel saatinde) `scripts/daily-refresh.sh` çalışır. Komut önce `pmset` güç durumu aralıklarını yerel veritabanına aktarır, sonra yapılandırılmış GitHub, hava ve Spotify kaynaklarını yeniler. Çıktı günlükleri `~/Library/Logs/digital-time-refresh*.log` altında tutulur. Zamanlayıcıyı kaldırmak için `make uninstall-daily-refresh` kullan. LaunchAgent yalnız kullanıcı oturumu açıkken çalışır; Docker Desktop kapalıysa o çalıştırma hata kaydeder. Spotify otomatik yenilemesi yalnız bir kez Developer App oluşturup `make spotify-auth` tamamlandıktan sonra çalışır.

## Veri saklama ve silme

- PostgreSQL verisi Docker’ın yerel `pgdata` volume’unda, Grafana ayarları `grafana_data` volume’unda saklanır.
- `.env` secret’ları, ham ICS/CSV dosyaları ve gerçek kullanım verileri repository’ye eklenmemelidir.
- Tekrar import aynı source ID’yi günceller; duplicate satır oluşturmaz.
- Dashboard değişkeninde `personal` seçmeden sentetik örnekleri gerçek davranış gibi yorumlama.
- `docker compose down` veriyi silmez. `docker compose down -v` iki volume’u siler; bu projedeki bütün yerel kayıtları kalıcı olarak kaldırır. Bu komut çalıştırılmadı.

## Kontroller

```sh
make test
make scan
make typecheck-plugin
make build-plugin
python3 -m json.tool grafana/dashboards/digital-time.json >/dev/null
```

Mimari ve veri kaynakları: [architecture.md](docs/architecture.md), [data-source-matrix.md](docs/data-source-matrix.md), [canonical-schema.md](docs/canonical-schema.md), [dashboard-spec.md](docs/dashboard-spec.md), [privacy-and-threat-model.md](docs/privacy-and-threat-model.md), [decision-log.md](docs/decision-log.md).
