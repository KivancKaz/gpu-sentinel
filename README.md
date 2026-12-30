# GPU Sentinel 0.2.0

A local gate for NVIDIA jobs on Windows and Linux. Python 3.10+ and
nvidia-smi on PATH are required. Process checks use tasklist or ps.
No third-party runtime dependencies. The optional dashboard listens on loopback only.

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
valorant-win64-shipping, fortniteclient-win64-shipping, blender and ffmpeg.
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
