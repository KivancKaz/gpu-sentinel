# GPU Sentinel 0.4.0

Keep new NVIDIA jobs waiting while games or other workloads need the GPU. Monitor locally with Python 3.10+ on Windows or Linux. The core dashboard needs no external packages. NVIDIA telemetry requires nvidia-smi. The desktop widget uses optional Qt dependencies.

## Hızlı başlangıç

Windows'ta ZIP'i açın. Örnek veriler için DEMO.cmd, canlı görünüm için START.cmd dosyasını çalıştırın. Taşınabilir sürümde Python 3.10+ ile dosyayı doğrudan açın. Aşağıdaki komutlar da kullanılabilir.

    python GPU-Sentinel-0.4.0.pyz
    python GPU-Sentinel-0.4.0.pyz dashboard --demo

| Yeni özellik | Nasıl kullanılır |
|---|---|
| [Mini pencere ve sistem tepsisi](docs/TRAY.md) | Kaynak klasöründe python -m pip install ".[tray]" ardından python -m gpu_sentinel tray |
| [Kullanım özeti](docs/ANALYTICS.md) | Olaylar sekmesinde kart başına izlenen süreler ve JSON. Renkler sırasıyla uygun, yoğun, engelli işlem, bilinmeyen. |
| VRAM uyarısı | Yük düştükten sonra yüksek bellek kullanımı sürerse VRAM ↑ · GPU ↓ gösterilir. Bu bir sızıntı teşhisi değildir. |
| Gece profili | settings.night.json ile yerel saat 23.00–07.00 arasında 90 W veya %45 fan sınırı aşılırsa yeni iş bekler. Bu örnekler kullanıcı ayarıdır. Fan veya güç okunamazsa izin verilmez. Donanım ayarları değişmez. |
| [Bildirim ve uzak kuyruk](docs/HOOKS.md) | Telegram, Discord, HTTPS. Varsayılan olarak kapalı. Hem --hooks hem de hedef yapılandırması gerekir. |
| Sağlık raporu | 5/6 ifadesi altı alandan beşinin okunduğunu gösterir. Sekiz saniye sonra rapor eski sayılır. Yeni ölçüm için düğmeye tekrar basın. |

## Kuyruğu panele bağlama

Aynı dizinde iki terminal açın. İlk komutun ürettiği izin dosyasını ikinci komut yalnızca okur. Paneldeki watch satırı gerçek izin sinyalidir. Önizleme kartı, geçici eşiklerle ayrı bir değerlendirmedir. İzleyicinin ürettiği kararı kullanmak için iş kuyruğunu aşağıdaki permitted örneğiyle bağlayın.

    python -m gpu_sentinel watch --config settings.night.json --signal queue.sentinel.json
    python -m gpu_sentinel dashboard --signal queue.sentinel.json

Aynı sinyal yoluna ikinci izleyici yazamaz. .lock dosyası normal çıkıştan sonra disk üzerinde kalabilir. İzleyici çalışırken dosyayı silmeyin. Yerel dosya sistemi kullanın. Sinyalin kesilmesi en geç sekiz saniyede izni geçersiz kılar.

[Üç inceleme turu ve doğrulama](docs/REVIEW-0.4.md)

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

- Genel bakışta kart seçin. Grafik son 60 örneği, CSV son 900 örneği içerir. Kart değişince geçmiş sıfırlanır.
- Donanım sekmesi yerel bileşenleri listeler. JSON indirmeden önce listeyi kontrol edin. Windows PowerShell ve CIM, Linux lsblk ve lspci verileri erişim ölçüsünde kullanılır.
- Eşikler sekmesi geçici önizleme yapar ve eşdeğer CLI komutunu gösterir. Sistem ayarlarını değiştirmez.
- Yerel panel adresini paylaşmayın. İzlemeyi bitirmek için terminalde Ctrl+C kullanın. Tarayıcı kendiliğinden açılmazsa terminaldeki adresi aynı bilgisayarda açın.

[Kaynaklar, kararlar ve doğrulama planı](docs/ARASTIRMA.md)

## Windows hızlı başlangıç

ZIP'i çıkarıp STATUS.cmd dosyasını açın. Bu yalnızca anlık ölçüm yapar.
ready eşiklerin sağlandığını, busy beklemek gerektiğini, unknown ise
ölçüm alınamadığını gösterir. ready kullanıcı izni yerine geçmez.

## CLI

From the extracted directory, use python (or py -3 on Windows).

    python -m gpu_sentinel status
    python -m gpu_sentinel wait --gpu 0 --min-free 8192 --block MyGame.exe
    python -m gpu_sentinel run -- python -c "print('Ready')"
    python -m unittest -v

Optional installation with pip install . adds the gpu-sentinel command.
Status returns 0 for ready, 1 for busy and 2 for unknown. Wait and run
require three consecutive ready samples five seconds apart by default.
Busy resets the count. Unknown aborts immediately. Deadline is 600 seconds
and a probe in progress can delay the return. Wait failure returns 2.
Run passes through the child exit code. Read JSON diagnostics on stderr
for wait/run and stdout for status.

Default policy for GPU 0 requires load ≤15%, free VRAM ≥4096 MiB and
temperature <70°C. Tune with --max-load, --min-free and --max-temp.
Use --interval and --timeout in seconds and --samples for the streak.
Default blocked process names are cs2, gta5, gta5_enhanced,
valorant-win64-shipping, fortniteclient-win64-shipping, blender, ffmpeg and comfyui.
Repeat --block to add names. Matching ignores case and .exe.
Linux process names can be truncated, so long names also match a 15-character prefix.

## Cooperative scheduling

Call once per short unit of work. Only run trusted commands with permission.
Examples for locally installed tools, each started independently:

    python -m gpu_sentinel run -- blender -b scene.blend -f 1
    python -m gpu_sentinel run -- ffmpeg -n -i input.mp4 -c:v h264_nvenc output.mp4
    python -m gpu_sentinel run -- ollama run local-model "Hello"

Python API example for a queue where each item is a callable:

    from gpu_sentinel import Policy, wait_ready

    def dispatch(queue):
        policy = Policy(min_free=8192)
        for job in queue:
            if not wait_ready(policy, samples=3, interval=5, timeout=300):
                return False
            job()
        return True

This prototype does not interrupt running jobs or reserve the GPU.
A game may start after the check. Use one dispatcher and short jobs.
The GPU index selects the sensor only. Configure each app to use the same device.
Process visibility and the name list are limited. CPU and system RAM are
not checked. This is not a substitute for separate permission or host checks.
No MCP server or background service is installed.
