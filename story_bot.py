"""
story_bot.py - Akıllı Instagram Hikâye Beğeni Botu
===================================================

Kütüphane: instagrapi (API tabanlı → ban riski daha düşük)
Özellikler:
  - Session kalıcılığı (her seferinde giriş yapmaz)
  - Akıllı beğeni oranı (tüm hikâyeleri değil, %70'ini beğenir)
  - Kullanıcı atlama (bazı hesapları tamamen geçer)
  - Günlük limit takibi (daily_stats.json ile kalıcı sayaç)
  - Zaman bilinci (sadece 08:00-23:00 arası çalışır)
  - Batch işleme (her 10 işlemde 30-90sn mola)
  - Isınma fazı (ilk 5 işlem daha yavaş)
  - Hata yedekleme / exponential backoff
  - İsteğe bağlı proxy desteği
"""

import random
import time
import sys
import json
import os
import logging
from datetime import datetime, date
from pathlib import Path

from instagrapi import Client
from instagrapi.exceptions import (
    LoginRequired,
    ChallengeRequired,
    ClientError,
    ClientLoginRequired,
    RateLimitError,
)

from config import get_config, validate_config

# ---------- LOG AYARLARI ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------- SABİTLER ----------
ISTATISTIK_DOSYASI = "daily_stats.json"
SESSION_DOSYASI = "session.json"


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

def rastgele_bekle(min_sn: float, max_sn: float):
    """min_sn ile max_sn arasında rastgele bekleme yapar."""
    sure = random.uniform(min_sn, max_sn)
    logger.info(f"  ⏳ {sure:.1f}s bekleniyor...")
    time.sleep(sure)


def insan_gibi_bekle(eylem_tipi: str, isinma: bool = False):
    """
    Eylem tipine göre farklı bekleme süreleri uygular.
    Isınma fazındayken süreler 1.5 katına çıkar.
    """
    sureler = {
        "giris":       (5, 12),   # giriş yaparken daha yavaş
        "gecis":       (2, 5),    # kullanıcıdan kullanıcıya geçiş
        "begeni":      (3, 8),    # beğeni arası
        "izleme":      (4, 10),   # hikâye izleme süresi
        "hata":        (15, 30),  # hata sonrası bekleme
    }
    min_sn, max_sn = sureler.get(eylem_tipi, (3, 8))
    if isinma:
        min_sn *= 1.5
        max_sn *= 1.5
    rastgele_bekle(min_sn, max_sn)


# ============================================================
# İSTATİSTİK YÖNETİMİ
# ============================================================

def istatistik_yukle():
    """daily_stats.json dosyasından günlük istatistikleri yükler.
    Eğer dosya yoksa veya boşsa sıfırlanmış hâlini döndürür."""
    if not Path(ISTATISTIK_DOSYASI).exists():
        return {"tarih": str(date.today()), "begeni_sayisi": 0}
    try:
        with open(ISTATISTIK_DOSYASI, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Eğer kayıtlı tarih bugün değilse sıfırla
        if data.get("tarih") != str(date.today()):
            data = {"tarih": str(date.today()), "begeni_sayisi": 0}
        return data
    except (json.JSONDecodeError, IOError):
        return {"tarih": str(date.today()), "begeni_sayisi": 0}


def istatistik_kaydet(data: dict):
    """Güncel istatistikleri daily_stats.json dosyasına yazar."""
    with open(ISTATISTIK_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ============================================================
# OTURUM YÖNETİMİ
# ============================================================

def oturum_yukle(client: Client):
    """Varsa kayıtlı session'ı yükler. Başarılıysa True döner."""
    if not Path(SESSION_DOSYASI).exists():
        logger.info("Kayıtlı oturum bulunamadı, yeni giriş yapılacak.")
        return False
    try:
        client.load_settings(SESSION_DOSYASI)
        client.get_timeline_feed()
        logger.info("✅ Kayıtlı oturum yüklendi ve geçerli.")
        return True
    except Exception as e:
        logger.warning(f"⚠️  Kayıtlı oturum geçersiz ({e}), yeniden giriş yapılacak.")
        return False


def oturum_kaydet(client: Client):
    """Oturum bilgilerini session.json dosyasına kaydeder."""
    try:
        client.dump_settings(SESSION_DOSYASI)
        logger.info("💾 Oturum kaydedildi.")
    except Exception as e:
        logger.warning(f"⚠️  Oturum kaydedilemedi: {e}")


# ============================================================
# GİRİŞ İŞLEMLERİ
# ============================================================

def instagrama_giris_yap(client: Client, username: str, password: str):
    """
    Instagram'a giriş yapar. Önce kayıtlı session dener,
    olmazsa kullanıcı adı/şifre ile giriş yapar.
    Challenge ve 2FA durumlarını yönetir.
    """
    # Önce kayıtlı session'ı dene
    if oturum_yukle(client):
        return True

    logger.info("Instagram'a giriş yapılıyor...")
    try:
        client.login(username, password)
        logger.info(f"✅ Giriş başarılı: @{username}")
        oturum_kaydet(client)
        return True
    except ChallengeRequired:
        logger.warning("⚠️  Instagram güvenlik doğrulaması (challenge) istedi.")
        try:
            otp = input("Challenge kodu (telefon/e-posta ile gelen kodu girin): ").strip()
            client.challenge_code(otp)
            logger.info("✅ Challenge başarıyla çözüldü.")
            oturum_kaydet(client)
            return True
        except Exception as e:
            logger.error(f"❌ Challenge çözülemedi: {e}")
            return False
    except LoginRequired as e:
        logger.error(f"❌ Giriş başarısız: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Beklenmeyen giriş hatası: {e}")
        return False


# ============================================================
# ZAMAN KONTROLÜ
# ============================================================

def calisma_saatleri_kontrol(baslangic: int, bitis: int):
    """Eğer şu anki saat çalışma aralığı dışındaysa botu durdurur."""
    simdiki_saat = datetime.now().hour
    if not (baslangic <= simdiki_saat < bitis):
        logger.warning(
            f"⏰ Şu an botun çalışma saati değil ({simdiki_saat:02d}:00). "
            f"Çalışma aralığı: {baslangic:02d}:00 - {bitis:02d}:00"
        )
        return False
    return True


# ============================================================
# ANA İŞLEM: HİKÂYELERİ AKILLI BEĞEN
# ============================================================

def hikayeleri_begen(client: Client, config: dict):
    """
    Takip edilen hesapların hikâyelerini akıllı şekilde beğenir.

    Akıllı davranışlar:
      - Kullanıcıların bir kısmını tamamen atla (engage_ratio)
      - Hikâyelerin bir kısmını beğenme, sadece izle (like_ratio)
      - Batch hâlinde işle, aralarda uzun molalar ver
      - Isınma fazı: ilk birkaç işlem daha yavaş
      - Günlük limitleri denetle
    """
    # İstatistikleri yükle
    stats = istatistik_yukle()
    gunluk_begeni = stats["begeni_sayisi"]
    logger.info(f"📊 Bugünkü beğeni: {gunluk_begeni}/{config['max_likes_per_day']}")

    if gunluk_begeni >= config["max_likes_per_day"]:
        logger.info(f"🏁 Günlük limit ({config['max_likes_per_day']}) doldu. Bot durduruluyor.")
        return

    try:
        # Hikâye akışını al
        logger.info("Hikâye akışı alınıyor...")
        feed = client.story_feed()
        hikayeler = getattr(feed, "tray", [])

        if not hikayeler:
            logger.info("📭 Beğenilecek hikâye bulunamadı.")
            return

        logger.info(f"📸 Toplam {len(hikayeler)} kişinin hikâyesi mevcut.")

        begenilen = 0          # bu çalıştırmada beğenilen
        islenen = 0            # bu çalıştırmada işlenen hikâye
        isinma = True          # ısınma fazı aktif
        batch_sayaci = 0       # batch sayacı
        hata_tekrari = 0       # üst üste hata sayısı (backoff için)

        for sira, kullanici_tray in enumerate(hikayeler, 1):
            try:
                kullanici_adi = kullanici_tray.user.username
            except AttributeError:
                continue

            # --- AKILLI ATLAMA: Kullanıcıların bir kısmını tamamen geç ---
            if random.random() > config["engage_ratio"]:
                logger.info(f"  ⏭️  @{kullanici_adi} atlandı (engage_ratio).")
                insan_gibi_bekle("gecis", isinma)
                continue

            story_items = getattr(kullanici_tray, "items", [])
            if not story_items:
                continue

            logger.info(f"\n[{sira}/{len(hikayeler)}] @{kullanici_adi} - {len(story_items)} hikâye")

            for story in story_items:
                # --- LİMİT KONTROLLERİ ---
                if begenilen >= config["max_likes_per_run"]:
                    logger.info(f"🏁 Çalıştırma limiti ({config['max_likes_per_run']}) doldu.")
                    istatistik_kaydet({"tarih": str(date.today()), "begeni_sayisi": gunluk_begeni + begenilen})
                    return

                if gunluk_begeni + begenilen >= config["max_likes_per_day"]:
                    logger.info(f"🏁 Günlük limit ({config['max_likes_per_day']}) doldu.")
                    istatistik_kaydet({"tarih": str(date.today()), "begeni_sayisi": gunluk_begeni + begenilen})
                    return

                # --- AKILLI BEĞENME: Her hikâyeyi değil, like_ratio kadarını beğen ---
                begenme_karari = random.random() < config["like_ratio"]

                try:
                    if begenme_karari:
                        client.story_like(story.id)
                        begenilen += 1
                        islenen += 1
                        batch_sayaci += 1
                        hata_tekrari = 0  # hata yok, sayacı sıfırla
                        logger.info(f"  ❤️  Beğenildi (toplam: {begenilen}, günlük: {gunluk_begeni + begenilen})")
                        insan_gibi_bekle("begeni", isinma)
                    else:
                        # Beğenme, sadece izle (daha doğal)
                        islenen += 1
                        batch_sayaci += 1
                        hata_tekrari = 0
                        logger.info(f"  👁️  İzlendi, beğenilmedi")
                        insan_gibi_bekle("izleme", isinma)

                    # --- BATCH KONTROLÜ: Belli sayıda işlemden sonra uzun mola ---
                    if batch_sayaci >= config["batch_size"]:
                        mola = random.randint(config["batch_rest_min"], config["batch_rest_max"])
                        logger.info(f"\n🌙 Batch tamamlandı. {mola}s mola...")
                        time.sleep(mola)
                        batch_sayaci = 0
                        logger.info("▶️  Devam ediliyor...\n")

                    # --- ISINMA FAZI: İlk 5 işlemden sonra kapat ---
                    if isinma and islenen >= 5:
                        isinma = False
                        logger.info("🔥 Isınma fazı tamamlandı, normal hıza geçiliyor.")

                except RateLimitError:
                    hata_tekrari += 1
                    bekle = min(60 * hata_tekrari, 300)  # maksimum 5 dakika
                    logger.warning(f"  🐢 Rate limit! {bekle}s bekleniyor...")
                    time.sleep(bekle)
                    continue

                except ClientError as e:
                    logger.warning(f"  ⚠️  Hikâye işlenemedi: {e}")
                    continue

            # Kullanıcılar arası geçiş beklemesi
            insan_gibi_bekle("gecis", isinma)

        # Çalıştırma sonu istatistikleri güncelle ve kaydet
        toplam_begeni = gunluk_begeni + begenilen
        istatistik_kaydet({"tarih": str(date.today()), "begeni_sayisi": toplam_begeni})
        logger.info(f"\n✅ İşlem tamamlandı.")
        logger.info(f"   Bu çalıştırmada: {begenilen} beğeni, {islenen} işlem")
        logger.info(f"   Güncel günlük toplam: {toplam_begeni}/{config['max_likes_per_day']}")

    except ClientLoginRequired:
        logger.error("❌ Oturum süresi doldu.")
        # Session geçersiz, dosyayı sil
        if Path(SESSION_DOSYASI).exists():
            os.remove(SESSION_DOSYASI)
            logger.info("🗑️  Geçersiz session dosyası silindi.")
    except Exception as e:
        logger.error(f"❌ Beklenmeyen hata: {e}")


# ============================================================
# ANA ÇALIŞTIRMA FONKSİYONU
# ============================================================

def main():
    logger.info("=" * 55)
    logger.info("📱  Akıllı Instagram Hikâye Beğeni Botu")
    logger.info("=" * 55)

    # Yapılandırmayı oku ve doğrula
    try:
        config = get_config()
        validate_config(config)
    except ValueError as e:
        logger.error(f"❌ {e}")
        sys.exit(1)

    # Zaman kontrolü
    if not calisma_saatleri_kontrol(config["active_hours_start"], config["active_hours_end"]):
        sys.exit(0)

    # İstemciyi yapılandır
    client = Client()
    client.delay_range = [1, 3]  # instagrapi'nin kendi beklemesi (minimal)

    # Proxy (isteğe bağlı)
    if config["use_proxy"] and config["proxy_url"]:
        client.set_proxy(config["proxy_url"])
        logger.info(f"🔌 Proxy kullanılıyor: {config['proxy_url']}")

    # Giriş yap
    if not instagrama_giris_yap(client, config["username"], config["password"]):
        sys.exit(1)

    # Hikâyeleri akıllıca beğen
    hikayeleri_begen(client, config)

    # Oturumu kapat ve kaydet
    try:
        client.logout()
        logger.info("🔒 Oturum kapatıldı.")
    except Exception:
        pass


if __name__ == "__main__":
    main()
