# Mimari

## Seçilen MVP mimarisi

```text
ICS / CSV / Resmi HTTP API'lar (GitHub, Spotify, WakaTime, ListenBrainz, Google Calendar, Open-Meteo)
        │  Python collectors (allow-list normalization, retries, pagination)
        ▼
PostgreSQL (local Docker volume; UTC; idempotent keys; source coverage)  ◄── mood-api (127.0.0.1:8091, mood_writer)
        │                                                                ◄── ingest-api (127.0.0.1:8092, ingest_writer)
        │  SQL view performs hourly aggregation and known-coverage checks       ▲
        ▼                                                                       │
Grafana OSS ── custom Studio/Heatmap panel + Mood datasource + standard panels  └── macOS app watcher / browser focus ext / local git scanner
```

Grafana PostgreSQL’e yalnızca `grafana_reader` rolüyle bağlanır. Collector bağlantısı, duygu servisi (`mood_writer`) ve yerel veri toplama servisi (`ingest_writer`) birbirinden ayrı, en az yetkili veritabanı rollerini kullanır. Token’lar ortam değişkenlerinde veya HTTP `Authorization` başlığında tutulur; dashboard JSON, query ve URL’lere eklenmez. PostgreSQL, Grafana, `mood-api` ve `ingest-api` portları yalnızca loopback (`127.0.0.1`) arayüzüne bağlanır.

## Alternatifler

| Alternatif | Artı | Eksi | Bakım / gizlilik |
|---|---|---|---|
| SQLite + yerel dosya | Kurulum kolay; tek dosya | Grafana bağlantısı ve eşzamanlı yazma daha fazla ek iş | Düşük bakım; dosya yedeği kolay ama yanlışlıkla kopyalanabilir |
| PostgreSQL + collector + Grafana (seçildi) | SQL zaman bucket’ı ve join; idempotent import; Grafana Postgres datasource yerleşik | Docker ve DB yönetimi gerekiyor | Orta bakım; tüm veriler yerel named volume’da |
| Yönetilen DB / bulut ingestion | Birden çok cihazdan erişim | Secret, ağ ve dağıtım yönetimi; kişisel veri dışarı çıkar | Daha yüksek bakım ve gizlilik yüzeyi |

MVP kişisel ve küçük ölçekli olduğundan lokal PostgreSQL seçildi. TimescaleDB, Superset ve ayrı veri lake’i şu aşamada gerekli değil.

## Collector davranışı

- Her adapter bağımsız ve idempotenttir; `(dataset_kind, source, source_record_id)` primary key ile upsert yapar.
- HTTP client timeout kullanır; 429, rate limit, geçici ağ ve 5xx hatalarını sınırlı exponential backoff ile tekrar dener.
- GitHub sayfalanır; Events API kapsam sınırı `source_status` tablosuna aktarılır.
- ICS recurrence ve exception tarihleri normalizasyonda genişletilir.
- Screen-time CSV importer yalnızca izinli alanları seçer. Bilinmeyen sütunlar veritabanına yazılmaz.
- Hava durumunda lokasyon ve geçerlilik aralıkları ayrıca tutulabilir; her hava verisi `historical_reanalysis` veya `forecast` olarak etiketlenir.

## Günlük yenileme

Dashboard sorguları beş dakikada bir yenilenir. Harici kaynak yenilemesi `make daily-refresh` ile elle çalıştırılabilir; `make install-daily-refresh` macOS LaunchAgent’ını her gün 07:00 yerel saatte çalışacak şekilde kurar. Görev kullanıcı oturumu ve Docker Desktop açıkken GitHub/hava/Spotify kaynaklarını yeniler, Mac güç durumu kayıtlarını yerel makineden içeri alır.
