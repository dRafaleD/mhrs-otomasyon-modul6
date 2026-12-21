"""
MHRS Projesi - Modül 1: Veri Yönetimi ve Sentetik Veri Ekibi
Çekirdek 3: Poliklinik ve doktor çalışma saatleri listesini oluşturan tablo.

Ortak sabitlerden (modul1_sabitler.py) 12 poliklinik, 24 normalize doktor (doktor_id)
ve hafta içi 8 saat dilimini alır. Yalnızca Python standart kütüphanesi kullanır.

Notlar:
- Hafta sonu günleri (Cumartesi/Pazar) tabloda `aktif_mi = 0` olarak yer alır;
  randevu veya kapasite sorgularında `WHERE aktif_mi = 1` filtresi kullanılmalıdır.
- `slot_suresi_dk = 30` her randevu slotunun muayene süresini (30 dk) temsil eder;
  10:30-11:30 gibi 60 dakikalık aralıklarda kalan süre ara/hazırlık payıdır.
"""

import argparse
import csv
import os
import sqlite3

from modul1_sabitler import (
    POLIKLINIK_DOKTORLARI,
    POLIKLINIK_LISTESI,
    SAAT_DILIMLERI,
)

POLIKLINIK_DETAYLARI = {
    "Dahiliye": {"blok_kat": "A Blok - 1. Kat", "slot_suresi_dk": 30},
    "Kardiyoloji": {"blok_kat": "A Blok - 2. Kat", "slot_suresi_dk": 30},
    "Gastroenteroloji": {"blok_kat": "A Blok - 3. Kat", "slot_suresi_dk": 30},
    "Göz Hastalıkları": {"blok_kat": "B Blok - 1. Kat", "slot_suresi_dk": 30},
    "Kulak Burun Boğaz": {"blok_kat": "B Blok - 2. Kat", "slot_suresi_dk": 30},
    "Ortopedi": {"blok_kat": "C Blok - Zemin Kat", "slot_suresi_dk": 30},
    "Nöroloji": {"blok_kat": "C Blok - 1. Kat", "slot_suresi_dk": 30},
    "Dermatoloji": {"blok_kat": "B Blok - 3. Kat", "slot_suresi_dk": 30},
    "Göğüs Hastalıkları": {"blok_kat": "C Blok - 2. Kat", "slot_suresi_dk": 30},
    "Üroloji": {"blok_kat": "D Blok - 1. Kat", "slot_suresi_dk": 30},
    "Kadın Hastalıkları ve Doğum": {"blok_kat": "D Blok - 2. Kat", "slot_suresi_dk": 30},
    "Psikiyatri": {"blok_kat": "D Blok - 3. Kat", "slot_suresi_dk": 30},
}

GUNLER = [
    (1, "Pazartesi", "Normal Poliklinik", 1),
    (2, "Salı", "Normal Poliklinik", 1),
    (3, "Çarşamba", "Normal Poliklinik", 1),
    (4, "Perşembe", "Normal Poliklinik", 1),
    (5, "Cuma", "Normal Poliklinik", 1),
    (6, "Cumartesi", "Hafta Sonu (Kapalı)", 0),
    (7, "Pazar", "Hafta Sonu (Kapalı)", 0),
]

POLIKLINIK_ALANLARI = [
    "poliklinik_id",
    "poliklinik",
    "blok_kat",
    "calisma_gunleri",
    "hafta_sonu_acik_mi",
    "sabah_baslangic",
    "sabah_bitis",
    "ogle_arasi",
    "ogleden_sonra_baslangic",
    "ogleden_sonra_bitis",
    "gunluk_slot_sayisi",
    "doktor_sayisi",
    "aktif_mi",
]

CALISMA_SAATI_ALANLARI = [
    "calisma_id",
    "poliklinik_id",
    "poliklinik",
    "doktor_id",
    "doktor",
    "gun_no",
    "gun_adi",
    "vardiya_turu",
    "zaman_dilimi",
    "saat",
    "slot_suresi_dk",
    "aktif_mi",
]


def poliklinik_uret():
    """12 poliklinik için genel çalışma düzeni kayıtlarını üretir."""
    sabah_saatleri = [saat for dilim, saat in SAAT_DILIMLERI if dilim == "Sabah"]
    ogleden_sonra_saatleri = [
        saat for dilim, saat in SAAT_DILIMLERI if dilim == "Öğleden Sonra"
    ]

    poliklinikler = []
    for i, poliklinik_adi in enumerate(POLIKLINIK_LISTESI, start=1):
        doktorlar = POLIKLINIK_DOKTORLARI[poliklinik_adi]
        detay = POLIKLINIK_DETAYLARI[poliklinik_adi]
        poliklinikler.append(
            {
                "poliklinik_id": f"P{i:03d}",
                "poliklinik": poliklinik_adi,
                "blok_kat": detay["blok_kat"],
                "calisma_gunleri": "Pazartesi - Cuma",
                "hafta_sonu_acik_mi": 0,
                "sabah_baslangic": sabah_saatleri[0],
                "sabah_bitis": "12:00",
                "ogle_arasi": "12:00 - 13:30",
                "ogleden_sonra_baslangic": ogleden_sonra_saatleri[0],
                "ogleden_sonra_bitis": "17:00",
                "gunluk_slot_sayisi": len(SAAT_DILIMLERI),
                "doktor_sayisi": len(doktorlar),
                "aktif_mi": 1,
            }
        )
    return poliklinikler


def calisma_saati_uret(poliklinikler):
    """Her doktor için gün ve saat dilimi bazlı çalışma saatleri tablosunu üretir."""
    poliklinik_id_haritasi = {p["poliklinik"]: p["poliklinik_id"] for p in poliklinikler}
    calisma_saatleri = []

    c_id = 1
    for poliklinik_adi in POLIKLINIK_LISTESI:
        poliklinik_id = poliklinik_id_haritasi[poliklinik_adi]
        slot_suresi_dk = POLIKLINIK_DETAYLARI[poliklinik_adi]["slot_suresi_dk"]

        for doktor_bilgi in POLIKLINIK_DOKTORLARI[poliklinik_adi]:
            for gun_no, gun_adi, vardiya_turu, aktif_mi in GUNLER:
                for zaman_dilimi, saat in SAAT_DILIMLERI:
                    calisma_saatleri.append(
                        {
                            "calisma_id": f"CS{c_id:04d}",
                            "poliklinik_id": poliklinik_id,
                            "poliklinik": poliklinik_adi,
                            "doktor_id": doktor_bilgi["doktor_id"],
                            "doktor": doktor_bilgi["doktor_adi"],
                            "gun_no": gun_no,
                            "gun_adi": gun_adi,
                            "vardiya_turu": vardiya_turu,
                            "zaman_dilimi": zaman_dilimi,
                            "saat": saat,
                            "slot_suresi_dk": slot_suresi_dk,
                            "aktif_mi": aktif_mi,
                        }
                    )
                    c_id += 1
    return calisma_saatleri


def csv_kaydet(dosya_adi, satirlar, alanlar):
    with open(dosya_adi, mode="w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.DictWriter(f, fieldnames=alanlar)
        yazici.writeheader()
        if satirlar:
            yazici.writerows(satirlar)


def sqlite_kaydet(db_adi, poliklinikler, calisma_saatleri):
    db_dir = os.path.dirname(db_adi)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(db_adi)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    doktorlar_mevcut = (
        cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='doktorlar'").fetchone()
        is not None
    )

    cur.execute("DROP INDEX IF EXISTS ux_doktor_gun_saat")
    cur.execute("DROP INDEX IF EXISTS ix_calisma_poliklinik_gun")
    cur.execute("DROP TABLE IF EXISTS doktor_calisma_saatleri")
    cur.execute("DROP TABLE IF EXISTS poliklinikler")

    cur.execute(
        """
        CREATE TABLE poliklinikler (
            poliklinik_id TEXT PRIMARY KEY,
            poliklinik TEXT NOT NULL UNIQUE,
            blok_kat TEXT NOT NULL,
            calisma_gunleri TEXT NOT NULL,
            hafta_sonu_acik_mi INTEGER NOT NULL DEFAULT 0,
            sabah_baslangic TEXT NOT NULL,
            sabah_bitis TEXT NOT NULL,
            ogle_arasi TEXT NOT NULL,
            ogleden_sonra_baslangic TEXT NOT NULL,
            ogleden_sonra_bitis TEXT NOT NULL,
            gunluk_slot_sayisi INTEGER NOT NULL,
            doktor_sayisi INTEGER NOT NULL,
            aktif_mi INTEGER NOT NULL DEFAULT 1
        )
        """
    )

    fk_doktor = (
        ",\n            FOREIGN KEY (doktor_id) REFERENCES doktorlar (doktor_id)"
        if doktorlar_mevcut else ""
    )
    cur.execute(
        f"""
        CREATE TABLE doktor_calisma_saatleri (
            calisma_id TEXT PRIMARY KEY,
            poliklinik_id TEXT NOT NULL,
            poliklinik TEXT NOT NULL,
            doktor_id TEXT NOT NULL,
            doktor TEXT NOT NULL,
            gun_no INTEGER NOT NULL CHECK (gun_no BETWEEN 1 AND 7),
            gun_adi TEXT NOT NULL,
            vardiya_turu TEXT NOT NULL,
            zaman_dilimi TEXT NOT NULL,
            saat TEXT NOT NULL,
            slot_suresi_dk INTEGER NOT NULL,
            aktif_mi INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (poliklinik_id) REFERENCES poliklinikler (poliklinik_id){fk_doktor}
        )
        """
    )

    cur.execute(
        """
        CREATE UNIQUE INDEX ux_doktor_gun_saat
        ON doktor_calisma_saatleri (doktor_id, gun_no, saat)
        """
    )
    cur.execute(
        """
        CREATE INDEX ix_calisma_poliklinik_gun
        ON doktor_calisma_saatleri (poliklinik, gun_no, aktif_mi)
        """
    )

    if poliklinikler:
        cur.executemany(
            f"INSERT INTO poliklinikler ({', '.join(POLIKLINIK_ALANLARI)}) "
            f"VALUES ({', '.join(':' + k for k in POLIKLINIK_ALANLARI)})",
            poliklinikler,
        )

    if calisma_saatleri:
        cur.executemany(
            f"INSERT INTO doktor_calisma_saatleri ({', '.join(CALISMA_SAATI_ALANLARI)}) "
            f"VALUES ({', '.join(':' + k for k in CALISMA_SAATI_ALANLARI)})",
            calisma_saatleri,
        )

    conn.commit()
    conn.close()


def main():
    ap = argparse.ArgumentParser(
        description="MHRS Çekirdek 3 - Poliklinik ve doktor çalışma saatleri tablosu üretici"
    )
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü (varsayılan: .)")
    ap.add_argument(
        "--db",
        default="mhrs_modul1.db",
        help="SQLite veritabanı dosya adı veya yolu (varsayılan: mhrs_modul1.db)",
    )
    args = ap.parse_args()

    os.makedirs(args.cikti, exist_ok=True)

    poliklinikler = poliklinik_uret()
    calisma_saatleri = calisma_saati_uret(poliklinikler)

    poliklinikler_csv = os.path.join(args.cikti, "poliklinikler.csv")
    calisma_csv = os.path.join(args.cikti, "doktor_calisma_saatleri.csv")
    db_yolu = (
        args.db
        if os.path.isabs(args.db) or os.path.dirname(args.db)
        else os.path.join(args.cikti, args.db)
    )

    csv_kaydet(poliklinikler_csv, poliklinikler, POLIKLINIK_ALANLARI)
    csv_kaydet(calisma_csv, calisma_saatleri, CALISMA_SAATI_ALANLARI)
    sqlite_kaydet(db_yolu, poliklinikler, calisma_saatleri)

    aktif_kayit = sum(1 for c in calisma_saatleri if c["aktif_mi"] == 1)
    print(
        f"Çekirdek 3 tamamlandı: {len(poliklinikler)} poliklinik, "
        f"{len(calisma_saatleri)} çalışma saati kaydı ({aktif_kayit} aktif hafta içi slot) üretildi."
    )
    print(f"Çıktılar: {poliklinikler_csv}, {calisma_csv}, {db_yolu}")


if __name__ == "__main__":
    main()
