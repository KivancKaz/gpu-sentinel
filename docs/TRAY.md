# GPU Sentinel mini panel

Windows ve Linux masaüstlerinde isteğe bağlı Qt bileşeni için proje kökünde çalıştırın.

    python -m pip install ".[tray]"
    python -m gpu_sentinel tray --demo
    python -m gpu_sentinel tray --config settings.example.json --lang tr

İlk komut bağımlılıkları indirir. Demo yalnızca örnek değerler üretir. Gerçek izleme, belirtilen kartı yaklaşık iki saniyede bir sorgular. VRAM ↓ kullanılabilir bellektir. Yerel gösterge kendi bekleme sayacını tutar ve çalışan kuyruğun durumunu doğrulamaz. İş başlatmaz, durdurmaz veya sinyal dosyasına yazmaz.

| Renk | Anlam |
| --- | --- |
| Gri | Veri eksik veya ölçüm gecikmiş |
| Kırmızı | Kullanım, bellek, sıcaklık ya da uygulama engeli |
| Sarı | Kesintisiz bekleme süresi doluyor |
| Yeşil | Yerel ölçümler uygun |

Tepsi destekleniyorsa --hidden pencereyi göstermeden başlatır. Simgeyi tıklayarak veya menüden GPU Sentinel seçerek paneli açın. Pencereyi kapatınca tepsi çalışmaya devam eder. Tam çıkış için simge menüsünden × GPU Sentinel seçin. Tepsi desteği olmayan masaüstünde pencere açık başlar ve pencereyi kapatmak uygulamayı sonlandırır.

## English

The optional desktop widget is a standalone preview. Run the install command above, then use python -m gpu_sentinel tray --demo --lang en. Remove --demo for real measurements. The tray icon shows grey for unavailable, red for busy, amber for the idle countdown and green for eligible. Use the tray menu to quit. Linux requires a graphical session and the system libraries for the selected Qt platform.
