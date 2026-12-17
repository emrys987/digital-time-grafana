# Karar günlüğü

## 2026-12-06

- **MVP yerel-only PostgreSQL + Grafana.** Kaynak ve dashboard gizliliği için seçildi; Docker gerekir.
- **Önce sentetik demo.** İlk ekran gerçek kullanıcı verisi içermeden kullanılabilir.
- **Custom panel zorunlu ödev çıktısı.** Plugin `digital-time-panel`; UI’da “Developed by Student” gösterir (Git identity ilk adı Student; panel seçeneğinden değiştirilebilir).
- **UTC sakla / Europe-Istanbul göster.** Gün aralıkları timezone-aware half-open UTC aralığına çevrilir; DST dönüşümü test edilir.
- **GitHub Events API ilk connector.** Event zamanı kullanılır; push timestamp commit author tarihi diye adlandırılmaz. 30 günlük/300 event sınırı coverage olarak belirtilir.
- **Eksik veriyi sıfırdan ayır.** SQL zero değerini yalnızca source coverage aralığı içinde üretir; coverage yoksa `NULL`.
- **ICS yalnızca ders label’ı ve aralıkları.** Konum/açıklama alanları normalize edilmiş kayıtta yok.
- **AI prompt/yanıt yok.** OpenRouter metrikleri runtime metadata discovery ile seçilir; Cline/Codex/Manus/Gemini/Antigravity formatı doğrulanana kadar CSV fallback.
- **Screen-time export belirsiz.** CSV importer hazır; macOS export ve Android helper sonraki fazda.
- **Hava Open-Meteo.** Historical reanalysis ve forecast ayrı status key ile saklanır; koordinatlar kullanıcı konfigürasyonuna bağlı.
- **MVP başlangıcında günlük scheduler yüklenmedi.** İlk planda script sağlanıp cihaz kurulumu sonraya bırakılmıştı; 2026-12-09 kararını aşağıda güncelledik.

## 2026-12-09

- **Günlük yenileme macOS LaunchAgent ile zamanlanır.** Kullanıcının isteğiyle `make install-daily-refresh` her gün saat 07:00 yerel saate kurar; `make uninstall-daily-refresh` geri alır. Script yalnız kaynak verilerini upsert eder; Mac güç durumu logunu ham dosyaya yazmaz.

## 2026-12-13

- **Panel geliştirici adı düzeltildi.** Varsayılan “Student” yerine “Deniz Karasakal & Tunahan Taçkın”; dashboard ve `plugin.json` yazarı da güncellendi.
- **Studio görünümü eklendi (`viewMode: studio`).** Blok kartlar (ortalama süre, Mac uyku ortası, GitHub, Spotify, AI token), haftanın izometrik oturum şeridi, kaynak bazında süre payları ve hava–etkinlik karşılaştırması. Kart verisi olmayan kaynakta “veri yok” yazar, sıfır göstermez. Hava karşılaştırması iki tarafta da en az 6 bilinen saat ister ve nedensellik iddia etmez. AI oturumları kod saatleriyle örtüştüğü için 3D şeritte çizilmez; toplamı kendi kartındadır. Yazı tipi Helvetica Neue kesimleridir (Mac dışında Helvetica/Arial'a düşer).
- **Isı haritası studio stiline geçti.** Kağıt zemin, kare hücreler, kare ölçüt düğmeleri. Renk tüm ölçütlerde aynı geçiş: az neon sarı, orta yeşil, çok mavi; 0 açık gri, veri yok çerçeveli boş kutudur.

## Açık varsayımlar

- Grafana ve Postgres Docker image’ları internet erişimi olan ilk kurulumda çekilecek.
- Grafana/Postgres container, secret değerlerini host `.env` dosyasından alacak.
- Mood logging: the studio view has 1–5 buttons (Daylio scale: Süper, İyi, İdare, Kötü, Berbat). Blocks run from grey (1) to pink (5), and day means blend between the steps. The score and word are always written on the block, so the colour is never the only cue. Days without an entry are a dashed empty box, never 0.
- Grafana keeps its read-only `grafana_reader` role. Clicks go to a small local service (`mood-api`, `python -m collector serve-mood`, 127.0.0.1:8091). It accepts only `POST /mood` with JSON from the Grafana origin and writes through a `mood_writer` role that can only SELECT/INSERT `mood_entries`. Existing databases: `make migrate`, then `make mood-writer MOOD_WRITER_PASSWORD=...`.
- 2026-12-16: AI özeti Anthropic SDK yerine doğrudan `fetch` kullanıyor (panel paketi 1,9 MB'dan 82 KB'a indi, doğrulanamayan beta parametreleri kaldırıldı). Yanıt doğrulaması sahte bir Messages API sunucusuyla Grafana'da denendi: iyi yanıt 6/6, uydurulmuş "42" sayısı "doğrulanmayan: 42" diye işaretlendi. Gerçek API anahtarıyla uçtan uca deneme yapılmadı.

## 2026-12-17

- **Resmî API katmanı genişletildi.** `sync-openrouter` çalışma zamanı meta keşfiyle saatlik/günlük token ve maliyet çeker; `sync-wakatime` (`coding_seconds`), `sync-listenbrainz` (sayfalı dinleme geçmişi; URL yerine başlıkta token) ve `sync-google-calendar` zamanlı etkinlik adaptörleri eklendi. Last.fm URL sorgusunda `api_key` zorunlu tuttuğu için gizlilik kuralı gereği onun yerine başlık tabanlı ListenBrainz seçildi.
- **API'ı olmayan kaynaklar için kendi yerel `ingest-api` servisimiz (`127.0.0.1:8092`) kuruldu.** En az yetkili `ingest_writer` PostgreSQL rolü ve sabit zamanlı `Bearer` doğrulamasıyla çalışır. `watch-mac-screen` (`lsappinfo` + `ioreg` idle kontrolü, pencere başlığı yok), `sync-activitywatch`, `extensions/browser-focus` (yalnızca yalın alan adı, tam URL reddi), `import-local-ai-logs` ve `scan-local-git` bu mimariye bağlandı. Mobil (telefon) webhook entegrasyonu şimdilik kapsam dışı bırakıldı.
- **Studio AI özeti çoklu sağlayıcıya açıldı.** `AiSummary.tsx` hem Anthropic Messages API hem OpenRouter Chat Completions API ile seçilebilir model adı üzerinden aynı sayı doğrulama (`groundingCheck`) denetimini çalıştırır.
- **AI token kullanımı kapsamdan çıkarıldı.** OpenRouter kullanım senkronizasyonu, CSV/yerel log importu ve `/v1/ai-usage` alımı kaldırıldı. Dashboard ve haftalık zaman görünümü token metriklerini sunmaz; eski veritabanı alanları ve kayıtları silinmez. Studio haftalık özeti ve isteğe bağlı metin sağlayıcıları bağımsız şekilde korunur.
