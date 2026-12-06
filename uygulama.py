import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import subprocess
import threading
import os
import shutil
import re
import time

class AvastrixUltimate:
    def __init__(self, root):
        self.root = root
        self.root.title("Avastrix Ultimate - Tam Koruma")
        self.root.geometry("750x600")
        self.root.configure(bg="#2b2b2b")

        self.quarantine_dir = os.path.expanduser("~/Masaüstü/Karantina")
        os.makedirs(self.quarantine_dir, exist_ok=True)
        
        # Yetki kontrolü
        self.is_admin = (os.geteuid() == 0)
        
        # Sekmeleri (Tabs) oluştur
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(expand=True, fill="both", padx=10, pady=10)

        self.create_scan_tab()
        self.create_realtime_tab()
        self.create_shields_tab()
        self.create_network_tab()
        self.create_cleanup_tab()

        self.realtime_thread = None
        self.stop_realtime = threading.Event()

        if not self.is_admin:
            messagebox.showwarning("Kısıtlı Mod", "Uygulama yönetici (root) yetkisi olmadan açıldı.\nBazı özellikler (Ağ, Temizlik) çalışmayabilir.\n\nTam yetki için terminale 'sudo python3 uygulama.py' yazabilirsiniz.")

    def log(self, text_widget, message):
        text_widget.insert(tk.END, message + "\n")
        text_widget.see(tk.END)

    # ================= 1. TEMEL TARAMA =================
    def create_scan_tab(self):
        tab = tk.Frame(self.notebook, bg="#2b2b2b")
        self.notebook.add(tab, text="🛡️ Temel Tarama")

        frame_top = tk.Frame(tab, bg="#2b2b2b")
        frame_top.pack(pady=10)
        
        self.path_var = tk.StringVar()
        tk.Entry(frame_top, textvariable=self.path_var, width=50).pack(side=tk.LEFT, padx=5)
        tk.Button(frame_top, text="Klasör Seç", command=lambda: self.path_var.set(filedialog.askdirectory())).pack(side=tk.LEFT)

        tk.Button(tab, text="TARAMAYI BAŞLAT", font=("Arial", 12, "bold"), bg="#00ffcc", command=self.start_scan).pack(pady=10)
        
        self.scan_log = tk.Text(tab, height=15, bg="black", fg="#00ff00", font=("Consolas", 10))
        self.scan_log.pack(pady=10, padx=10, fill="both", expand=True)

    def start_scan(self):
        folder = self.path_var.get()
        if not folder: return
        self.scan_log.delete(1.0, tk.END)
        threading.Thread(target=self.run_clamav, args=(folder,), daemon=True).start()

    def run_clamav(self, folder):
        self.log(self.scan_log, f"[*] Taranıyor: {folder}")
        process = subprocess.Popen(["clamscan", "-r", folder], stdout=subprocess.PIPE, text=True)
        infected = []
        for line in process.stdout:
            self.log(self.scan_log, line.strip())
            if "FOUND" in line:
                infected.append(line.split(":")[0].strip())
        
        if infected:
            for f in infected:
                try: shutil.move(f, os.path.join(self.quarantine_dir, os.path.basename(f) + ".quarantine"))
                except: pass
            messagebox.showwarning("Tehdit!", f"{len(infected)} virüs bulundu ve karantinaya alındı!")
        else:
            messagebox.showinfo("Temiz", "Sistem temiz!")

    # ================= 2. GERÇEK ZAMANLI KORUMA =================
    def create_realtime_tab(self):
        tab = tk.Frame(self.notebook, bg="#2b2b2b")
        self.notebook.add(tab, text="⚡ Gerçek Zamanlı")

        tk.Label(tab, text="İndirilenler Klasörünü Canlı İzle", bg="#2b2b2b", fg="white", font=("Arial", 12)).pack(pady=10)
        
        self.btn_rt = tk.Button(tab, text="KORUMAYI AÇ", bg="#00ffcc", command=self.toggle_realtime)
        self.btn_rt.pack(pady=10)

        self.rt_log = tk.Text(tab, height=15, bg="black", fg="#00ffcc", font=("Consolas", 10))
        self.rt_log.pack(pady=10, padx=10, fill="both", expand=True)

    def toggle_realtime(self):
        if self.realtime_thread is None or not self.realtime_thread.is_alive():
            self.stop_realtime.clear()
            self.realtime_thread = threading.Thread(target=self.realtime_watch, daemon=True)
            self.realtime_thread.start()
            self.btn_rt.config(text="KORUMAYI KAPAT", bg="#ff4444")
        else:
            self.stop_realtime.set()
            self.btn_rt.config(text="KORUMAYI AÇ", bg="#00ffcc")
            self.log(self.rt_log, "[*] Koruma durduruldu.")

    def realtime_watch(self):
        target = os.path.expanduser("~/İndirilenler")
        if not os.path.exists(target):
            target = os.path.expanduser("~/Downloads")
            
        self.log(self.rt_log, f"[*] {target} izleniyor...")
        process = subprocess.Popen(["inotifywait", "-m", "-e", "close_write", target], stdout=subprocess.PIPE, text=True)
        
        for line in process.stdout:
            if self.stop_realtime.is_set():
                process.kill()
                break
            if line.strip():
                parts = line.split()
                if len(parts) >= 3:
                    fpath = os.path.join(parts[0], parts[2])
                    if os.path.isfile(fpath):
                        self.log(self.rt_log, f"[?] Yeni dosya: {parts[2]} taranıyor...")
                        res = subprocess.run(["clamscan", "--no-summary", fpath], capture_output=True, text=True)
                        if res.returncode == 1:
                            dest = os.path.join(self.quarantine_dir, parts[2] + ".quarantine")
                            shutil.move(fpath, dest)
                            self.log(self.rt_log, f"🚨 TEHDİT: {parts[2]} KARANTİNAYA ALINDI!")
                            subprocess.run(["notify-send", "Avastrix Uyarı", f"{parts[2]} virüslü!"])
                        else:
                            self.log(self.rt_log, f"✅ Temiz: {parts[2]}")

    # ================= 3. KALKANLAR =================
    def create_shields_tab(self):
        tab = tk.Frame(self.notebook, bg="#2b2b2b")
        self.notebook.add(tab, text="🕵️ Kalkanlar")

        tk.Label(tab, text="Web Sitesi / URL Kontrolü (Kimlik Avı)", bg="#2b2b2b", fg="white").pack(pady=5)
        self.url_entry = tk.Entry(tab, width=50)
        self.url_entry.pack(pady=5)
        tk.Button(tab, text="URL Tara", command=self.check_url).pack(pady=5)

        frame = tk.Frame(tab, bg="#2b2b2b")
        frame.pack(pady=20)
        tk.Button(frame, text="📷 Webcam Erişimini Denetle", command=self.check_webcam).pack(side=tk.LEFT, padx=10)
        
        self.sandbox_entry = tk.Entry(frame, width=20)
        self.sandbox_entry.pack(side=tk.LEFT, padx=5)
        self.sandbox_entry.insert(0, "Dosya Yolu")
        tk.Button(frame, text="📦 Sandbox'ta Çalıştır", command=lambda: self.run_sandbox(self.sandbox_entry.get())).pack(side=tk.LEFT)

        self.shield_log = tk.Text(tab, height=10, bg="black", fg="#ffcc00", font=("Consolas", 10))
        self.shield_log.pack(pady=10, padx=10, fill="both", expand=True)

    def check_url(self):
        url = self.url_entry.get()
        if re.search(r"(paypal|facebook|google|instagram)\.(tk|xyz|top|club)", url, re.I) or "login" in url.lower():
            self.log(self.shield_log, f"🚨 RİSKLİ URL: {url} (Kimlik avı olabilir!)")
        else:
            self.log(self.shield_log, f"✅ Temiz görünüyor: {url}")

    def check_webcam(self):
        res = subprocess.run("lsof /dev/video*", shell=True, capture_output=True, text=True)
        if res.stdout:
            self.log(self.shield_log, f"⚠️ Kamerayı kullananlar:\n{res.stdout}")
        else:
            self.log(self.shield_log, "✅ Kamera şu an kullanılmıyor.")

    def run_sandbox(self, app):
        if not os.path.exists(app): 
            self.log(self.shield_log, "❌ Dosya bulunamadı.")
            return
        self.log(self.shield_log, f"[*] {app} izole sandbox'ta başlatılıyor...")
        threading.Thread(target=lambda: subprocess.run(["firejail", "--net=none", "--private", app])).start()

    # ================= 4. AĞ & VPN =================
    def create_network_tab(self):
        tab = tk.Frame(self.notebook, bg="#2b2b2b")
        self.notebook.add(tab, text="🌐 Ağ ve VPN")

        tk.Button(tab, text="🔥 Güvenlik Duvarı Durumu", command=lambda: self.log(self.net_log, subprocess.run("ufw status", shell=True, capture_output=True, text=True).stdout)).pack(pady=10)
        tk.Button(tab, text="📡 Yerel Ağdaki Cihazları Tara (Nmap)", command=self.scan_wifi).pack(pady=5)
        tk.Button(tab, text="🔒 VPN Durumu", command=lambda: self.log(self.net_log, subprocess.run("wg show", shell=True, capture_output=True, text=True).stdout or "VPN Bağlı Değil")).pack(pady=5)

        self.net_log = tk.Text(tab, height=15, bg="black", fg="#00aaff", font=("Consolas", 10))
        self.net_log.pack(pady=10, padx=10, fill="both", expand=True)

    def scan_wifi(self):
        self.log(self.net_log, "[*] Ağdaki cihazlar taranıyor...")
        ip = subprocess.run("ip -o -4 addr show | awk '{print $4}' | grep -v 127.0.0 | head -1", shell=True, capture_output=True, text=True).stdout.strip()
        if ip:
            res = subprocess.run(f"nmap -sn {ip}", shell=True, capture_output=True, text=True).stdout
            self.log(self.net_log, res)
        else:
            self.log(self.net_log, "Ağ bulunamadı.")

    # ================= 5. TEMİZLİK =================
    def create_cleanup_tab(self):
        tab = tk.Frame(self.notebook, bg="#2b2b2b")
        self.notebook.add(tab, text="🧹 Temizlik")

        tk.Button(tab, text="🗑️ Önbellek Temizle", command=self.cleanup).pack(pady=10)
        tk.Button(tab, text="🚫 İzleyicileri Engelle", command=self.block_trackers).pack(pady=5)
        tk.Button(tab, text="🔄 Sistemi Güncelle", command=self.system_update).pack(pady=5)

        self.clean_log = tk.Text(tab, height=15, bg="black", fg="#ff66cc", font=("Consolas", 10))
        self.clean_log.pack(pady=10, padx=10, fill="both", expand=True)

    def cleanup(self):
        self.log(self.clean_log, "[*] Önbellek temizleniyor...")
        subprocess.run("rm -rf ~/.cache/* /tmp/*", shell=True)
        self.log(self.clean_log, "✅ Temizlik tamamlandı.")

    def block_trackers(self):
        self.log(self.clean_log, "[*] Reklam ve izleyiciler /etc/hosts dosyasına ekleniyor...")
        domains = ["doubleclick.net", "google-analytics.com", "facebook.com", "adservice.google.com"]
        
        if os.geteuid() != 0:
            self.log(self.clean_log, "⚠️ İzleyicileri engellemek için uygulamayı 'sudo ./uygulama' ile açmalısın!")
            return

        with open("/etc/hosts", "a") as f:
            for d in domains: f.write(f"0.0.0.0 {d}\n")
        self.log(self.clean_log, "✅ İzleyiciler engellendi!")

    def system_update(self):
        self.log(self.clean_log, "[*] Güncellemeler denetleniyor...")
        if os.geteuid() != 0:
            self.log(self.clean_log, "⚠️ Güncelleme için uygulamayı 'sudo ./uygulama' ile açmalısın!")
            return
        res = subprocess.run("apt update && apt upgrade -y", shell=True, capture_output=True, text=True)
        self.log(self.clean_log, "✅ Sistem güncel." if res.returncode == 0 else "⚠️ Güncelleme başarısız.")

if __name__ == "__main__":
    root = tk.Tk()
    app = AvastrixUltimate(root)
    root.mainloop()
