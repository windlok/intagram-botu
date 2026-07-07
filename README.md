# 📱 Instagram Hikâye Beğeni Botu

Instagram'da takip ettiğiniz kişilerin hikâyelerini (stories) **otomatik olarak beğenen** bir masaüstü uygulaması.

Hiç kod bilmeyen biri bile rahatça kullanabilir. Tek yapması gereken: kullanıcı adını ve şifresini yazıp **BAŞLAT** butonuna basmak.

---

## 📥 Nasıl Kullanılır?

### 1. Hazır EXE ile (Önerilen — Hiçbir Şey Kurmanız Gerekmez)

1. `InstagramHikayeBegeni.exe` dosyasını **çift tıklayın**
2. Açılan pencerede:
   - **Kullanıcı Adı** ve **Şifre** alanlarını doldurun
   - **Maks. Beğeni** sayısını ayarlayın (tek çalıştırmada kaç hikâye beğenilecek)
   - **Beğeni Oranı** çubuğu ile ne kadar sıklıkla beğenileceğini belirleyin (%70 = 10 hikâyeden 7'si beğenilir)
3. **🚀 BAŞLAT** butonuna basın
4. Sol alttaki siyah ekrandan canlı işlemleri takip edin
5. Durdurmak için **⏹ DURDUR** butonuna basın

**Hiçbir şey kurmanız gerekmez.** Terminal açılmaz, kod görmezsiniz.

---

### 2. Kendiniz Derlemek İsterseniz (Geliştiriciler İçin)

```powershell
# 1. Kütüphaneleri yükleyin
pip install -r requirements.txt

# 2. EXE olarak derleyin
pip install pyinstaller
pyinstaller --onefile --windowed --name "InstagramHikayeBegeni" instagram_bot_gui.py

# 3. Derlenen EXE "dist/" klasöründe hazır
```

Veya `build_exe.bat` dosyasına çift tıklayarak da aynı işlemi yapabilirsiniz.

---

## ⚙️ Özellikler

| Özellik | Açıklama |
|---|---|
| **Görsel Arayüz** | Tkinter ile yapılmış, sade ve anlaşılır bir arayüz |
| **Session Kalıcılığı** | İlk girişten sonra oturum kaydedilir, tekrar giriş yapmanız gerekmez |
| **Akıllı Beğeni** | Tüm hikâyeleri değil, ayarladığınız oranda beğenir (insan gibi davranır) |
| **Rastgele Bekleme** | İşlemler arasında 2-10 saniye rastgele bekler, Instagram'a bot sinyali gitmez |
| **Batch İşleme** | Her 10 işlemde bir 30-90 saniye mola verir |
| **Günlük Limit** | Günde maksimum 200 beğeni ile sınırlıdır (hesabın spam yememesi için) |
| **Isınma Fazı** | İlk 5 işlem daha yavaştır, aniden hızlanmaz |
| **Hata Yönetimi** | İnternet yavaşlasa veya hikâye bitse bile çökmez, hatayı gösterip devam eder |
| **Otomatik Kayıt** | Günlük beğeni sayısı kaydedilir, ertesi gün sıfırlanır |

---

## 🛡️ Anti-Ban / Güvenlik

Bu bot, **Selenium (tarayıcı) yerine instagrapi API** kullanır. Bu sayede:

- ✅ Tarayıcı parmak izi tespit edilmez
- ✅ WebDriver algılanmaz
- ✅ CAPTCHA gelme riski çok düşüktür
- ✅ API tabanlı olduğu için çok daha hızlıdır

Ayrıca bot, bir insan gibi davranmak için:
- Rastgele sürelerle bekler
- Her hikâyeyi beğenmez (ayarladığınız oranda beğenir)
- Bazı kullanıcıları tamamen geçer
- Toplu işlem yapmaz, araya molalar koyar

---

## ⚠️ Uyarılar

- **Kendi hesabınızda kullanmanız önerilir.** Başka hesaplarda kullanım Instagram'ın hizmet şartlarına aykırı olabilir.
- Aşırı kullanımda hesabınız geçici olarak kısıtlanabilir. Bu nedenle günlük limit 200 olarak ayarlanmıştır.
- İlk kullanımda Instagram güvenlik kodu isteyebilir (nadiren). Bu durumda terminal sürümünü kullanmanız gerekir.

---

## 📂 Dosya Yapısı

```
instagram_bot_gui.py    # Ana uygulama (kaynak kod)
requirements.txt        # Bağımlılıklar
build_exe.bat           # EXE derleme aracı
README.md               # Bu dosya
session.json            # (otomatik oluşur) Kayıtlı oturum
daily_stats.json        # (otomatik oluşur) Günlük istatistik
```

---

## 🔧 Teknik Detaylar

- **Dil:** Python 3.10+
- **Arayüz:** Tkinter / ttk
- **API:** instagrapi (Instagram Private API)
- **EXE:** PyInstaller ile tek dosya
- **Boyut:** ~40-50 MB (Python yorumlayıcısı gömülüdür)

---

## 🐛 Hata / Öneri

Bir sorunla karşılaşırsanız veya öneriniz varsa GitHub üzerinden issue açabilirsiniz.
