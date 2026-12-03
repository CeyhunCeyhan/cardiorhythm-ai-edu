# CardioRhythm AI · Öğrenci → eğitici → öğrenci pilotu

Temel dal: `student-photo-ai-review`, commit `a9b76b517fcb4ae1a3fdc21ba1ca37fb4f91361a`.

- Sabit sentetik EKG, bir öğrenci notu ve bir eğitici cevabı.
- Eğitici kendi ekranında gönderileri görür. Öğrenci yalnız kendi kaydını görür. Çift gönderim ikinci kayıt açmaz.
- Pilot alanının ağ üzerinden AI çağrısı veya fotoğraf yüklemesi yok. Mevcut ayrı fotoğraf alanına dokunulmadı.
- Başlangıçta kapalı. Yerel deneme için mevcut test hesaplarıyla Streamlit Secrets'e aşağıdaki bölümü **yalnızca özel test ortamında** ekleyin. Gerçek öğrenci/hasta verisi kullanmayın.

```toml
[pilot_feedback]
enabled = true
db_path = "/mutlak/ozel/kalici/klasor/pilot_feedback.sqlite3"
```

Bu tasarım tek uygulama örneği ve tek SQLite dosyası içindir. Dizin önceden var olmalı, yalnız uygulama hesabı erişebilmelidir. Dosyayı Git'e koymayın. Sunucu yeniden dağıtımlarında kalıcı depolama doğrulanmadan bu kopyayı sınıfa açmayın. Bir pilot döneminde takma, benzersiz test hesapları kullanın; hesabın kullanıcı adı dönem içinde başka birine verilmemeli. Pilot kapanışında test kayıtlarını saklama/silme sorumluluğu proje sahibindedir.

Test: `python -m unittest -v test_pilot_feedback test_student`
Uygulamanın giriş noktası: `streamlit run student_app.py`.

Canlı kabul: test iPhone/Android'de öğrenci → eğitici → öğrenci akışını tekrarla; yenileme/yeniden giriş ve 10–15 gerçek tarayıcı oturumunu ayrıca doğrula. Veritabanı testi 15 eşzamanlı yazımı kontrol eder; cihaz ve dağıtım provası yerine geçmez.
