#!/usr/bin/env python3
"""Avastrix - Linux için eğitim amaçlı güvenlik paketi prototipi.
Üretimde kullanmayın. Gerçek koruma için ClamAV + ufw + firejail'i
doğru yapılandırın; bu sadece bir arayüzdür."""

import os, sys, subprocess, shutil, tempfile, threading, time
import hashlib, re, json
from pathlib import Path

# ---------- Yardımcı ----------
def run(cmd, shell=False):
    try:
        return subprocess.run(cmd, shell=shell, capture_output=True,
                              text=True, timeout=600).stdout.strip()
    except Exception as e:
        return f"[HATA] {e}"

def banner(t):
    print("\n" + "═"*60 + f"\n {t}\n" + "═"*60)

# ---------- 1. Gerçek Zamanlı Tarama ----------
def scan_path(path="/home"):
    """ClamAV ile manuel tarama."""
    banner(f"ClamAV taraması: {path}")
    if not shutil.which("clamscan"):
        print("clamscan yok. `sudo apt install clamav` çalıştır.")
        return
    print(run(f"clamscan -r --bell -i {path}"))

def realtime_watch(path=Path.home()/"Downloads"):
    """İndirilenler klasörünü inotify ile izle, her yeni dosyayı tara."""
    banner(f"Gerçek Zamanlı İzleme: {path}")
    try:
        import inotify.adapters
    except ImportError:
        print("`pip install inotify` gerekli."); return
    path.mkdir(parents=True, exist_ok=True)
    print(f"[*] {path} izleniyor... (Ctrl+C ile çık)")
    i = inotify.adapters.Inotify()
    i.add_watch(str(path))
    for ev in i.event_gen(yield_nones=False):
        (_, types, _, name) = ev
        if "IN_CLOSE_WRITE" in types:
            f = path/name
            print(f"\n[YENİ] {f}")
            out = run(f"clamscan --no-summary {f}")
            if "FOUND" in out:
                print(f"🚨 TEHDİT: {out}")
                f.rename(f.with_suffix(f.suffix + ".quarantine"))
            else:
                print("✅ Temiz")

# ---------- 2. Kimlik Avı Kontrolü ----------
PHISH_PATTERNS = [
    r"paypa1\.", r"faceb00k\.", r"g00gle\.", r"-secure-?login",
    r"\.tk$", r"\.zip/", r"@.*@", r"bit\.ly/[a-z0-9]{6,}",
]
def check_url(url):
    banner("Kimlik Avı / Dolandırıcılık Kontrolü")
    score, hits = 0, []
    for p in PHISH_PATTERNS:
        if re.search(p, url, re.I):
            score += 30; hits.append(p)
    if url.startswith("http://"): score += 20; hits.append("HTTP (şifresiz)")
    if len(url) > 100:            score += 10; hits.append("aşırı uzun URL")
    if not re.match(r"https?://", url): score += 40; hits.append("geçersiz protokol")
    risk = "DÜŞÜK" if score<30 else "ORTA" if score<60 else "YÜKSEK"
    print(f"URL: {url}\nRisk: {risk} (skor {score})")
    for h in hits: print(f"  ⚠ {h}")
    if score >= 60:
        print("→ Bu adresi açmayın ve bilgi girmeyin.")

# ---------- 3. Gizlilik: Webcam + Dosya Şifreleme ----------
def webcam_guard():
    banner("Webcam Erişim Denetimi")
    out = run("sudo lsof /dev/video* 2>/dev/null")
    if not out:
        print("Hiçbir süreç kamerayı kullanmıyor.")
    else:
        print("Kamerayı kullanan süreçler:\n" + out)
        print("\nİpucu: `sudo chmod 600 /dev/video0` ile kalıcı kısıtla.")

def encrypt_file(src, password):
    """GPG ile simetrik şifreleme - 'Hassas Veri Kalkanı' karşılığı."""
    banner(f"Şifreleme: {src}")
    if not shutil.which("gpg"):
        print("gpg kurulu değil."); return
    dst = src + ".gpg"
    subprocess.run(["gpg","--batch","--yes","--symmetric",
                    "--cipher-algo","AES256","--passphrase",password,
                    "-o",dst,src], check=False)
    print(f"→ {dst} oluşturuldu.")

# ---------- 4. Güvenlik Duvarı + Wi-Fi Denetimi ----------
def firewall_status():
    banner("Güvenlik Duvarı (ufw)")
    print(run("sudo ufw status verbose") or "ufw kurulu değil.")
    print("\nEtkinleştirmek için: sudo ufw enable && sudo ufw default deny incoming")

def wifi_audit():
    banner("Yerel Ağ Taraması (nmap)")
    if not shutil.which("nmap"):
        print("nmap yok."); return
    # Varsayılan ağ: 192.168.1.0/24
    net = run("ip -o -4 addr show | awk '{print $4}' | grep -v 127.0.0 | head -1")
    if not net: print("Ağ bulunamadı."); return
    print(f"Ağ: {net}\n" + run(f"nmap -sn {net}"))

# ---------- 5. Sanal Alan (Sandbox) ----------
def sandbox_run(app):
    banner(f"Sandbox: {app}")
    if not shutil.which("firejail"):
        print("firejail kurulu değil: sudo apt install firejail"); return
    subprocess.run(["firejail","--net=none","--private",app])

# ---------- 6. VPN (WireGuard) ----------
def vpn_status():
    banner("WireGuard Durumu")
    print(run("sudo wg show") or "WireGuard etkin değil.")
    print("Bağlanmak için: sudo wg-quick up <profil>")

# ---------- 7. İzleme Engelleme (hosts bloklama) ----------
def antitrack_block(domains):
    banner("Reklam / İzleyici Bloklama")
    hosts = Path("/etc/hosts")
    current = hosts.read_text()
    added = 0
    with hosts.open("a") as f:
        for d in domains:
            line = f"0.0.0.0 {d}\n"
            if d not in current:
                f.write(line); added += 1
    print(f"{added} alan adı /etc/hosts dosyasına eklendi.")
    print("İpucu: daha güçlüsü için Pi-hole kur.")

# ---------- 8. Temizlik ----------
def cleanup():
    banner("Sistem Temizliği")
    targets = [Path.home()/".cache", Path("/tmp"), Path.home()/".thumbnails"]
    freed = 0
    for t in targets:
        if not t.exists(): continue
        for item in t.iterdir():
            try:
                sz = item.stat().st_size if item.is_file() else sum(
                    f.stat().st_size for f in item.rglob("*") if f.is_file())
                if item.is_file(): item.unlink()
                elif item.is_dir(): shutil.rmtree(item, ignore_errors=True)
                freed += sz
            except Exception: pass
    print(f"≈ {freed/1e6:.1f} MB boşaltıldı.")

# ---------- 9. Performans ----------
def performance():
    banner("Performans / Açılış Süresi")
    print("Önyükleme analizi:\n" + run("systemd-analyze blame | head -10"))
    print("\nEn çok CPU tüketen 5 süreç:")
    print(run("ps -eo pid,comm,%cpu --sort=-%cpu | head -6"))

# ---------- 10. Güncelleyici ----------
def auto_update():
    banner("Yazılım Güncellemeleri")
    print(run("sudo apt update && sudo apt upgrade -y"))
    print("\nClamAV imzaları güncelleniyor...")
    print(run("sudo freshclam"))
    print("\nOtomatikleştirmek için: sudo dpkg-reconfigure unattended-upgrades")

# ---------- Menü ----------
MENU = """
╔══════════════ AVASTRIX ══════════════╗
 1) Klasör tara (ClamAV)
 2) İndirilenleri gerçek zamanlı izle
 3) URL kimlik avı kontrolü
 4) Webcam erişim denetimi
 5) Dosya şifrele (GPG/AES256)
 6) Güvenlik duvarı durumu
 7) Yerel ağ taraması (nmap)
 8) Uygulamayı sandbox'ta çalıştır
 9) VPN durumu (WireGuard)
10) Reklam/izleyici blokla (hosts)
11) Sistem temizliği
12) Performans raporu
13) Sistem + imza güncellemesi
 0) Çıkış
╚══════════════════════════════════════╝
"""

def main():
    if os.geteuid() != 0:
        print("[!] Bazı modüller root ister; `sudo python3 avastrix.py` önerilir.")
    while True:
        print(MENU)
        c = input("Seçim: ").strip()
        try:
            if   c=="1":  scan_path(input("Yol [/home]: ") or "/home")
            elif c=="2":  realtime_watch()
            elif c=="3":  check_url(input("URL: "))
            elif c=="4":  webcam_guard()
            elif c=="5":
                s = input("Dosya: "); p = input("Parola: ")
                encrypt_file(s, p)
            elif c=="6":  firewall_status()
            elif c=="7":  wifi_audit()
            elif c=="8":  sandbox_run(input("Komut/uygulama: "))
            elif c=="9":  vpn_status()
            elif c=="10":
                antitrack_block(["doubleclick.net","google-analytics.com",
                                 "googlesyndication.com","facebook.com/tr"])
            elif c=="11": cleanup()
            elif c=="12": performance()
            elif c=="13": auto_update()
            elif c=="0":  break
        except KeyboardInterrupt:
            print("\n[!] İptal edildi.")
        except Exception as e:
            print(f"[HATA] {e}")

if __name__ == "__main__":
    main()
