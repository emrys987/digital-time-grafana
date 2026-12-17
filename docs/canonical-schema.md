# Canonical schema

## `activity_events`

| Alan | Tür | Anlam |
|---|---|---|
| `dataset_kind` | enum `personal` / `synthetic` | Kişisel kayıtları demo fixture’larından ayırır |
| `source`, `source_record_id` | text | Idempotent kaynak kimliği; birlikte primary key |
| `event_type` | text | commit push, PR, issue, review, class, app use, weather hour |
| `occurred_at_utc` | `timestamptz` | Saklama ve SQL hesaplamasında UTC zaman |
| `timestamp_precision` | enum | `day`, `hour`, `minute`, `second`, `interval`; kesinlik kaybolmaz |
| `source_timezone` | text | Kaynak saat dilimi; ders ve yerel exportlarda Europe/Istanbul olabilir |
| `start_utc`, `end_utc` | `timestamptz?` | Aralık biliniyorsa; günlük toplamda `NULL` |
| `duration_seconds` | bigint? | Kaynağın verdiği süre; bilinmiyorsa `NULL` |
| `repository`, `course_label`, `provider`, `model`, `application_name`, `app_category` | text? | Kaynakla ilgili onaylı etiketler; provider/model legacy veriler için tutulur |
| token ve maliyet alanları | bigint/numeric/text? | Eski kayıtlarla uyumluluk için şemada kalır; yeni AI kullanımı alınmaz veya gösterilmez |
| hava alanları | numeric/int? | Sıcaklık, precipitation probability/amount, weather code, location, historical/forecast |
| `source_method` | text? | `api`, `export`, `manual`, `local_log` |
| `metadata` | jsonb | MVP normalizer boş obje yazar; raw prompt/yanıt depolanmaz |
| `collected_at_utc` | `timestamptz` | Ingestion zamanı |

## Müzik ve cihaz güç durumu

`music_plays` Spotify parçalarını allow-list alanlarıyla tutar: parça/sanatçı adı ve ID'si, dinleme zamanı, kaynağın API/export olduğu ve export varsa gerçek `listened_ms`. Yakın geçmiş API'si süre vermediği için bu alan `NULL` kalır. `music_artists` ve `music_artist_genres` benzersiz MusicBrainz ad eşleşmesini ve topluluk tür etiketlerini saklar; eşleşmeyenler `unmatched` veya `ambiguous` kalır.

`activity_events` içinde `source=mac_power`, `event_type=system_sleep` satırları açık Sleep/Wake eşleşmesidir. `duration_seconds` Mac'in uyku aralığıdır; biyolojik uyku ölçüsü değildir. `source_status` kapsamı `partial` olarak tutulur çünkü macOS güç tanılama kayıtlarının saklama penceresi garanti edilmez.

## `source_status`

Kaynak başına dataset ve `coverage_key` ile son deneme, son başarı, coverage başlangıç/bitiş UTC ve açıklama tutar. `status` `pending`, `complete`, `partial`, `error` veya `not_available` olabilir. Kapsama aralığı boşsa o saat için zero üretilemez. Birden çok dönemli hava verisi `historical` ve `forecast` key’leriyle saklanır.

## `hourly_activity` view

UTC saat bucket’ında büyük birleştirmeleri SQL’de yapar. Kaynak event’i varsa ölçüm değerleri korunur. Event yokken yalnızca bir `source_status` coverage aralığı saati kapsıyorsa 0 üretilir; değilse `NULL`. Eski AI kullanım kayıtları view tarafından göz ardı edilir. `spotify_play_count` parça zamanı saatine, `spotify_listened_seconds` yalnız bilinen export sürelerine göre gruplanır; `mac_sleep_seconds` açık uyku aralıklarını saate böler.

## Kullanıcıya gösterim

Grafana dashboard timezone’u `Europe/Istanbul`. Tarih aralığı kullanıcı takvim günleri için önce Istanbul gece yarısından UTC’ye dönüştürülür; saklama her zaman UTC’dir. DST testi 23 saatlik Berlin geçiş gününü ve Istanbul yaz/kış UTC+3 dönüşümünü kapsar.
