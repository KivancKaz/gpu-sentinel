# GPU Sentinel • Teknik araştırma ve tasarım kararları

## Öncelik

Oyun oynanan bir bilgisayarda bir render kuyruğunun en önemli kararı, sıradaki işi ne zaman başlatacağıdır. Anlık düşük GPU yükü bu karar için tek başına yetersizdir. Oyun menüde bekliyor olabilir, belleği başka bir süreç ayırmış olabilir veya sürücü ölçümü eksik olabilir. 0.2 sürümü bu koşulları görünür kılar. Bir yükün ne kadar VRAM isteyeceğini otomatik tahmin etmez.

## Benzer projeler

| Proje | İncelenen yaklaşım | GPU Sentinel için karar |
|---|---|---|
| [NVTOP](https://github.com/Syllo/nvtop) | Birden fazla üreticiye ve karta göre süreç ve kullanım izleme | Her kartı ayrı seç. Kart değişince geçmişi sıfırla. AMD ve Intel telemetrisini ayrı sağlayıcılar olarak ele al. |
| [Libre Hardware Monitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) | Anakart, işlemci, GPU ve depolama sensörleri | Windows sıcaklıklarını genişletmek için ileride isteğe bağlı sağlayıcı değerlendir. Yönetici yetkisi gerektiren sensörleri varsayılan olarak açma. |
| [psutil](https://psutil.readthedocs.io/stable/) | Platformlar arası CPU, bellek ve işlem erişimi | İlk CPU örneğini boş bırak. Bağımlılıksız kurulum için bu sürümde işletim sistemi sayaçları kullan. |

Karşılaştırma yayımlanan belgeler üzerinden yapıldı. Rakiplerle performans testi yapılmadı.

## Ölçüm kararları

1. **GPU ve sürücü.** [NVIDIA SMI](https://docs.nvidia.com/deploy/nvidia-smi/index.html) seçilmiş alanları CSV olarak sunuyor. Sütunları isimle istiyoruz. Fan veya güç okunamazsa değer boş kalıyor. Kritik yük, VRAM veya sıcaklık eksikse uygunluk belirsiz kalıyor. Grafik, toplamdan boş belleği çıkarır. Bu değer tek bir işin kullandığı belleği göstermez.
2. **Kalıcı kart seçimi.** NVIDIA, nvidia-smi çıktısının sürümler arasında değişebileceğini belirtiyor. [NVML](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html) tabanlı sağlayıcı, ileride her okumada yeni süreç başlatma maliyetini azaltmak için ölçülmeli. Kalıcı ayarlarda sayısal indeks yerine UUID kullanılmalı. Mevcut sayısal seçim yalnızca o oturum için geçerlidir.
3. **Windows donanımı.** [Win32_VideoController](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-videocontroller) içindeki AdapterRAM, 32 bitlik bir alandır. 16 GiB VRAM bayt cinsinden bu alana sığmaz. Bu nedenle ekran kartı adı CIM üzerinden de okunur, VRAM sürücüden alınır. [Win32_BaseBoard](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-baseboard), [Win32_PhysicalMemory](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-physicalmemory) ve [Get-PhysicalDisk](https://learn.microsoft.com/en-us/powershell/module/storage/get-physicaldisk) anakart, bellek modülleri ve fiziksel diskler için kullanılır. Depolama komutu çalışmazsa Win32_DiskDrive denenir. Sorgular açıkça gerekli alanları seçer. Güç kaynağı ve kasa modeli için veri yoksa model gösterilmez.
4. **Windows yükü.** [GetSystemTimes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getsystemtimes) çekirdek zamanına boşta geçen süreyi de dahil eder. İki örnek arasında aktif oran 1 − Δboş / (Δçekirdek + Δkullanıcı) olarak hesaplanır. Çok büyük sistemlerde işlemci grupları kapsamı sınırlayabilir. [GlobalMemoryStatusEx](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-globalmemorystatusex) ile kullanılabilir fiziksel bellek izlenir.
5. **Linux.** [procfs](https://docs.kernel.org/filesystems/proc.html) üzerinden MemAvailable ile toplam bellek karşılaştırılır. CPU sayaçlarında guest zamanı iki kez sayılmaz. iowait boşta süreye dahil edilir. Sayaçlar gerilerse o aralık gösterilmez. [lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html) JSON çıktısında sütunlar açıkça seçilir. DMI, PCI veya blok aygıtları sanal ortamlarda eksik olabilir. Konteyner içinde görünen donanım fiziksel bilgisayarı veya tahsis edilen kotayı tam yansıtmayabilir.
6. **Yerel erişim.** [Python HTTP sunucusu](https://docs.python.org/3/library/http.server.html) masaüstünde geçici bir panel için kullanılır. Sunucu 127.0.0.1 üzerinde rastgele port açar. Host kontrolü ve oturuma özel anahtar vardır. Dosya gezgini, komut yürütme, uzaktan yönetim ve dış analiz hizmeti yoktur. Panel adresini paylaşmayın. Sekmeyi kapatmak izlemeyi durdurmaz. Terminalde Ctrl+C kullanın.

## Varsayılanların anlamı

Yüzde 15 GPU, 4096 MiB boş bellek ve 70 °C sınırı başlangıç ayarlarıdır. Üretici güvenlik sınırı veya bir renderın sığacağına dair garanti değildir. CLI beş saniye arayla üç uygun ölçüm ister. Panel yaklaşık iki saniye arayla tek ölçüm gösterir. Uzun komutların ortasında oyun açılırsa mevcut iş çalışır. Dosya kaybı ve belleğin serbest kalmaması ihtimali nedeniyle zorla süreç askıya alma eklenmedi.

## Doğrulama planı

| Sıra | Deney | Kabul koşulu |
|---|---|---|
| 1 | Windows 11 ve RTX üzerinde sürücü çıktısı ile paneli aynı anda karşılaştır | Kart adı ve toplam VRAM eşleşir. Fan desteği yoksa çizgi görünür. |
| 2 | Oyun menüdeyken yalnızca status ve zararsız bir yazdırma komutuyla kontrol et | Oyun süreci görünürken yeni iş açılmaz. Kapanınca üç uygun örnek beklenir. |
| 3 | Birden fazla GPU ve sürücü kopması | Seçilen kart değiştiğinde geçmişler karışmaz. Hata durumunda CLI iş açmaz. |
| 4 | NVML ve CLI sağlayıcılarını 10 dakika boyunca eşit periyotla karşılaştır | Ortanca ve yüzde 95 gecikme, CPU zamanı, bellek ve eksik örnek sayısı raporlanır. |
| 5 | Blender için tek karelik kuyruk ve yeniden başlatma | Tamamlanan kareler korunur. Yeni kare öncesi yeniden ölçüm yapılır. |

İlk sürümde yalnız NVIDIA canlı GPU ölçümü vardır. CPU sıcaklığı, PSU modeli, disk sağlığı, çalışan işi duraklatma ve MCP gelecekte değerlendirilecek özelliklerdir. Gerçek Windows ve RTX testleri henüz yapılmadı.
