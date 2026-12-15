# Veri Kaynakları ve Kullanım Politikası (Data Sources & Usage Policy)

TechEventRadar, öğrencilerin ve geliştiricilerin Türkiye'deki herkese açık teknoloji etkinliklerini tek ekranda keşfedebilmesi için çalışan açık kaynaklı bir etkinlik dizinidir.

---

## 1. Hangi Veriler Toplanır?

TechEventRadar yalnızca herkese açık (public) etkinlik sayfalarından **temel dizin meta verilerini** okur:
- Etkinlik başlığı, tarihi ve son başvuru tarihi
- Konum türü (online / yüz yüze / hibrit) ve şehir/mekân bilgisi
- Kategori etiketi (hackathon, bootcamp, seminer, atölye, konferans)
- Kısa özet ve **orijinal başvuru bağlantısı**

**Toplanmayanlar:** Giriş (login) gerektiren alanlar, kişisel veriler, katılımcı listeleri veya ödeme/başvuru formları taranmaz. Başvurular her zaman doğrudan orijinal kaynak platformunda gerçekleşir.

---

## 2. Aktif Kaynaklar

| Kaynak | Çalışma Biçimi | Sıklık |
| --- | --- | --- |
| TechCareer | Tarayıcı (Selenium) | Günlük planlı koşu |
| Youthall | Tarayıcı (Selenium) | Günlük planlı koşu |
| Akbank Gençlik | Tarayıcı (UC) | Günlük planlı koşu |
| Pupilica | Tarayıcı (UC) | Günlük planlı koşu |
| Kodluyoruz | HTTP | Günlük planlı koşu |
| Anbean | HTTP | Günlük planlı koşu |
| Coderspace | Tarayıcı (UC) | Günlük planlı koşu |
| Tech Istanbul | HTTP API | Günlük planlı koşu |
| Patika.dev / Skillcamp | HTTP | Günlük planlı koşu |
| Komünite | HTTP | Günlük planlı koşu |

---

## 3. Sorumlu Veri Toplama İlkeleri

- **Açık atıf ve yönlendirme:** Her etkinlikte kaynak platform adı gösterilir ve kullanıcı doğrudan orijinal etkinlik sayfasına yönlendirilir.
- **Düşük frekans:** Tarayıcı/HTTP istekleri yalnızca günlük planlı tarama döngüsünde (`scripts/run_daily_scrape.py`) ve sınırlı yeniden deneme (retry) politikasıyla çalışır; kaynak sunuculara agresif yük bindirilmez.
- **Otomatik uzlaştırma (Reconciliation):** Orijinal kaynaktan kaldırılan veya süresi geçen etkinlikler bir sonraki taramada otomatik olarak pasifleştirilir / arşivlenir.
- **Kişisel veri yok:** Kullanıcıların site içi favori ve filtre tercihleri hesap açmadan tarayıcıda tutulur; analitik tarafında çerezsiz birinci taraf sayaç kullanılır.

---

## 4. Kaldırma / Opt-Out Talebi

Bir platform veya etkinlik organizatörü olarak etkinliklerinizin TechEventRadar'da dizinlenmesini istemiyorsanız veya hatalı bir bilginin güncellenmesini talep ediyorsanız:
- [GitHub Issues](https://github.com/Metrohan/eventradar.dev/issues) üzerinden bir kayıt açabilir, veya
- [eventradar.dev](https://eventradar.dev) üzerindeki geri bildirim/öneri kanalından ulaşabilirsiniz.

Doğrulanan kaldırma ve opt-out taleplerinde ilgili etkinlik veya kaynak en kısa sürede pasifleştirilir ve tarama kataloğundan çıkarılır.

---

## English Summary

TechEventRadar indexes only publicly accessible event metadata (title, dates, location/attendance mode, category tags, brief summary, and direct canonical application URL) from 10 public Turkish tech-event platforms on a low-frequency daily schedule.

- **Attribution first:** Every listing credits its source and sends applicants directly to the original platform.
- **No auth-gated or personal data:** Only public listing pages/APIs are fetched.
- **Automatic reconciliation:** Events removed from their upstream source are automatically deactivated on the next run.
- **Takedown / opt-out:** Platform owners or organizers can request immediate removal or exclusion via [GitHub Issues](https://github.com/Metrohan/eventradar.dev/issues) or the feedback channel on [eventradar.dev](https://eventradar.dev).
