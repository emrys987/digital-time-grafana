# Kişisel Dijital Zaman Analizi

> **Sürüm durumu — feedback taslağı:** Bu sürüm hocanın yorum verebilmesi için hazırlanmıştır; son teslim değildir. Aşağıdaki ekran görüntüleri kendi kişisel kullanım verilerimi içerir.

Bu yerel MVP; GitHub etkinliği, uygulama bazında ekran süresi, ders takvimi ve hava durumunu aynı UTC zaman çizgisinde birleştirir. Grafana veriyi toplamaz; PostgreSQL’den okur ve gösterir. İlk açılışta yalnızca açıkça etiketlenmiş sentetik demo verisi görünür.

## Grup

Deniz Karasakal · Tunahan Taçkın — MIS 233 final projesi. Panelin başlığında "Developed by Deniz Karasakal & Tunahan Taçkın" yazar.

## Feedback beklediğimiz noktalar

- Haftalık ritim görünümü ve saatlik ısı haritası veriyi anlaşılır biçimde anlatıyor mu?
- Veri kaynakları, gizlilik sınırları ve sentetik demo ile kişisel verinin farkı yeterince açık mı?
- Kurulum ve deneme adımları projeyi incelemek için yeterli mi; nerede ek açıklama gerekiyor?

## Talep ettiğimiz bonuslar

| Bonus Kategorisi | Puan | Nerede | Nasıl denenir / Açıklama |
|---|---|---|---|
| **Zorunlu Koşul (Geçme Kriteri)** | **90%** | `plugin/` (`digital-time-panel`) | Eklenti hatasız derlenir, Grafana içinde yüklenir ve tüm görünümlerde **"Developed by Deniz Karasakal & Tunahan Taçkın"** ibaresini gösterir. |
| **AI + VBB (Very Big Bonus)** | **1–10 + VBB** | `plugin/src/insights.ts`, `plugin/src/aiProvider.ts`, `plugin/src/AiSummary.tsx`, `docs/ai-method.md` | Studio görünümünde **4 sağlayıcılı** (**Google Gemini**, **ChatGPT / OpenAI**, **Claude / Anthropic**, **OpenRouter**) ve çevrimdışı yedekli "Haftalık özet" kutusu. İstatistikleri (duygu ile uyku/GitHub/müzik/ekran arasındaki Pearson *r* ve deterministik permütasyon *p*-değeri, dairesel uyku ortası, yağışlı/kuru saat karşılaştırması) panel istemci tarafında hesaplar. API anahtarları URL'ye konmaz; yalnızca HTTP başlıklarıyla gönderilir. Model yanıtındaki her sayı olgularla karşılaştırılır ve **"n/n sayı veriyle doğrulandı"** (sayısal halüsinasyon denetimi) olarak işaretlenir. Ek olarak `macos-app/` içinde yerel **SwiftUI macOS masaüstü widget’ı ve ayrıntı uygulaması** bulunur. |
| **Panel ops** | **1–15** | `plugin/src/TimeMapPanel.tsx`, `StudioView.tsx`, `WeatherIcons.tsx`, `GitHubCalendarView.tsx`, `ScheduleView.tsx` | Tek panel eklentisinde 5 görünüm modu (`studio`, `heatmap`, `github_calendar`, `schedule`, `overview`), özel panel ayarları (`viewMode`, `defaultMetric`, `accent`, `developer`), 3B izometrik hafta sahnesi, tıklanabilir 1–5 canlı ruh hali girişi, WMO kodlarından SVG hava durumu ikonlu ısı haritası, GitHub `Jan–Dec` yıllık yeşil katkı matrisi, görsel haftalık ders takvimi ve duyarlı (responsive) tasarım. |
| **Datasource add** | **+5** | `datasource/` (`digital-time-mood-datasource`) | Sıfırdan yazılmış özel Grafana Data Source Plugin'i. `/mood/entries` REST ucunu okur; sorgu editöründe veri kümesi (`personal`/`synthetic`) ve toplulaştırma (tekil kayıt / günlük ortalama, boş gün = `null`) seçenekleri sunar; servis kapalıysa anlaşılır Türkçe hata verir; "Save & test" sağlık kontrolü yapar. |
| **Datasource usage & Datasource ops** | **+1 / +5** | `database/init/10-schema.sql`, `grafana/dashboards/digital-time.json` | PostgreSQL üzerinde UTC saklama ve `Europe/Istanbul` dönüşümü, eksik veri (`NULL`) ile bilinen sıfır (`0`) ayrımı, saatlik/yıllık `FULL OUTER JOIN` sorguları ve en az yetkili veritabanı rolleri (`mood_writer`, `ingest_writer`). |
| **WebSocket** | **+5** | `collector/mood_api.py` (`/mood/stream`), `plugin/src/useLiveMood.ts` | Standart kütüphane ile RFC 6455 WebSocket yayını. Grafana Studio panelinden girilen ruh hali kaydı sayfa yenilenmeden anında grafiğe düşer (`● canlı`). |
| **Additional panel** | **+1 / panel** | `grafana/dashboards/digital-time.json` | Dashboard'da Studio özeti, Haftanın ritmi ısı haritası, GitHub yıllık katkı ısı haritası, Haftalık ders programı ve Ekran süresi uygulama/site dağılımı panelleri birlikte çalışır. |
| **Good code & Test** | **+3 / +1** | `tests/`, `plugin/tests/`, `datasource/tests/`, `scripts/secret_scan.py` | Katı TypeScript tip kontrolü (`tsc --noEmit`), idempotent adaptörler, otomatik secret taraması ve Python + Node.js üzerinde 100'ün üzerinde birim testi (`make test`). |
| **GitHub, Dokümantasyon & YouTube** | **+1 / +1 / +1** | `README.md`, `docs/` | Public GitHub deposu (`https://github.com/applejackdotcom/digital-time-grafana`), kapsamlı mimari/gizlilik dokümantasyonu ve 1–2 dakikalık YouTube demo videosu. |

Yöntemin ayrıntısı: [`docs/ai-method.md`](docs/ai-method.md).

## Güncel ekran görüntüleri

İlk görüntü haftalık ritim özetini, ikincisi uyku ölçütüyle saatlik ısı haritasını gösterir. İkisinde de kişisel kullanım verilerim vardır; sentetik demo verisi değildir.

![Kişisel kullanım verileriyle haftalık ritim özeti ve 3B saatlik görünüm](docs/screenshots/weekly-rhythm-overview.png)

![Kişisel kullanım verileriyle Europe/Istanbul saat diliminde haftalık uyku ısı haritası](docs/screenshots/sleep-heatmap.png)

Demo videosu bu feedback turunda henüz eklenmedi. Final teslimden önce 1–2 dakikalık ekran kaydı Moodle'a yüklenecek; YouTube bağlantısı istenirse buraya eklenecek.

## İlk kurulum

Gerekenler: Docker Desktop, Node.js 22 veya üstü, npm 10 veya üstü. Docker daemon çalışır durumda olmalı.

1. `.env.example` dosyasını `.env` olarak kopyala ve yerel parolaları doldur. Örneğin parola üretmek için `openssl rand -hex 24` kullanılabilir. `.env` Git’e eklenmez.
2. Eklentileri oluştur: `make install-plugin && make build-plugin` (`plugin/` ve `datasource/` birlikte derlenir).
3. Repository kökünde `docker compose up -d` çalıştır (`db`, `grafana`, `mood-api` ve `ingest-api` yerel `127.0.0.1` arayüzünde başlar).
4. Grafana’yı `http://localhost:3000` adresinde aç. Giriş bilgileri `.env` içindeki `GRAFANA_ADMIN_USER` ve `GRAFANA_ADMIN_PASSWORD` değerleridir.
5. Grafana’da **Dashboards → Browse → Personal analytics → Kişisel Dijital Zaman Analizi** yolunu aç. `Dataset` değişkeni `synthetic` olarak gelir. Varsayılan aralık son 7 İstanbul takvim günüdür; gerçek kişisel kaynakları `personal` veri kümesinde incele.

Uygulama `127.0.0.1` arayüzüne bağlanır; dış ağa dashboard olarak yayımlanmaz. Grafana dashboard’u 5 dakikada bir sorgular. Bu, collector’ların veri kaynağına 5 dakikada bir çağrı yaptığı anlamına gelmez.

### Mevcut veritabanını güncelleme

Docker volume’undaki veritabanı daha önce oluşturulduysa `docker compose up` yeni init SQL’lerini tekrar çalıştırmaz. Bu değişikliklerden sonra bir defa `make migrate`, ardından `.env` içindeki ilgili parolalarla `make mood-writer MOOD_WRITER_PASSWORD=...` ve `make ingest-writer INGEST_WRITER_PASSWORD=...` çalıştır. Komutlar şemayı ve en az yetkili servis rollerini tekrar uygular; volume silmez. Eklentiler değiştiğinde `make build-plugin` ve ardından `docker compose restart grafana` çalıştır.

## Haftalık ısı haritası ve görünümler

**Haftanın ritmi** paneli günleri satır, İstanbul yerel saatlerini sütun olarak gösterir. Ölçüt seçicisinde **GitHub** (yeşil yoğunluk), **Ekran** (uygulama kullanım süresi), **Ders** (ders aralığı), **Spotify** (birleşik dinleme süresi + parça adedi ve en çok çalan tür özeti), **Uyku** (Mac uyku aralığı) ve **Hava** (WMO hava kodlarından güneşli/parçalı bulutlu/yağmurlu/gece SVG ikonları ve `°C`) sekmeleri bulunur. UTC saklanır; görünüm `Europe/Istanbul` saatine çevrilir. Boş hücre için o saat hakkında veri yoktur; yalnız bilinen kaynak kapsamındaki sıfır değer `0` görünür. Alt bölümlerde **GitHub yıllık katkı ısı haritası** (`Jan–Dec` yeşil takvim matrisi) ve **Haftalık görsel ders takvimi** (`Pazartesi–Cuma`, `08:00–19:00` `Europe/Istanbul`) yer alır.

## Yerel macOS Masaüstü Widget’ı (`DigitalTimeBar.app`)

Grafana açmadan haftanın saatlik görünümünü masaüstünde izlemek için yerel bir **SwiftUI + WidgetKit (macOS 14+)** widget’ı (`macos-app/`) bulunur. Yatay `systemMedium` ve daha geniş `systemLarge` düzenlerinde Grafana’daki izometrik ritim şeritlerini kullanır; mood kaydedilmemişse 1–5 seçimini gösterir, başarılı kayıt sonrası son 7 İstanbul gününün saatlik ritmine geçer. **GitHub, Spotify, Ekran, Ders, Uyku** ve **Hava** kaynakları widget içinden seçilebilir; widget’a tıklamak ayrıntı penceresini açar. Servis erişilemezse yükleme iskeletinde kalmak yerine çevrimdışı durumu ve yenileme düğmesi görünür. Widget, `mood-api` üzerindeki `GET /app/summary` ve mevcut `POST /mood` uçlarını kullanır.

```sh
make run-macos-app
```

Komut Xcode projesinden imzalı `DigitalTimeBar.app` paketini geçici uygulama dizinine üretip açar. Masaüstüne eklemek için boş bir alana sağ tıkla → **Widget’ları Düzenle** → “Haftanın ritmi”ni ara → yatay **Orta (systemMedium)** seçeneğini masaüstüne sürükle. Xcode’dan çalıştırıyorsan önce `DigitalTimeBar` uygulama hedefini **Run** et, ardından aynı adımları uygula. Ritim görünümü 168 saat yuvasını gösterir; bilinmeyen veri boş kalır, bilinen sıfır ayrı işaretlenir. Servis kapalıysa widget içindeki **Yenile** düğmesini kullan. Xcode ve macOS 14 veya üstü gerekir.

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

Adapter hem saatlik etkinlikler için [GitHub user events endpoint’ini](https://docs.github.com/en/rest/activity/events?apiVersion=2022-11-28) hem de son 365 günün günlük toplam katkıları için GitHub GraphQL `contributionCalendar` sorgusunu çalıştırır; başlıkları, commit mesajlarını ve issue/PR gövdelerini kaydetmez. Saatlik Events API'ı yalnız son 30 günü ve en fazla 300 olayı sunduğundan haftalık saatlik ızgarada yalnızca bilinen saatlik olaylar görünür; yıllık `Jan–Dec` yeşil GitHub ısı haritası ise GraphQL takvim verisiyle tüm yılı eksiksiz doldurur.

### Spotify dinleme geçmişi ve türler

İki yol vardır:

1. **Günlük yakın geçmiş:** Spotify Developer Dashboard’da bir uygulama oluşturup Redirect URI olarak tam `http://127.0.0.1:8888/callback` adresini ekle. `.env` içindeki `SPOTIFY_CLIENT_ID` ve `SPOTIFY_REDIRECT_URI` değerlerini ayarla. `make spotify-auth` çalıştırıp tarayıcıda salt okunur izni onayla (`Authorization Code + PKCE`, yalnız `user-read-recently-played` izni, Client Secret gerekmez). Ardından `make sync-spotify` ile senkronizasyonu yap. [API bir istekte en fazla 50 parça](https://developer.spotify.com/documentation/web-api/reference/get-recently-played) döndürür ve parça katalog süresini (`track.duration_ms`) verir; gerçek dinlenen milisaniyeyi (`ms_played`) yalnızca Extended Streaming History ZIP dışa aktarımı içerir. Görünümler `COALESCE(listened_ms, track_duration_ms)` ile önce kesin dinleme süresini, yoksa parça katalog süresini kullanır ve MusicBrainz sanatçı eşleşmesinden **en çok çalan türleri** doğrudan Studio ve Spotify sekmesinde gösterir.
2. **Geçmiş dinleme verisi:** Spotify hesap gizlilik sayfasından **Extended Streaming History** arşivini indir. ZIP’i repository dışında tut ve `make import-spotify-history SPOTIFY_HISTORY_ZIP="/tam/yol/Spotify-extended-history.zip"` çalıştır. Yalnız ses parçası geçmişindeki zaman, parça/sanatçı adı ve dinlenen milisaniye alınır. IP adresi, ülke, user-agent, platform, atlama nedeni ve diğer export alanları atılır. Süre, Spotify’ın stream timestamp’i üzerinden saatlik toplama yazılır; bunu saatlere bölüştürüp tahmini başlangıç/bitiş saati üretmeyiz. Varsayılan başlangıç `2025-01-01` İstanbul tarihidir; `START_DATE` ile değiştirebilirsin. Raw ZIP otomatik silinmez; kontrol ettikten sonra kendin silebilirsin.

Her kaynak kendi sabit kayıt kimliğiyle tekrar çalıştırıldığında idempotenttir. API ile export aynı Spotify URI ve timestamp’i verirse birleşir, export’taki gerçek süre korunur; kaynakların timestamp’i farklıysa importer bunları tahminle birleştirmez. Spotify katalog API’sindeki tür alanları kullanılmaz; MusicBrainz’e yalnız sanatçı adı sorgulanır ve benzersiz tam ad eşleşmesi aranır. [MusicBrainz hız sınırına](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting) uymak için istekler en fazla saniyede birdir. Topluluk etiketleri eksik veya belirsiz olabilir. Tür grafiğinde bir parça birden çok türe sayılabilir; bunlar birbirini dışlayan paylar değildir. Tür sorguları Spotify’daki dinleme zamanı ve parça adını MusicBrainz’e göndermez.

### Resmî API adaptörleri

- **WakaTime / yerel Wakapi (`make sync-wakatime`):** `.env` içindeki `WAKATIME_API_KEY` (HTTP `Basic` başlığıyla, URL’de anahtar olmadan) üzerinden `Europe/Istanbul` takvim günleri için yalnızca editör adı ve kodlama aralıklarını (`source=wakatime`, `coding_seconds`) çeker; sonuç aralığı UTC sınırlarına kırpılır, dosya yolları ve dal adları atılır.
- **ListenBrainz (`make sync-listenbrainz`):** `LISTENBRAINZ_USERNAME` (ve özel profiller için HTTP başlığında `LISTENBRAINZ_TOKEN`) ile Spotify’ın 50 parça sınırını aşan sayfalı dinleme geçmişini çeker; aynı Spotify parçası ve zaman damgası mevcut kayıtlarla idempotent birleşir.
- **Google Calendar REST v3 (`make sync-google-calendar`):** `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` ve `GOOGLE_REFRESH_TOKEN` ile zamanlı etkinlik aralıklarını çeker; konum, açıklama ve katılımcı listesini saklamaz.

### Kendi yerel veri toplama API’ımız (`ingest-api`) ve API’ı olmayan kaynaklar

Resmî bulut API’ı bulunmayan masaüstü ve tarayıcı kaynakları için `127.0.0.1:8092` adresinde yalnızca loopback arayüzünü dinleyen **`ingest-api`** (`collector/ingest_api.py`) servisi çalışır. Servis `Authorization: Bearer <LOCAL_INGEST_TOKEN>` başlığını sabit zamanda doğrular (URL sorgu parametresindeki anahtarları reddeder) ve yalnızca `activity_events` ile `source_status` tablolarına yazma yetkili `ingest_writer` rolünü kullanır:

1. **macOS Sistem Ayarları Ekran Süresi okuyucusu (`make sync-macos-screentime`):** macOS **System Settings → Privacy & Security → Full Disk Access** altında Terminal'e okuma izni verildiğinde, Apple'ın yerel `~/Library/Application Support/Knowledge/knowledgeC.db` veritabanını salt okunur (`mode=ro`) açarak `/app/usage` (uygulama süreleri) ve `/app/webUsage` (Safari web sitesi süreleri — yalnızca yalın alan adı, tam URL ve sayfa başlığı olmadan) kayıtlarını `ingest-api`'ye aktarır. Cihaz saatlik toplamında hem Safari hem içindeki web sitesi çift sayılmasın diye web kayıtları `screen_time_web` kaynağıyla ayrılır; "En çok kullanılanlar" listesinde ise tıpkı macOS Ekran Süresi ekranındaki gibi uygulamalar ve siteler birlikte sıralanır. (`knowledgeC.db` Apple'ın dahili şemasıdır; resmî genel API değildir.)
2. **macOS aktif uygulama izleyicisi (`make watch-mac-screen`) ve ActivityWatch köprüsü (`make sync-activitywatch`):** Tam Disk Erişimi vermek istemeyen kullanıcılar için `lsappinfo` (ön plan uygulama adı) ve `ioreg` (`HIDIdleTime`) çıktılarını birleştirip aktif ekran aralıklarını `POST /v1/screen-time` ucuna gönderir veya yerel `ActivityWatch` (`127.0.0.1:5600`) verisini içe aktarır.
3. **Tarayıcı odak mini-uzantısı (`extensions/browser-focus/`):** Chrome/Brave/Arc `chrome://extensions` ekranından ücretsiz "Paketlenmemiş öğe yükle" ile (Chrome Web Store geliştirici kaydı gerekmeden) eklenebilen opsiyonel odak uzantısı.
4. **Yerel Git zaman damgası tarayıcısı (`scan-local-git`):** Seçilen yerel Git klasörlerinde commit mesajlarını hiç okumadan (`git log --format=%H%x09%aI`) yazar zaman damgalarını tarar (`local_git_commits`).

AI token kullanımı toplanmaz veya dashboard’da gösterilmez. Studio’daki haftalık özet kutusu bağımsızdır; API anahtarı olmadan panelin hesapladığı olgularla çevrimdışı çalışır.

### Ekran süresi CSV’si

Beklenen alanlar `id,date,application,category,duration_seconds,operating_system,start,end` şeklindedir:

```sh
docker compose --profile tools run --build --rm \
  -v "/tam/yol/screen-time.csv:/input/screen-time.csv:ro" \
  collector import-screen-csv /input/screen-time.csv
```

`start`/`end` yoksa veri gün toplamı olarak saklanır; belirli bir saat aralığına dağıtılmaz. Böyle satırlar uygulama bazlı toplam panelinde gösterilir, saatlik çizelgeye taşınmaz. Kategori örnekleri `social_media`, `education`, `development`, `communication`, `entertainment`, `productivity`, `utilities` ve `uncategorized`.

macOS Screen Time için Apple resmî bir CSV dışa aktarımı sunmaz; bu nedenle yukarıdaki `make sync-macos-screentime` komutu (Full Disk Access izniyle yerel `knowledgeC.db` üzerinden) veya `make watch-mac-screen` ön plan izleyicisi kullanılır. Hiçbir kaynak bağlanmadıysa paneller boş kalır; sıfır süre veya verimsizlik çıkarımı yapılmaz.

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
