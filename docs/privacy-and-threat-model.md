# Gizlilik ve tehdit modeli

## Veri akışı

- `.env` içindeki parolalar ve API anahtarları container ortam değişkenidir; repo, dashboard JSON, URL, SQL ve normal loglara yazılmaz.
- Grafana yalnızca SELECT yetkili `grafana_reader` hesabını kullanır. Collector DB write hakkına sahiptir.
- GitHub adapter payload içinden mesaj, issue/PR title/body, commit text, kişi adı ve URL’leri saklamaz.
- ICS importer `SUMMARY` course label, UID-derived source key ve start/end alır; DESCRIPTION, LOCATION, attendee ve organizer alanlarını ayrıştırılmış kayda taşımaz.
- AI token kullanımı toplanmaz. Haftalık özet yalnızca panelin hesapladığı istatistikleri, kullanıcı çevrimiçi sağlayıcıyı seçerse doğrudan tarayıcıdan o sağlayıcıya gönderir.
- Ekran süresi app ve kategori düzeyindedir; raw browser history toplanmaz.
- Hava servisine approximate coordinates gönderilir; konum hassasiyeti kullanıcının konfigürasyonudur.

## Sınırlar / riskler

| Varlık | Risk | Azaltım |
|---|---|---|
| GitHub token | Yetkisiz API erişimi | Minimum izin, yalnızca `.env`, key değeri loglanmaz, yetkisiz kaynak çağrısı yapılmaz |
| Haftalık özet sağlayıcı anahtarı | Anahtarın sayfaya erişenlerce okunması | Yalnızca yerel demo; anahtar tarayıcı localStorage’ında tutulur. Çevrimdışı özet anahtar gerektirmez. |
| Local PostgreSQL volume | Cihaz erişimi/yedek kopyası | Loopback-only servis, Docker volume, OS disk şifrelemesi kullanıcı sorumluluğunda |
| ICS ve CSV export’ları | Kişisel program / kullanım paterni | Repo dışında read-only mount; normalize edilmiş allow-list kayıtları DB’ye |
| Location coordinates | Ev/okul çevresi çıkarımı | Yaklaşık alan seçimi, koordinat `.env` veya local DB’de, repo’da yok |
| Grafana admin hesabı | Dashboard/query değiştirme | Anonymous login kapalı, local-only bind |

## Retention ve silme

Ham export içeriği repo veya DB’ye kopyalanmaz; yalnızca normalleştirilmiş alanlar kalıcıdır. ICS/CSV dosyaları Docker’a read-only mount edilir ve bu importer onları silmez. Başarılı import sayısı alındıktan sonra geçici dışa aktarma kopyası kullanıcı tarafından silinebilir. Normalized DB verisi kullanıcı silene kadar local volume’da kalır. `docker compose down -v` bu verileri geri alınamaz şekilde kaldırır; bu işlem bu implementasyon sırasında yapılmadı.

## Bilinmeyenler

Private GitHub event görünürlüğü token izinleriyle canlı doğrulanmadı. Antigravity/Cline/Codex/Manus/Gemini yerel/export formatı için kullanıcı dosyası veya key kullanılmadı. Bu kaynaklar verified gibi işaretlenmez.
