# 0.4.0 inceleme kaydı

Üç turda Gemini ve Claude'a mimari davranışlar metinle anlatıldı. İki model de örnek hata ve test önerdi. Kaynak kodu, oturum bilgileri ve özel depo adresi paylaşılmadı. Antigravity çalışma ortamı üç kontrolde de çevrimdışıydı. Bu inceleme gerçek cihaz testinin yerini tutmaz.

| Tur | Öneri | Uygulama ve kontrol |
|---|---|---|
| 1 · Gemini | Ağ gecikmesi izleyici döngüsünü durdurmasın. | Her kanal ayrı iş parçacığı kullanır. Sahte uç nokta 10 saniye beklerken yerel izin altı kez kontrol edildi. |
| 1 · Claude | İkinci yazıcı eski kararı geri yükleyebilir. | Harici kilit dosyası izleyici ömrü boyunca tutulur. Sinyal atomik değişse bile ikinci yazıcı reddedilir. |
| 2 · Gemini | Eksik sensörler genel sonuçta fark edilsin. | Altı alanın kaçından veri geldiği gösterilir. Sıfır fan ve etkin olmayan ısıl sınırlama geçerli ölçümlerdir. |
| 2 · Claude | Eski sonuç olumlu görünmeye devam etmesin. | Bağımsız zamanlayıcı ve sekme görünürlüğü kontrolü sekiz saniye sonra sonucu geçersiz gösterir. |
| 3 · Gemini | Sistem kodlamasına bağımlılıktan kaçının. | Ayarlar ve metin kaynakları UTF-8 olarak okunur. ASCII yerel ayarında 50 dilin yüklenmesi sınandı. |
| 3 · Claude | Çalışma klasörü ve Türkçe dizin adlarını sınayın. | Paket kaynakları importlib.resources üzerinden yüklenir. Wheel farklı bir klasörde ve Türkçe karakterli yolda, zipapp ayrı işlemde test edildi. |

## Tekrarlanabilir kontroller

Python 3.10 veya üzeri gerekir. Testlerde fiziksel GPU gerekmez. Tarayıcı testi canlı modda erişilebilen sensörleri salt okunur olarak sorgular.

    python -m unittest
    python tests/queue_smoke.py
    python tests/browser_smoke.py
    python tools/portable.py GPU-Sentinel.pyz
    python -m pip wheel --no-deps -w dist .
    python tests/portable_smoke.py dist/gpu_sentinel_local-0.4.0-py3-none-any.whl GPU-Sentinel.pyz

Kuyruk testi POSIX sistemde sahte nvidia-smi kullanır. Tarayıcı testi Playwright ve Chromium gerektirir. CHROMIUM değişkeni tarayıcı yolunu seçer. Fiziksel Windows tepsisi, gerçek NVIDIA sürücüsü, Windows dosya kilidi ve gerçek bildirim teslimatı saha doğrulaması bekliyor.
