"""
MHRS Projesi - Modül 1 / Bonus 2
Kronik hastalık ve aciliyet katsayısı sütunlarının eklenmesi.

Çekirdek 1 ve Çekirdek 2 çıktılarını (hastalar.csv, sikayetler.csv, mhrs_modul1.db)
bağımsız ve idempotent (tekrar çalıştırılabilir) şekilde zenginleştirir.
Yalnızca Python standart kütüphanesi kullanır.
"""

import argparse
import csv
import os
import random
import sqlite3

KRONIK_AGIRLIKLAR = {
    "Koroner Arter Hastalığı": 0.60,
    "Kronik Böbrek Hastalığı": 0.55,
    "KOAH": 0.50,
    "Tip 2 Diyabet": 0.35,
    "Hipertansiyon": 0.30,
    "Astım": 0.25,
    "Hipotiroidi": 0.15,
    "Migren": 0.10,
}

GENC_SECIM_AGIRLIKLARI = {
    "Migren": 3.0,
    "Astım": 2.8,
    "Hipotiroidi": 2.2,
    "Hipertansiyon": 0.6,
    "Tip 2 Diyabet": 0.5,
    "KOAH": 0.2,
    "Kronik Böbrek Hastalığı": 0.2,
    "Koroner Arter Hastalığı": 0.1,
}

ORTA_SECIM_AGIRLIKLARI = {
    "Hipertansiyon": 2.5,
    "Tip 2 Diyabet": 2.2,
    "Migren": 1.8,
    "Astım": 1.5,
    "Hipotiroidi": 1.5,
    "Koroner Arter Hastalığı": 1.0,
    "KOAH": 0.8,
    "Kronik Böbrek Hastalığı": 0.7,
}

YASLI_SECIM_AGIRLIKLARI = {
    "Hipertansiyon": 3.5,
    "Tip 2 Diyabet": 2.8,
    "Koroner Arter Hastalığı": 2.4,
    "KOAH": 1.8,
    "Kronik Böbrek Hastalığı": 1.6,
    "Astım": 0.9,
    "Hipotiroidi": 0.9,
    "Migren": 0.5,
}

HASTA_YENI_SUTUNLAR = [
    ("kronik_hastalik", "TEXT", "'Yok'"),
    ("kronik_hastalik_sayisi", "INTEGER", "0"),
    ("aciliyet_katsayisi", "REAL", "1.0"),
]


def _agirlikli_benzersiz_sec(havuz, adet, rng):
    """Tekrarsız ağırlıklı örnekleme (Python 3.8+ uyumlu)."""
    secilenler = []
    adaylar = list(havuz.keys())
    agirliklar = list(havuz.values())
    for _ in range(min(adet, len(adaylar))):
        secim = rng.choices(adaylar, weights=agirliklar, k=1)[0]
        idx = adaylar.index(secim)
        secilenler.append(secim)
        adaylar.pop(idx)
        agirliklar.pop(idx)
    return secilenler


def _hasta_kronik_hesapla(yas: int, rng: random.Random):
    if yas < 35:
        adet = rng.choices([0, 1], weights=[0.82, 0.18], k=1)[0]
        havuz = GENC_SECIM_AGIRLIKLARI
    elif yas < 55:
        adet = rng.choices([0, 1, 2], weights=[0.60, 0.32, 0.08], k=1)[0]
        havuz = ORTA_SECIM_AGIRLIKLARI
    else:
        adet = rng.choices([0, 1, 2], weights=[0.28, 0.44, 0.28], k=1)[0]
        havuz = YASLI_SECIM_AGIRLIKLARI

    if adet == 0:
        hastaliklar = []
        kronik_metin = "Yok"
    else:
        hastaliklar = _agirlikli_benzersiz_sec(havuz, adet, rng)
        kronik_metin = "; ".join(hastaliklar)

    if yas >= 75:
        yas_katkisi = 0.55
    elif yas >= 65:
        yas_katkisi = 0.35
    elif yas >= 55:
        yas_katkisi = 0.15
    else:
        yas_katkisi = 0.0

    hastalik_katkisi = sum(KRONIK_AGIRLIKLAR[h] for h in hastaliklar)
    katsayi = round(min(3.0, 1.0 + yas_katkisi + hastalik_katkisi), 2)
    return kronik_metin, len(hastaliklar), katsayi


def _csv_oku(yol):
    with open(yol, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def _csv_yaz(yol, alanlar, satirlar):
    with open(yol, mode="w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=alanlar)
        writer.writeheader()
        if satirlar:
            writer.writerows(satirlar)


def zenginlestir(cikti_dizini=".", db_yolu=None, seed=42):
    rng = random.Random(seed)
    hastalar_csv = os.path.join(cikti_dizini, "hastalar.csv")
    if not os.path.exists(hastalar_csv):
        raise SystemExit(f"'{hastalar_csv}' bulunamadı; önce Çekirdek 1 çalıştırılmalı.")

    h_alanlar, h_satirlar = _csv_oku(hastalar_csv)
    yeni_isimler = [ad for ad, _, _ in HASTA_YENI_SUTUNLAR]
    guncel_h_alanlar = [c for c in h_alanlar if c not in yeni_isimler] + yeni_isimler

    hasta_katsayi = {}
    hasta_guncellemeler = []
    for satir in h_satirlar:
        hid = satir["hasta_id"]
        yas = int(float(satir["yas"]))
        kronik_metin, sayi, katsayi = _hasta_kronik_hesapla(yas, rng)
        satir["kronik_hastalik"] = kronik_metin
        satir["kronik_hastalik_sayisi"] = str(sayi)
        satir["aciliyet_katsayisi"] = f"{katsayi:.2f}"
        hasta_katsayi[hid] = katsayi
        hasta_guncellemeler.append((kronik_metin, sayi, katsayi, hid))

    _csv_yaz(hastalar_csv, guncel_h_alanlar, h_satirlar)

    sikayetler_csv = os.path.join(cikti_dizini, "sikayetler.csv")
    sikayet_guncellemeler = []
    if os.path.exists(sikayetler_csv):
        s_alanlar, s_satirlar = _csv_oku(sikayetler_csv)
        guncel_s_alanlar = [c for c in s_alanlar if c != "etkin_aciliyet_skoru"] + [
            "etkin_aciliyet_skoru"
        ]
        for satir in s_satirlar:
            seviye = int(float(satir["aciliyet_seviyesi"]))
            katsayi = hasta_katsayi.get(satir["hasta_id"], 1.0)
            skor = round(seviye * katsayi, 2)
            satir["etkin_aciliyet_skoru"] = f"{skor:.2f}"
            sikayet_guncellemeler.append((skor, satir["sikayet_id"]))
        _csv_yaz(sikayetler_csv, guncel_s_alanlar, s_satirlar)

    if db_yolu is None:
        db_yolu = os.path.join(cikti_dizini, "mhrs_modul1.db")

    if os.path.exists(db_yolu):
        con = sqlite3.connect(db_yolu)
        con.execute("PRAGMA foreign_keys = ON")
        cur = con.cursor()

        mevcut_h_sutunlar = {r[1] for r in cur.execute("PRAGMA table_info(hastalar)").fetchall()}
        if mevcut_h_sutunlar:
            for col_ad, col_tip, default_val in HASTA_YENI_SUTUNLAR:
                if col_ad not in mevcut_h_sutunlar:
                    cur.execute(
                        f"ALTER TABLE hastalar ADD COLUMN {col_ad} {col_tip} DEFAULT {default_val}"
                    )
            cur.executemany(
                """
                UPDATE hastalar
                SET kronik_hastalik = ?,
                    kronik_hastalik_sayisi = ?,
                    aciliyet_katsayisi = ?
                WHERE hasta_id = ?
                """,
                hasta_guncellemeler,
            )

        mevcut_s_sutunlar = {r[1] for r in cur.execute("PRAGMA table_info(sikayetler)").fetchall()}
        if mevcut_s_sutunlar and sikayet_guncellemeler:
            if "etkin_aciliyet_skoru" not in mevcut_s_sutunlar:
                cur.execute(
                    "ALTER TABLE sikayetler ADD COLUMN etkin_aciliyet_skoru REAL DEFAULT 1.0"
                )
            cur.executemany(
                "UPDATE sikayetler SET etkin_aciliyet_skoru = ? WHERE sikayet_id = ?",
                sikayet_guncellemeler,
            )

        con.commit()
        con.close()

    kronikli_sayisi = sum(1 for _, s, _, _ in hasta_guncellemeler if s > 0)
    ort_katsayi = sum(k for _, _, k, _ in hasta_guncellemeler) / max(len(hasta_guncellemeler), 1)
    print(
        f"Bonus 2 tamamlandı: {len(hasta_guncellemeler)} hasta güncellendi "
        f"(kronik hastalıklı={kronikli_sayisi}, ort. aciliyet katsayısı={ort_katsayi:.2f})."
    )
    if sikayet_guncellemeler:
        print(f"Şikayetler güncellendi: {len(sikayet_guncellemeler)} kayıt için etkin_aciliyet_skoru eklendi.")


def main():
    ap = argparse.ArgumentParser(
        description="MHRS Modül 1 / Bonus 2 - Kronik hastalık ve aciliyet katsayısı"
    )
    ap.add_argument("--cikti", default=".", help="CSV ve veritabanı klasörü")
    ap.add_argument("--db", default="mhrs_modul1.db", help="SQLite veritabanı dosya adı veya yolu")
    ap.add_argument("--seed", type=int, default=42, help="Rastgelelik tohumu")
    args = ap.parse_args()

    db_yolu = (
        args.db
        if os.path.isabs(args.db) or os.path.dirname(args.db)
        else os.path.join(args.cikti, args.db)
    )
    zenginlestir(cikti_dizini=args.cikti, db_yolu=db_yolu, seed=args.seed)


if __name__ == "__main__":
    main()
