# EventRadar Quick Add — Tarayıcı Eklentisi

[English Documentation](README.md)

Web'de gezinirken karşılaştığınız teknoloji etkinliklerini tek tıkla **EventRadar**'a ekleyin.

## Nasıl Çalışır?

1. **Anlık Veri Çekme (<50ms):** Herhangi bir sayfada eklenti ikonuna tıkladığınızda, sayfadaki yapılandırılmış verileri (`schema.org/Event` JSON-LD, OpenGraph etiketleri, `<time>` öğeleri ve sayfa başlığı/URL) anında okuyarak formu doldurur.
2. **İsteğe Bağlı Akıllı Doldurma (Opt-in Smart Autofill):** Varsayılan olarak kapalıdır. Kullanıcı, açılır penceredeki **Smart Autofill** anahtarı üzerinden (tek seferlik ~350 MB arka plan indirmesi bildirimiyle) açıkça onay vererek etkinleştirebilir. Etkinleştirildiğinde, sayfanın meta verilerinde tarih veya açıklama eksikse yerel model yalnızca boş ve elle değiştirilmemiş alanları doldurur. Onay verilmeden hiçbir indirme veya arka plan işlemi yapılmaz.
3. **Sorunsuz Geri Çekim (Fallback):** WebGPU desteği olmayan ortamlarda veya kısıtlı tarayıcı sayfalarında (`chrome://`) hata vermeden anlık meta veri çıkarma ve manuel giriş ile çalışmaya devam eder.
4. **Doğrudan Gönderim:** Etkinliği EventRadar'ın `POST /api/event-requests` endpoint'ine iletir.

## Kurulum (Chrome / Chromium)

1. Bağımlılıkları yükleyin ve eklentiyi derleyin:
   ```bash
   cd extension
   npm install
   npm run build
   ```
   *(Lokal backend `http://localhost:8000` ile test etmek için `npm run build` yerine `npm run build:local` komutunu çalıştırın.)*
2. Tarayıcınızda `chrome://extensions` adresini açın.
3. Sağ üstten **Geliştirici modu (Developer mode)** seçeneğini aktif edin.
4. **Paketlenmemiş öğe yükle (Load unpacked)** butonuna tıklayın ve `extension/dist` klasörünü seçin.
5. **EventRadar Quick Add** eklentisini araç çubuğuna sabitleyin.

## Kullanım

1. Herhangi bir etkinlik sayfasına, blog yazısına veya duyuru sayfasına gidin.
2. Araç çubuğundaki **EventRadar Quick Add** ikonuna tıklayın.
3. Otomatik doldurulan alanları (URL, Başlık, Tarih, Açıklama) kontrol edin ve isterseniz e-posta adresinizi ekleyin.
4. **Submit Event** butonuna tıklayın.

## Geliştirme ve Test

- **İzleme modu (Watch):** `npm run dev`
- **Birim testleri:** `npm test`
- **Prodüksiyon derlemesi:** `npm run build` (`https://eventradar.dev`)
- **Lokal backend derlemesi:** `npm run build:local` (`http://localhost:8000`)
