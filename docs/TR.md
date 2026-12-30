# GPULook

GPU Sentinel artık GPULook adını taşıyor. Eski komutlar çalışmaya devam ediyor.

## Boşluk deneyi

**Eşikler → Boşluk deneyi** bölümünde iş süresini ve her aralıkta beklenecek süreyi seçin. Örneğin iki ayrı 35 saniyelik aralıktan beşer saniye bekleme çıkarıldığında 30’ar saniye kalır. Kesintisiz 60 saniyelik bir iş sığmaz. İlerlemeyi yarıda kaydedebilen bir iş iki parçada tamamlanabilir.

Panel seçili kartın en fazla 900 ölçümünü kullanır. Eksik veri, sekiz saniyeyi aşan kayıt arası veya bir eşiğin ihlali aralığı keser. Kayıt maliyeti, işin yaratacağı ek yük, süreç kuralları ve gece modu hesaba katılmaz. Bu deney gerçek iş başlatmaz veya bölmez.

## TokenSpare ile kullanım

Yerel model yüklenmeden önce aşağıdaki komutla yaklaşık beş dakika ölçüm alın. Yeni bir dosya adı seçin.

    python -m gpu_sentinel profile --samples 60 --interval 5 --grace 30 --output availability.json

[TokenSpare](https://github.com/KivancKaz/tokenspare) uygulamasında **LocalLens → GPULook replay → Import profile** bölümünden dosyayı seçin. Her istek her ölçümle ayrı ayrı karşılaştırılır. Sonuç, geçmişteki ölçümlere ve seçtiğiniz model ayarlarına dayanır. Ölçüm saati, işlem adı ve cihaz kimliği dosyaya yazılmaz.

## Hızlı başlangıç

Windows'ta ZIP'i açın. Örnek veriler için DEMO.cmd, canlı görünüm için START.cmd dosyasını çalıştırın. Taşınabilir sürümde Python 3.10+ ile dosyayı doğrudan açın. Aşağıdaki komutlar da kullanılabilir.

    python GPULook.pyz
    python GPULook.pyz dashboard --demo

![GPULook 0.8.0 Türkçe paneli, örnek veriler](dashboard-tr.png)

Üstteki 🎨 menüsünden tema seçin. Orijinal yeşil tema ve altı yeni seçenek vardır. Açık temadaki altın rengi, beyaz arka planda okunabilirliği artırır. Seçim aynı panel oturumunda sayfa yenilenince korunur. Yeni oturumu belirli bir temayla başlatmak için `python -m gpu_sentinel dashboard --theme dark-blue` kullanabilirsiniz.

![Altı yeni tema](themes.jpg)

| Yeni özellik | Nasıl kullanılır |
|---|---|
| [Mini pencere ve sistem tepsisi](TRAY.md) | Kaynak klasöründe python -m pip install ".[tray]" ardından python -m gpu_sentinel tray |
| [Kullanım özeti](ANALYTICS.md) | Olaylar sekmesinde kart başına izlenen süreler ve JSON. Renkler sırasıyla uygun, yoğun, engelli işlem, bilinmeyen. |
| VRAM uyarısı | Yük düştükten sonra yüksek bellek kullanımı sürerse VRAM ↑ · GPU ↓ gösterilir. Bu bir sızıntı teşhisi değildir. |
| Gece profili | settings.night.json ile yerel saat 23.00–07.00 arasında 90 W veya %45 fan sınırı aşılırsa yeni iş bekler. Bu örnekler kullanıcı ayarıdır. Fan veya güç okunamazsa izin verilmez. Donanım ayarları değişmez. |
| [Bildirim ve uzak kuyruk](HOOKS.md) | Telegram, Discord, HTTPS. Varsayılan olarak kapalı. Hem --hooks hem de hedef yapılandırması gerekir. |
| Sağlık raporu | 5/6 ifadesi altı alandan beşinin okunduğunu gösterir. Sekiz saniye sonra rapor eski sayılır. Yeni ölçüm için düğmeye tekrar basın. |

## Kuyruğu panele bağlama

Aynı dizinde iki terminal açın. İlk komutun ürettiği izin dosyasını ikinci komut yalnızca okur. Paneldeki watch satırı gerçek izin sinyalidir. Önizleme kartı, geçici eşiklerle ayrı bir değerlendirmedir. İzleyicinin ürettiği kararı kullanmak için iş kuyruğunu aşağıdaki permitted örneğiyle bağlayın.

    python -m gpu_sentinel watch --config settings.night.json --signal queue.sentinel.json
    python -m gpu_sentinel dashboard --signal queue.sentinel.json

**İzin dosyasını kullanmadan önce en az 0.5.1 sürümüne geçin.** Eski sürümler status, wait ve run komutlarında --signal seçeneğini kabul edip izleyicinin kararını uygulamıyordu. Sürümü `python -m gpu_sentinel --version` ile kontrol edin.

İkinci terminalden doğrudan izleyici izniyle komut başlatabilirsiniz.

    python -m gpu_sentinel status --signal queue.sentinel.json
    python -m gpu_sentinel run --signal queue.sentinel.json -- python -c "print('Ready')"

İzleyici izni ve yerel kontroller birlikte sağlanmalıdır. İzleyici meşgulse veya bekleme süresi dolmadıysa yerel sayaç sıfırlanır. Eksik, eski, durdurulmuş ya da başka bir karta ait sinyalde komut çalıştırılmaz ve çıkış kodu 2 olur. İzin son anda yeniden okunur. Bu kontrol GPU'yu ayırmaz ve çalışan işleri durdurmaz.

Aynı sinyal yoluna ikinci izleyici yazamaz. .lock dosyası normal çıkıştan sonra disk üzerinde kalabilir. İzleyici çalışırken dosyayı silmeyin. Yerel dosya sistemi kullanın. Sinyalin kesilmesi en geç sekiz saniyede izni geçersiz kılar.

[Üç inceleme turu ve doğrulama](REVIEW-0.4.md)

## Sağlık kontrolü ve otomasyon

**START.cmd** ile yerel paneli açın. **GPU sağlığını kontrol et** düğmesi seçili kartta yeni bir okuma yapar. DEMO.cmd sadece örnek veri kullanır. Sağ üstten 50 dil arasında geçiş yapılır. Değişiklik yalnızca açık sekmeye uygulanır.

- GPU sıcaklığı, rapor eşiği, fan, güç, desteklenen VRAM sıcaklığı, ısıl kısıtlama ve sürücünün bildirdiği geçici düzeltilemeyen ECC hata sayısı gösterilir. Çizgi eksik veridir. Uyarılar seçtiğiniz sıcaklık sınırı veya daha düşük bir sürücü sınırı, VRAM sınırı, etkin ısıl kısıtlama ya da ECC hatası için verilir. Sonuç tek bir ölçümdür. Kartın kalan ömrünü, garantisini veya arızasız olduğunu göstermez. Hotspot ölçümü yoktur.
- Olaylar sekmesi son 300 önizleme değişikliğini bellekte tutar ve JSON olarak indirir. Dış otomasyonların gerçekten durduğu anlamına gelmez. Panel eşikleri önizlemedir.
- CLI ile anlık ölçüm için aşağıdaki komutu çalıştırın. Çıkış kodları normal 0, uyarı 1, veri yok 2.

      python -m gpu_sentinel health --gpu 0 --max-temp 70

### Yeni işleri otomatik bekletme

settings.example.json dosyasını settings.json adına kopyalayıp düzenleyin. Bu dosya ile aşağıdaki örnek, GPU yükü en fazla %10, boş VRAM en az 4096 MiB ve sıcaklık 70 °C altında iken engelli işlem görülmeden 180 saniye geçmesini bekler. Ardından yalnızca örnek mesaj yazdırır.

    python -m gpu_sentinel run --config settings.json --timeout 900 -- python -c "print('ready')"

Her bağımsız işi bu şekilde başlatın. Yük, sıcaklık veya uygulama engeli sayacı sıfırlar. Ölçüm hatasında run işi başlatmadan çıkar. Ayar dosyası olmadan run ve wait eski üç örnek davranışını korur. --grace 300 ile beş dakika seçebilirsiniz. allow listesi sadece süreç adı engelini kaldırır, kaynak kontrollerini kaldırmaz. ComfyUI bir python.exe süreci olarak çalışıyorsa adı tek başına yeterli olmayabilir.

### Yerel bekleme sinyali

Aşağıdaki komutu ayrı bir terminalde çalıştırın. Her kart için ayrı dosya ve tek izleyici kullanın. Sinyal dosyasını güvenilir bir yerel klasörde tutun.

    python -m gpu_sentinel watch --config settings.json --signal queue.sentinel.json

Kuyruğunuz bir sonraki kısa işe geçmeden önce izin durumunu okusun. Sekiz saniye veya daha eski, eksik, hatalı ya da farklı karta ait sinyal izin vermez. Ctrl+C izleyiciyi durdurur. Anlık değişiklikler örnekler arasında kaçabilir. Tek kuyruk önerilir.

    from gpu_sentinel.scheduler import permitted
    import time

    def dispatch(jobs):
        for job in jobs:
            while not permitted("queue.sentinel.json", gpu=0):
                time.sleep(2)
            job()

Sistem görevlerine otomatik bağlanmaz. Devam eden süreçleri öldürmez, duraklatmaz veya güç ayarlarını değiştirmez. Uzun işleri kare veya bölüm bazında bölün. İzin kontrolü ile işin başlaması arasında GPU durumu değişebilir.

### English quick start

Run python -m gpu_sentinel dashboard and select English at the top. Health reports show available sensor readings, not a hardware diagnosis. Use --demo for synthetic data. For a cooperative queue, run the watch command above and check permitted before every short job. Missing or stale signals block new jobs. This does not suspend a running process. GUI thresholds are previews. CLI settings are loaded explicitly with --config.


## Türkçe panel

Windows'ta Python 3.10 veya üstünü kurup arşivi çıkarın. START.cmd gerçek ölçümleri açar. DEMO.cmd yalnızca örnek verilerle çalışır. Linux'ta proje klasöründe aşağıdaki ilk komutu kullanın.

    python -m gpu_sentinel dashboard
    python -m gpu_sentinel dashboard --demo
    python -m gpu_sentinel dashboard --no-browser

- Genel bakışta kart seçin. GPU yükü, VRAM, sıcaklık, güç, CPU ve RAM grafiklerini 2, 10 veya 30 dakikalık aralıklarda inceleyin. Ölçümü görmek için grafiğe dokunun veya grafiğe odaklanıp yön tuşlarını kullanın. Esc ile seçimi kaldırın. Eksik ölçümlerde ve sekiz saniyeyi aşan kesintilerde çizgi kesilir.
- CSV son 900 örneğe kadar veri içerir. Kart değişince veya sayfa yenilenince grafik geçmişi sıfırlanır.
- Olaylar sekmesinde **Önizleme** paneldeki eşiklerin sonucunu, **watch** bağlı izleyicinin kararını gösterir.
- Eşikler sekmesinde **settings.json ↓** ile üç eşik değerini kaydedin. **settings.json ↑** ile geri yükleyin. Dosyada `max_load`, `min_free`, `max_temp` ve isteğe bağlı olarak seçili kartla eşleşen `gpu` olabilir. Ek kurallar içeren dosyaları komut satırında kullanın.
- Donanım sekmesi yerel bileşenleri listeler. JSON indirmeden önce listeyi kontrol edin. Windows PowerShell ve CIM, Linux lsblk ve lspci verileri erişim ölçüsünde kullanılır.
- Eşikler sekmesi geçici önizleme yapar ve eşdeğer CLI komutunu gösterir. Sistem ayarlarını değiştirmez.
- Yerel panel adresini paylaşmayın. İzlemeyi bitirmek için terminalde Ctrl+C kullanın. Tarayıcı kendiliğinden açılmazsa terminaldeki adresi aynı bilgisayarda açın.

[Kaynaklar, kararlar ve doğrulama planı](ARASTIRMA.md)

## Windows hızlı başlangıç

ZIP'i çıkarıp STATUS.cmd dosyasını açın. Bu yalnızca anlık ölçüm yapar.
ready eşiklerin sağlandığını, busy beklemek gerektiğini, unknown ise
ölçüm alınamadığını gösterir. ready kullanıcı izni yerine geçmez.
