"""
config.py - Çevre değişkenlerinden tüm ayarları okuyan yardımcı modül.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def get_config():
    return {
        # ZORUNLU
        "username": os.getenv("INSTAGRAM_USERNAME"),
        "password": os.getenv("INSTAGRAM_PASSWORD"),

        # Limitler
        "max_likes_per_day": int(os.getenv("MAX_LIKES_PER_DAY", "200")),
        "max_likes_per_run": int(os.getenv("MAX_LIKES_PER_RUN", "50")),

        # Akıllı oranlar
        "like_ratio": float(os.getenv("LIKE_RATIO", "0.70")),
        "engage_ratio": float(os.getenv("ENGAGE_RATIO", "0.85")),

        # Bekleme
        "min_wait": int(os.getenv("MIN_WAIT", "3")),
        "max_wait": int(os.getenv("MAX_WAIT", "10")),
        "batch_size": int(os.getenv("BATCH_SIZE", "10")),
        "batch_rest_min": int(os.getenv("BATCH_REST_MIN", "30")),
        "batch_rest_max": int(os.getenv("BATCH_REST_MAX", "90")),

        # Zaman
        "active_hours_start": int(os.getenv("ACTIVE_HOURS_START", "8")),
        "active_hours_end": int(os.getenv("ACTIVE_HOURS_END", "23")),

        # Proxy
        "use_proxy": os.getenv("USE_PROXY", "False").strip().lower() == "true",
        "proxy_url": os.getenv("PROXY_URL", ""),
    }


def validate_config(config: dict):
    eksik = []
    if not config["username"]:
        eksik.append("INSTAGRAM_USERNAME")
    if not config["password"]:
        eksik.append("INSTAGRAM_PASSWORD")
    if eksik:
        raise ValueError(
            f"Eksik çevre değişkenleri: {', '.join(eksik)}. "
            f"Lütfen .env dosyasını oluşturun."
        )
