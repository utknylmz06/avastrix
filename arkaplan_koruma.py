import subprocess
import os
import shutil
import sys

# Klasör yollarını belirle
INDIRELENLER = os.path.expanduser("~/İndirilenler")  # Eğer klasörün adı İngilizce ise ~/Downloads yap
KARANTINA = os.path.expanduser("~/Masaüstü/Karantina")
os.makedirs(KARANTINA, exist_ok=True)

def bildirim_gonder(baslik, mesaj):
    # Ekranın sağ üst köşesinde bildirim çıkartır
    subprocess.run(["notify-send", baslik, mesaj])

print("[*] Arka plan koruması başlatıldı. İndirilenler klasörü izleniyor...")

# inotifywait komutu ile İndirilenler klasörünü izle (sadece dosya indirmesi bittiğinde tetiklenir)
process = subprocess.Popen(
    ["inotifywait", "-m", "-e", "close_write", INDIRELENLER],
    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
)

for line in process.stdout:
    if line.strip():
        parcalar = line.split()
        if len(parcalar) >= 3:
            dosya_yolu = os.path.join(parcalar[0], parcalar[2])
            
            # Eğer bu bir klasör değil de dosyaysa tarama yap
            if os.path.isfile(dosya_yolu):
                print(f"[*] Yeni dosya indirildi, taranıyor: {dosya_yolu}")
                
                # ClamAV ile dosyayı tara
                tarama = subprocess.run(["clamscan", "--no-summary", dosya_yolu], capture_output=True, text=True)
                
                # ClamAV virüs bulursa returncode 1 döner
                if tarama.returncode == 1:
                    dosya_adi = os.path.basename(dosya_yolu)
                    hedef_yol = os.path.join(KARANTINA, dosya_adi + ".quarantine")
                    
                    # Dosyayı karantinaya taşı ve uzantısını değiştir
                    try:
                        shutil.move(dosya_yolu, hedef_yol)
                        bildirim_gonder("🚨 TEHDİT BULUNDU!", f"{dosya_adi} zararlı yazılım içeriyor! Karantinaya kilitlendi.")
                        print(f"[!] VİRÜS YAKALANDI: {dosya_adi} -> Karantinaya alındı.")
                    except Exception as e:
                        print(f"[HATA] Karantinaya alınamadı: {e}")
                else:
                    print(f"[+] Dosya temiz: {os.path.basename(dosya_yolu)}")
