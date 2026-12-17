# Dashboard specification

Varsayılan zaman aralığı son 7 İstanbul takvim günü, timezone `Europe/Istanbul`, dashboard sorgu yenilemesi 5 dakikadır. `dataset_kind` değişkeni `synthetic` ve `personal` kayıtlarını birbirinden ayırır.

| Panel | Kaynak / ölçüm | Birim | Null ve yorum |
|---|---|---|---|
| Haftalık zaman ısı haritası (özel panel) | `hourly_activity`: GitHub event, aralığı bilinen ekran kullanımı, ders, Spotify parça/süre ve Mac uyku aralığı | Seçili metriğin kendi birimi | `—` veri yok/kapsam dışı, `0` bilinen kapsamda sıfırdır. API dinleme süresi bilinmez. Mac'in uyanık olması çalışma değildir. |
| GitHub etkinliği | Saatlik event type sayımı | event count | Sadece API’nin coverage aralığında boş saat zero olabilir. Push timestamp push zamanı olarak açıklanır. |
| Ekran süresi | App category ve app başına toplam | hours | Yüksek ekran süresi verimlilik anlamına gelmez; daily totals saat aralığına yayılmaz. |
| Ders programı | ICS course label ve UTC interval | tarih/saat | Ders dışı zaman boş kabul edilmez. |
| Saatlik hava | temperature, precipitation amount/probability, data kind | °C, mm, % | Historical reanalysis ile forecast farklı etiketlenir. Korelasyon nedensellik değildir. |
| Spotify türleri | `music_plays` ve MusicBrainz artist genre eşleşmesi | Dinlenen parça sayısı | Etiketler topluluk verisidir; bir parça birden çok türe yazılabilir, API dinleme süresi bilinmez. |
| Kaynak durumu | source status/coverage/freshness | status + timestamps | `pending`/`partial` veri yokluğunu sıfıra çevirmez. |

Özel panel Grafana query DataFrame’inden alanları okur; `title`, `showWeather`, `rowsToShow` ve `developerName` seçenekleri vardır. Grafana panellerine büyük join yükü vermez; aggregate view PostgreSQL’dedir.
