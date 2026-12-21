"""Ortak veritabanı (SQLite / CSV) okuma yardımcıları.

Tüm modüller Modül 1'in ürettiği `mhrs_modul1.db` veritabanına
tek bir standart katman üzerinden erişir.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "mhrs_modul1.db"
OZET_JSON_PATH = BASE_DIR / "modul1_ozet_istatistikler.json"
OZET_MD_PATH = BASE_DIR / "modul1_ozet_raporu.md"

TABLOLAR = [
    "hastalar",
    "doktorlar",
    "poliklinikler",
    "doktor_calisma_saatleri",
    "randevular",
    "sikayetler",
    "hasta_noshow_gecmisi",
]


def get_db_path() -> Path:
    """Varsayılan SQLite veritabanı yolunu döndürür."""
    return DEFAULT_DB_PATH


def db_mevcut_mu(db_path: Path | None = None) -> bool:
    """Veritabanı dosyasının var olup olmadığını kontrol eder."""
    path = db_path or DEFAULT_DB_PATH
    return path.exists() and path.is_file()


@st.cache_data(ttl=60, show_spinner=False)
def tablo_yukle(tablo_adi: str, db_path_str: str | None = None) -> pd.DataFrame:
    """Belirtilen tabloyu SQLite'dan (yoksa CSV'den) DataFrame olarak yükler."""
    if tablo_adi not in TABLOLAR:
        raise ValueError(f"Geçersiz tablo adı: {tablo_adi}")

    path = Path(db_path_str) if db_path_str else DEFAULT_DB_PATH
    if path.exists():
        with sqlite3.connect(path) as conn:
            return pd.read_sql_query(f"SELECT * FROM {tablo_adi}", conn)

    csv_path = BASE_DIR / f"{tablo_adi}.csv"
    if csv_path.exists():
        return pd.read_csv(csv_path)

    return pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def sorgu_calistir(sql: str, db_path_str: str | None = None) -> pd.DataFrame:
    """Veritabanında salt-okunur SELECT sorgusu çalıştırır."""
    path = Path(db_path_str) if db_path_str else DEFAULT_DB_PATH
    if not path.exists():
        return pd.DataFrame()
    with sqlite3.connect(path) as conn:
        return pd.read_sql_query(sql, conn)


@st.cache_data(ttl=60, show_spinner=False)
def sistem_ozeti_getir(db_path_str: str | None = None) -> dict[str, Any]:
    """Sidebar ve üst KPI kartları için hızlı özet metrikleri döndürür."""
    path = Path(db_path_str) if db_path_str else DEFAULT_DB_PATH
    ozet: dict[str, Any] = {
        "db_var": path.exists(),
        "tablo_sayilari": {},
        "iptal_orani": 0.0,
        "gelmedi_orani": 0.0,
    }
    if not path.exists():
        return ozet

    with sqlite3.connect(path) as conn:
        cur = conn.cursor()
        for tablo in TABLOLAR:
            try:
                cur.execute(f"SELECT COUNT(*) FROM {tablo}")
                ozet["tablo_sayilari"][tablo] = cur.fetchone()[0]
            except sqlite3.Error:
                ozet["tablo_sayilari"][tablo] = 0

        toplam_randevu = ozet["tablo_sayilari"].get("randevular", 0)
        if toplam_randevu > 0:
            cur.execute("SELECT COUNT(*) FROM randevular WHERE durum = 'İptal Edildi'")
            iptal = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM randevular WHERE durum = 'Gelmedi'")
            gelmedi = cur.fetchone()[0]
            ozet["iptal_orani"] = round((iptal / toplam_randevu) * 100, 1)
            ozet["gelmedi_orani"] = round((gelmedi / toplam_randevu) * 100, 1)

    return ozet


def ozet_json_oku() -> dict[str, Any] | None:
    """Modül 1 Bonus 3 özet JSON dosyasını okur."""
    if not OZET_JSON_PATH.exists():
        return None
    return json.loads(OZET_JSON_PATH.read_text(encoding="utf-8"))


def ozet_rapor_md_oku() -> str | None:
    """Modül 1 Bonus 3 özet Markdown raporunu okur."""
    if not OZET_MD_PATH.exists():
        return None
    return OZET_MD_PATH.read_text(encoding="utf-8")
