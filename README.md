# 🛡️ Avastrix Ultimate - Linux Güvenlik Aracı

Bu proje, Python ve Tkinter kullanılarak geliştirilmiş, Linux (Pardus vb.) sistemler için açık kaynaklı bir güvenlik aracıdır. ClamAV motorunu kullanarak gerçek zamanlı koruma, virüs taraması, ağ denetimi ve sistem temizliği yapar.

## 🚀 Özellikler
- **Temel Tarama:** ClamAV ile derinlemesine dosya taraması ve karantinaya alma.
- **Gerçek Zamanlı Koruma:** İndirilenler klasörünü anlık izleme ve bildirim gönderme.
- **Kalkanlar:** Kimlik avı (Phishing) URL kontrolü, Webcam denetimi ve Firejail ile Sandbox (Kum Havuzu) testi.
- **Ağ ve VPN:** UFW güvenlik duvarı durumu, Nmap ile ağ taraması.
- **Temizlik:** Önbellek temizliği ve reklam izleyicilerini engelleme (/etc/hosts).

## 🛠️ Kurulum
```bash
sudo apt install clamav inotify-tools nmap firejail
git clone https://github.com/utknylmz06/avastrix.git
cd avastrix
python3 uygulama.py
