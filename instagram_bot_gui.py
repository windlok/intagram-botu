"""
instagram_bot_gui.py - Görsel Arayüzlü Instagram Hikâye Beğeni Botu
===================================================================

Bu dosyayı PyInstaller ile tek .exe'ye çevirip
hiç kod bilmeyen birine bile verebilirsiniz.

Kullanım:
  1. Çift tıkla çalıştır
  2. Kullanıcı adı / şifre gir
  3. "BAŞLAT" butonuna bas
  4. Bot otomatik çalışsın

Exe'ye çevirmek için:
  pip install pyinstaller
  pyinstaller --onefile --windowed --name "InstagramHikayeBegeni" instagram_bot_gui.py
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import logging
import random
import time
import sys
import json
import os
from datetime import datetime, date
from pathlib import Path
from queue import Queue
from tkinter import messagebox

# instagrapi (bot çalıştığında import edilir)
# Hata durumunda kullanıcıya bildirim gösterilir


# ============================================================
# ÖZEL LOG HANDLER'ı — Logları hem terminale hem GUI kuyruğuna basar
# ============================================================

class QueueHandler(logging.Handler):
    """Log kayıtlarını bir Queue'ya gönderir, GUI thread'i oradan okur."""
    def __init__(self, log_queue: Queue):
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record):
        self.log_queue.put(self.format(record))


# ============================================================
# BOT İŞLEMCİSİ (AYRİ THREAD'DE ÇALIŞIR)
# ============================================================

class BotWorker:
    """
    Bot mantığını ayrı bir thread'de çalıştırır.
    GUI donmaz, kullanıcı istediği an durdurabilir.
    """
    def __init__(self, config: dict, log_queue: Queue):
        self.config = config
        self.log_queue = log_queue
        self._durduruldu = threading.Event()

    def log(self, seviye, mesaj):
        """Kuyruğa log mesajı ekler. (GUI tarafı okur)"""
        kayit = logging.LogRecord(
            name="Bot",
            level=seviye,
            pathname="",
            lineno=0,
            msg=mesaj,
            args=None,
            exc_info=None,
        )
        self.log_queue.put(self._format(kayit))

    def _format(self, record):
        """Log kaydını okunabilir metne çevirir."""
        zaman = datetime.now().strftime("%H:%M:%S")
        return f"{zaman} | {record.getMessage()}"

    def durdur(self):
        """Bot'dan çıkış sinyali gönderir."""
        self._durduruldu.set()

    def calis(self):
        """Ana bot döngüsü — ayrı thread'de çalışır."""
        try:
            self._calis_ic()
        except Exception as e:
            self.log(logging.ERROR, f"❌ Beklenmeyen hata: {e}")
        finally:
            self.log(logging.INFO, "🏁 Bot durdu.")

    def _calis_ic(self):
        # --- importlar (thread içinde yapılır, hata varsa yakalanır) ---
        try:
            from instagrapi import Client
            from instagrapi.exceptions import (
                LoginRequired, ChallengeRequired,
                ClientError, ClientLoginRequired, RateLimitError,
            )
        except ImportError:
            self.log(logging.ERROR,
                     "instagrapi kütüphanesi bulunamadı. Lütfen 'pip install instagrapi' çalıştırın.")
            return

        # --- session dosyası yolları ---
        # PyInstaller ile paketlenmişse _MEIPASS klasöründe çalışır
        # session dosyalarını exe'nin yanında oluşturalım
        if getattr(sys, 'frozen', False):
            taban = os.path.dirname(sys.executable)
        else:
            taban = os.path.dirname(os.path.abspath(__file__))

        session_dosyasi = os.path.join(taban, "session.json")
        istatistik_dosyasi = os.path.join(taban, "daily_stats.json")
        cfg = self.config

        # --- istatistik yükle ---
        gunluk_begeni = self._istatistik_yukle(istatistik_dosyasi)
        self.log(logging.INFO, f"📊 Günlük beğeni: {gunluk_begeni}/{cfg['max_likes_per_day']}")

        if gunluk_begeni >= cfg["max_likes_per_day"]:
            self.log(logging.INFO, f"🏁 Günlük limit doldu ({cfg['max_likes_per_day']}).")
            return

        # --- istemci hazırla ---
        client = Client()
        client.delay_range = [1, 3]

        # --- giriş ---
        if not self._giris_yap(client, cfg["username"], cfg["password"], session_dosyasi):
            return

        # --- hikayeleri beğen ---
        self._hikayeleri_begen(client, cfg, gunluk_begeni, istatistik_dosyasi)

        # --- oturumu kapat ---
        try:
            client.logout()
        except Exception:
            pass
        self.log(logging.INFO, "🔒 Oturum kapatıldı.")

    # ----------------------------------------------------------
    # İSTATİSTİK
    # ----------------------------------------------------------
    def _istatistik_yukle(self, dosya_yolu):
        if not Path(dosya_yolu).exists():
            return 0
        try:
            with open(dosya_yolu, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("tarih") != str(date.today()):
                return 0
            return data.get("begeni_sayisi", 0)
        except (json.JSONDecodeError, IOError):
            return 0

    def _istatistik_kaydet(self, dosya_yolu, sayi):
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            json.dump({"tarih": str(date.today()), "begeni_sayisi": sayi}, f)

    # ----------------------------------------------------------
    # GİRİŞ
    # ----------------------------------------------------------
    def _giris_yap(self, client, username, password, session_dosyasi):
        # Önce kayıtlı session dene
        if Path(session_dosyasi).exists():
            try:
                client.load_settings(session_dosyasi)
                client.get_timeline_feed()
                self.log(logging.INFO, f"✅ Kayıtlı oturum yüklendi: @{username}")
                return True
            except Exception:
                self.log(logging.WARNING, "⚠️  Kayıtlı oturum geçersiz, yeniden giriş yapılıyor.")

        self.log(logging.INFO, "🔑 Giriş yapılıyor...")
        try:
            client.login(username, password)
            self.log(logging.INFO, f"✅ Giriş başarılı: @{username}")
            client.dump_settings(session_dosyasi)
            return True
        except ChallengeRequired:
            self.log(logging.WARNING, "⚠️  Instagram güvenlik kodu istedi!")
            self.log(logging.INFO, "Telefon/e-postanıza gelen kodu girin.")
            return False  # GUI üzerinden challenge çözmek karmaşık, kullanıcıya bildir
        except LoginRequired as e:
            self.log(logging.ERROR, f"❌ Giriş başarısız: {e}")
            return False
        except Exception as e:
            self.log(logging.ERROR, f"❌ Giriş hatası: {e}")
            return False

    # ----------------------------------------------------------
    # HİKÂYELERİ BEĞEN
    # ----------------------------------------------------------
    def _hikayeleri_begen(self, client, cfg, gunluk_begeni, istatistik_dosyasi):
        begenilen = 0
        islenen = 0
        isinma = True
        batch_sayaci = 0
        hata_tekrari = 0

        try:
            self.log(logging.INFO, "📸 Hikâye akışı alınıyor...")
            feed = client.story_feed()
            hikayeler = getattr(feed, "tray", [])

            if not hikayeler:
                self.log(logging.INFO, "📭 Beğenilecek hikâye bulunamadı.")
                return

            self.log(logging.INFO, f"📸 {len(hikayeler)} kişinin hikâyesi bulundu.")

            for sira, kullanici_tray in enumerate(hikayeler, 1):
                # DURDURMA KONTROLÜ
                if self._durduruldu.is_set():
                    self.log(logging.INFO, "⏹ Kullanıcı tarafından durduruldu.")
                    break

                try:
                    kullanici_adi = kullanici_tray.user.username
                except AttributeError:
                    continue

                # AKILLI ATLAMA
                if random.random() > cfg["engage_ratio"]:
                    self._insan_gibi_bekle("gecis", isinma)
                    continue

                story_items = getattr(kullanici_tray, "items", [])
                if not story_items:
                    continue

                self.log(logging.INFO, f"\n[{sira}/{len(hikayeler)}] @{kullanici_adi}")

                for story in story_items:
                    if self._durduruldu.is_set():
                        break

                    # LİMİT KONTROLÜ
                    if begenilen >= cfg["max_likes_per_run"]:
                        self.log(logging.INFO, f"🏁 Çalıştırma limiti ({cfg['max_likes_per_run']})")
                        self._istatistik_kaydet(istatistik_dosyasi, gunluk_begeni + begenilen)
                        return

                    if gunluk_begeni + begenilen >= cfg["max_likes_per_day"]:
                        self.log(logging.INFO, f"🏁 Günlük limit ({cfg['max_likes_per_day']})")
                        self._istatistik_kaydet(istatistik_dosyasi, gunluk_begeni + begenilen)
                        return

                    # AKILLI BEĞENME KARARI
                    begen = random.random() < cfg["like_ratio"]

                    try:
                        if begen:
                            client.story_like(story.id)
                            begenilen += 1
                            islenen += 1
                            batch_sayaci += 1
                            hata_tekrari = 0
                            self.log(logging.INFO,
                                     f"  ❤️  Beğenildi [{begenilen}/{cfg['max_likes_per_run']}]")
                            self._insan_gibi_bekle("begeni", isinma)
                        else:
                            islenen += 1
                            batch_sayaci += 1
                            hata_tekrari = 0
                            self.log(logging.INFO, "  👁️  İzlendi (beğenilmedi)")
                            self._insan_gibi_bekle("izleme", isinma)

                        # BATCH MOLASI
                        if batch_sayaci >= cfg["batch_size"]:
                            mola = random.randint(cfg["batch_rest_min"], cfg["batch_rest_max"])
                            self.log(logging.INFO, f"🌙 {mola}s mola...")
                            # Mola sırasında da durdurma kontrolü
                            for _ in range(mola):
                                if self._durduruldu.is_set():
                                    return
                                time.sleep(1)
                            batch_sayaci = 0

                        # ISINMA FAZI (ilk 5 işlem)
                        if isinma and islenen >= 5:
                            isinma = False
                            self.log(logging.INFO, "🔥 Isınma tamam.")

                    except RateLimitError:
                        hata_tekrari += 1
                        bekle = min(60 * hata_tekrari, 300)
                        self.log(logging.WARNING, f"🐢 Rate limit! {bekle}s bekleniyor...")
                        for _ in range(bekle):
                            if self._durduruldu.is_set():
                                return
                            time.sleep(1)
                    except ClientError as e:
                        self.log(logging.WARNING, f"  ⚠️  {e}")
                        continue

                self._insan_gibi_bekle("gecis", isinma)

            # RAPOR
            toplam = gunluk_begeni + begenilen
            self._istatistik_kaydet(istatistik_dosyasi, toplam)
            self.log(logging.INFO, f"\n✅ TAMAMLANDI")
            self.log(logging.INFO, f"   Bu çalışma: {begenilen} beğeni, {islenen} işlem")
            self.log(logging.INFO, f"   Günlük toplam: {toplam}/{cfg['max_likes_per_day']}")

        except ClientLoginRequired:
            self.log(logging.ERROR, "❌ Oturum süresi doldu.")
            if Path(session_dosyasi).exists():
                os.remove(session_dosyasi)
        except Exception as e:
            self.log(logging.ERROR, f"❌ Hata: {e}")

    # ----------------------------------------------------------
    # BEKLEME
    # ----------------------------------------------------------
    def _insan_gibi_bekle(self, eylem, isinma=False):
        sureler = {
            "gecis":  (2, 5),
            "begeni": (3, 8),
            "izleme": (4, 10),
        }
        min_sn, max_sn = sureler.get(eylem, (3, 8))
        if isinma:
            min_sn *= 1.5
            max_sn *= 1.5
        sure = random.uniform(min_sn, max_sn)
        for _ in range(int(sure)):
            if self._durduruldu.is_set():
                return
            time.sleep(1)


# ============================================================
# GRAFİK ARAYÜZ (Tkinter)
# ============================================================

class InstagramBotGUI:
    def __init__(self):
        self.pencere = tk.Tk()
        self.pencere.title("Instagram Hikâye Beğeni Botu")
        self.pencere.geometry("680x600")
        self.pencere.resizable(False, False)
        self.pencere.configure(bg="#f0f0f0")

        # Simge (isteğe bağlı, .ico dosyası varsa)
        try:
            self.pencere.iconbitmap("instagram.ico")
        except Exception:
            pass

        # Bot worker referansı
        self.bot_thread = None
        self.bot_worker = None
        self.log_queue = Queue()

        # Arayüzü kur
        self._arayuzu_kur()

        # Log kuyruğunu dinleyen periyodik timer
        self.pencere.after(100, self._log_kuyrugu_oku)

        # Pencere kapanırken bot'u durdur
        self.pencere.protocol("WM_DELETE_WINDOW", self._kapat)

    # ----------------------------------------------------------
    # ARAYÜZ
    # ----------------------------------------------------------
    def _arayuzu_kur(self):
        # Başlık
        baslik = tk.Label(
            self.pencere,
            text="📱 Instagram Hikâye Beğeni Botu",
            font=("Arial", 16, "bold"),
            bg="#f0f0f0",
            fg="#333",
        )
        baslik.pack(pady=(15, 5))

        # Açıklama
        aciklama = tk.Label(
            self.pencere,
            text="Takip ettiğiniz kişilerin hikâyelerini otomatik beğenir.",
            font=("Arial", 9),
            bg="#f0f0f0",
            fg="#666",
        )
        aciklama.pack(pady=(0, 15))

        # --- ÇERÇEVE: Hesap Bilgileri ---
        cerceve_hesap = tk.LabelFrame(
            self.pencere, text="Hesap Bilgileri",
            font=("Arial", 10, "bold"),
            bg="#f0f0f0", padx=10, pady=10,
        )
        cerceve_hesap.pack(fill="x", padx=20, pady=5)

        # Kullanıcı adı
        tk.Label(cerceve_hesap, text="Kullanıcı Adı:", bg="#f0f0f0").grid(row=0, column=0, sticky="w", pady=3)
        self.entry_kullanici = tk.Entry(cerceve_hesap, width=35, font=("Arial", 10))
        self.entry_kullanici.grid(row=0, column=1, padx=10, pady=3, sticky="ew")

        # Şifre
        tk.Label(cerceve_hesap, text="Şifre:", bg="#f0f0f0").grid(row=1, column=0, sticky="w", pady=3)
        self.entry_sifre = tk.Entry(cerceve_hesap, width=35, font=("Arial", 10), show="*")
        self.entry_sifre.grid(row=1, column=1, padx=10, pady=3, sticky="ew")

        # --- ÇERÇEVE: Ayarlar ---
        cerceve_ayar = tk.LabelFrame(
            self.pencere, text="Ayarlar",
            font=("Arial", 10, "bold"),
            bg="#f0f0f0", padx=10, pady=10,
        )
        cerceve_ayar.pack(fill="x", padx=20, pady=5)

        # Maksimum beğeni
        tk.Label(cerceve_ayar, text="Maks. Beğeni:", bg="#f0f0f0").grid(row=0, column=0, sticky="w", pady=3)
        self.spin_begeni = tk.Spinbox(cerceve_ayar, from_=5, to=500, width=8, font=("Arial", 10))
        self.spin_begeni.delete(0, "end")
        self.spin_begeni.insert(0, "50")
        self.spin_begeni.grid(row=0, column=1, sticky="w", pady=3)
        tk.Label(cerceve_ayar, text="(tek çalıştırmada)", bg="#f0f0f0", fg="#888", font=("Arial", 8)).grid(row=0, column=2, sticky="w", padx=5)

        # Beğeni oranı
        tk.Label(cerceve_ayar, text="Beğeni Oranı:", bg="#f0f0f0").grid(row=1, column=0, sticky="w", pady=3)
        self.slider_oran = tk.Scale(
            cerceve_ayar, from_=10, to=100, orient="horizontal",
            length=200, showvalue=True, bg="#f0f0f0",
            font=("Arial", 9),
        )
        self.slider_oran.set(70)
        self.slider_oran.grid(row=1, column=1, sticky="w", pady=3)
        tk.Label(cerceve_ayar, text="(%70 = her 10 hikâyeden 7'si beğenilir)", bg="#f0f0f0", fg="#888", font=("Arial", 8)).grid(row=1, column=2, sticky="w", padx=5)

        cerceve_ayar.columnconfigure(1, weight=1)

        # --- BUTONLAR ---
        cerceve_buton = tk.Frame(self.pencere, bg="#f0f0f0")
        cerceve_buton.pack(pady=10)

        self.btn_baslat = tk.Button(
            cerceve_buton, text="🚀 BAŞLAT",
            font=("Arial", 11, "bold"),
            bg="#4CAF50", fg="white",
            padx=25, pady=8, cursor="hand2",
            command=self._baslat,
        )
        self.btn_baslat.pack(side="left", padx=5)

        self.btn_durdur = tk.Button(
            cerceve_buton, text="⏹ DURDUR",
            font=("Arial", 11, "bold"),
            bg="#f44336", fg="white",
            padx=25, pady=8, cursor="hand2",
            state="disabled",
            command=self._durdur,
        )
        self.btn_durdur.pack(side="left", padx=5)

        # --- LOG ALANI ---
        cerceve_log = tk.LabelFrame(
            self.pencere, text="İşlem Kaydı",
            font=("Arial", 10, "bold"),
            bg="#f0f0f0", padx=5, pady=5,
        )
        cerceve_log.pack(fill="both", expand=True, padx=20, pady=5)

        self.log_alani = scrolledtext.ScrolledText(
            cerceve_log, width=80, height=15,
            font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4",
            state="disabled", wrap="word",
        )
        self.log_alani.pack(fill="both", expand=True)

        # Renk tag'leri
        self.log_alani.tag_config("INFO", foreground="#d4d4d4")
        self.log_alani.tag_config("WARNING", foreground="#ffa500")
        self.log_alani.tag_config("ERROR", foreground="#ff4444")
        self.log_alani.tag_config("BILGI", foreground="#4fc3f7")

        # --- DURUM ÇUBUĞU ---
        self.durum_label = tk.Label(
            self.pencere, text="Durum: Hazır",
            font=("Arial", 9), bg="#ddd", fg="#333",
            anchor="w", padx=10, pady=5,
        )
        self.durum_label.pack(fill="x", side="bottom")

    # ----------------------------------------------------------
    # LOG KUYRUĞU OKUYUCU (periyodik olarak çağrılır)
    # ----------------------------------------------------------
    def _log_kuyrugu_oku(self):
        while not self.log_queue.empty():
            mesaj = self.log_queue.get_nowait()
            self._log_ekle(mesaj)
        self.pencere.after(100, self._log_kuyrugu_oku)

    def _log_ekle(self, mesaj: str):
        """Log alanına renklendirilmiş mesaj ekler."""
        self.log_alani.config(state="normal")
        if "❌" in mesaj or "Hata" in mesaj:
            tag = "ERROR"
        elif "⚠️" in mesaj or "🐢" in mesaj or "Rate" in mesaj:
            tag = "WARNING"
        elif "✅" in mesaj or "❤️" in mesaj:
            tag = "BILGI"
        else:
            tag = "INFO"
        self.log_alani.insert("end", mesaj + "\n", tag)
        self.log_alani.see("end")
        self.log_alani.config(state="disabled")

    # ----------------------------------------------------------
    # BUTON İŞLEMLERİ
    # ----------------------------------------------------------
    def _baslat(self):
        kullanici = self.entry_kullanici.get().strip()
        sifre = self.entry_sifre.get().strip()

        if not kullanici or not sifre:
            messagebox.showwarning("Eksik Bilgi", "Kullanıcı adı ve şifre girin.")
            return

        try:
            max_begeni = int(self.spin_begeni.get())
        except ValueError:
            messagebox.showwarning("Hatalı Değer", "Maksimum beğeni sayısı geçersiz.")
            return

        like_oran = self.slider_oran.get() / 100.0

        # Konfigürasyon
        config = {
            "username": kullanici,
            "password": sifre,
            "max_likes_per_day": 200,
            "max_likes_per_run": max_begeni,
            "like_ratio": like_oran,
            "engage_ratio": 0.85,
            "batch_size": 10,
            "batch_rest_min": 30,
            "batch_rest_max": 90,
        }

        # Worker'ı başlat
        self.bot_worker = BotWorker(config, self.log_queue)
        self.bot_thread = threading.Thread(target=self.bot_worker.calis, daemon=True)
        self.bot_thread.start()

        # UI durumu
        self.btn_baslat.config(state="disabled", bg="#999")
        self.btn_durdur.config(state="normal", bg="#f44336")
        self.durum_label.config(text="Durum: ✅ Çalışıyor...", bg="#c8e6c9")
        self._log_ekle("🚀 Bot başlatıldı...")

        # Thread bitince UI'ı güncelle
        self.pencere.after(1000, self._thread_kontrol)

    def _thread_kontrol(self):
        if self.bot_thread and not self.bot_thread.is_alive():
            self._ui_sifirla()
            return
        self.pencere.after(1000, self._thread_kontrol)

    def _durdur(self):
        if self.bot_worker:
            self.bot_worker.durdur()
            self._log_ekle("⏹ Durduruluyor...")
        self.btn_durdur.config(state="disabled", bg="#999")

    def _ui_sifirla(self):
        self.btn_baslat.config(state="normal", bg="#4CAF50")
        self.btn_durdur.config(state="disabled", bg="#999")
        self.durum_label.config(text="Durum: Hazır", bg="#ddd")
        self.bot_thread = None
        self.bot_worker = None

    def _kapat(self):
        if self.bot_worker:
            self.bot_worker.durdur()
        self.pencere.destroy()

    def baslat(self):
        """GUI'yi başlatır."""
        self.pencere.mainloop()


# ============================================================
# ÇALIŞTIRMA NOKTASI
# ============================================================

if __name__ == "__main__":
    app = InstagramBotGUI()
    app.baslat()
