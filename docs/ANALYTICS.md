# Günlük GPU özeti

Her kartın süresi ilk gözleminden itibaren hesaplanır. Aynı kart numarası aynı cihaz kabul edilir. Sayaçlar bellekte tutulur ve yerel gece yarısında veya panel sunucusu yeniden başlatıldığında sıfırlanır. Önceki ölçümün durumu bir sonraki ölçüme kadar geçerli sayılır. On saniyeyi aşan aralıklar bilinmeyen süreye eklenir.

| Alan | Anlamı |
|---|---|
| idle | Varsayılan kaynak ve süreç kontrolleri sağlanıyor. |
| busy | GPU kullanımı %15 üstünde, boş VRAM 4096 MiB altında veya sıcaklık en az 70 °C. |
| blocked | Bir engelli uygulama açık. Bu durum yoğunluğa göre önceliklidir. |
| unknown | Ölçüm eksik, süreç listesi okunamadı veya örnekleme kesildi. |

Süreler saniyedir. Bu özet bir oyunun ne kadar GPU kullandığını veya bir kuyruğun kaç saniye durduğunu ölçmez. Paneldeki geçici eşik ayarları geçmişi değiştirmez.

## VRAM uyarısı

En az %50 GPU kullanımından sonraki iki dakika içinde yük %10 veya altına iner ve VRAM en az 60 saniye boyunca %80 veya daha dolu kalırsa retention işareti görünür. Yük yeniden artarsa, bellek boşalırsa veya veri kesilirse uyarı kaybolur. Önbellekler ve yüklü modeller de bu duruma yol açabilir. Uyarı bellek sızıntısını doğrulamaz ve hiçbir işlemi kapatmaz.
