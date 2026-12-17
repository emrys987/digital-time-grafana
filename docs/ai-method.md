# AI haftalık özet: yöntem ve sınırlar

Amaç: yapay zekâyı "veriyi yorumlayan" değil, **panelin kendi hesapladığı istatistikleri kelimeye döken** bir araç olarak kullanmak. Sayıları panel üretir, model yalnızca anlatır, panel de modelin yazdığı her sayıyı geri kontrol eder.

## Akış
1. **İstatistik önce** (`plugin/src/insights.ts`). Panel tarayıcıda şunları hesaplar:
   - günlük duygu ortalaması (1–5);
   - duygu ile Mac uyku saati, GitHub olayı, dinlenen müzik ve ekran saati arasındaki Pearson r;
   - her r için **permütasyon p değeri** (2000 karıştırma, sabit tohumla; aynı veri her zaman aynı p'yi verir);
   - uyku orta noktası (dairesel ortalama), yağışlı ve kuru saat karşılaştırması.
   En az 5 gün çifti yoksa korelasyon hiç üretilmez.
2. **Olgu cümleleri.** Her sayı Türkçe bir olgu cümlesine yazılır ve `values` listesiyle birlikte saklanır. p ≥ 0,05 olanlar cümlede "anlamlı değil" diye işaretlenir.
3. **Model (Anthropic veya OpenRouter).** Seçilen sağlayıcıya (Anthropic Messages API veya OpenRouter Chat Completions API) yalnızca bu olgu cümleleri gider (ham olay, uygulama adı, şarkı, prompt gitmez). Kullanıcı model adını kutudan değiştirebilir (varsayılan `claude-sonnet-4-5` / `anthropic/claude-sonnet-4.5`). Sistem mesajı yeni sayı uydurmayı, hesap yapmayı ve neden-sonuç dilini yasaklar.
4. **Doğrulama (grounding check).** Yanıttaki her sayı olgulardaki `values` ile karşılaştırılır (yuvarlama payı 0,011). Sonuç kutuda "6/6 sayı veriyle doğrulandı" ya da "doğrulanmayan: 42" diye gösterilir.
5. **Çevrimdışı özet.** Anahtar yoksa ya da API'ye ulaşılamazsa olgular doğrudan birleştirilir; özellik yine çalışır.

## Neden böyle
- Modelin en sık yaptığı hata sayı uydurmak. Panel bunu görünür kılıyor, saklamıyor.
- 7 günlük veride tek bir r anlamlı çıkmaz; permütasyon p bunu dürüstçe gösterir ve model "belirgin değil" demeye zorlanır.
- Gizlilik: Anthropic ve OpenRouter anahtarları sağlayıcı başına ayrı `localStorage` anahtarlarında durur; bir sağlayıcı seçilince diğer sağlayıcının anahtarı kullanılmaz. Anahtar repoya veya sunucuya yazılmaz. Doğrudan tarayıcı çağrısı anahtarın o sayfaya erişen herkesçe okunabilmesi anlamına gelir; bu yüzden yalnızca yerel demo için uygundur, paylaşılan/yayınlanmış Grafana kurulumunda kullanılmamalıdır. Önceki tek anahtar ayarı yalnızca `sk-ant-` veya `sk-or-` önekiyle güvenle tanınırsa doğru sağlayıcıya taşınır.

## Bilinen sınırlar
- Küçük örneklem (genelde 7 gün): sonuçlar yön gösterir, kanıt değildir.
- Mac uykusu gerçek uyku değildir.
- Doğrulama yalnızca **sayıları** kontrol eder; cümlenin anlamını (örneğin yanlış yorum) denetlemez.
- Doğrudan tarayıcıdan API çağrısı yalnızca yerel kullanım içindir; sayfaya erişen kullanıcılar tarayıcıda saklanan anahtarı okuyabilir. Paylaşılan bir sunucuda API çağrısı gizli anahtarı tutan bir arka uç üzerinden yapılmalıdır.

## Nasıl denenir
- Anahtarsız: Studio görünümünde "Özetle" → çevrimdışı özet.
- Anahtarlı: Sağlayıcı menüsünden Anthropic veya OpenRouter'ı seç, o sağlayıcının API anahtarını kaydet ve ilgili özet düğmesine bas. API hatasında "Çevrimdışı özet" düğmesiyle panelin hesapladığı olguları kullan.
- Testler: `make test` Python, panel, datasource ve browser extension testlerini çalıştırır.
