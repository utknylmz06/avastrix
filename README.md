# 🛡️ Avastrix Ultimate - Linux Güvenlik Aracı

Bu proje, Python ve Tkinter kullanılarak geliştirilmiş, Linux (Pardus, Ubuntu, Debian vb.) sistemler için açık kaynaklı bir güvenlik aracıdır. ClamAV motorunu kullanarak gerçek zamanlı koruma, virüs taraması, ağ denetimi ve sistem temizliği yapar.

## 🚀 Özellikler
- **Temel Tarama:** ClamAV ile derinlemesine dosya taraması ve karantinaya alma.
- **Gerçek Zamanlı Koruma:** İndirilenler klasörünü anlık izleme ve sistem bildirimi gönderme.
- **Kalkanlar:** Kimlik avı (Phishing) URL kontrolü, Webcam denetimi ve Firejail ile Sandbox (Kum Havuzu) testi.
- **Ağ ve VPN:** UFW güvenlik duvarı durumu, Nmap ile ağ taraması.
- **Temizlik:** Önbellek temizliği ve reklam izleyicilerini engelleme (/etc/hosts).

---

## 🚀 Kurulum ve Çalıştırma (Nasıl Kullanılır?)

Bu proje Linux (Debian/Ubuntu/Pardus) sistemler için tasarlanmıştır. Lütfen kendi dilinizi seçip adımları takip edin.

<details>
<summary><b>🇹🇷 Türkçe (Turkish)</b></summary>

1. Gerekli motorları ve araçları yükleyin:
   ```bash
   sudo apt update
   sudo apt install clamav inotify-tools nmap firejail git
