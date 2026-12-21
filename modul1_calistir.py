"""
MHRS Projesi - Modül 1 Birleşik Çalıştırıcı
Çekirdek 1, 2, 3 ile Bonus 1 (QA), Bonus 2 (Kronik Hastalık) ve Bonus 3 (Özet Rapor)
betiklerini uyumlu şekilde sırayla çalıştırır.
"""

import argparse
import os
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser(
        description="MHRS Modül 1 - Çekirdek 1-3 ve Bonus 1-3 birleşik çalıştırıcı"
    )
    ap.add_argument("--hasta-sayisi", type=int, default=1000, help="Üretilecek hasta sayısı (varsayılan: 1000)")
    ap.add_argument("--randevu-sayisi", type=int, default=2000, help="Üretilecek randevu sayısı (varsayılan: 2000)")
    ap.add_argument("--sikayet-sayisi", type=int, default=3000, help="Üretilecek şikayet sayısı (varsayılan: 3000)")
    ap.add_argument("--seed", type=int, default=42, help="Rastgelelik tohumu (varsayılan: 42)")
    ap.add_argument("--referans-tarih", help="Tam tekrarlanabilirlik için sabit referans tarih (YYYY-MM-DD)")
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü (varsayılan: .)")
    ap.add_argument("--qa-atla", action="store_true", help="Otomatik QA veri kalitesi kontrolünü atla")
    ap.add_argument("--bonus-atla", action="store_true", help="Bonus 2 ve Bonus 3 adımlarını atla")
    args = ap.parse_args()

    kok_dizin = os.path.dirname(os.path.abspath(__file__))
    c1_betik = os.path.join(kok_dizin, "modul1_cekirdek1.py")
    c2_betik = os.path.join(kok_dizin, "modul1_cekirdek2.py")
    c3_betik = os.path.join(kok_dizin, "modul1_cekirdek3.py")
    b2_betik = os.path.join(kok_dizin, "modul1_bonus2_kronik.py")
    b1_betik = os.path.join(kok_dizin, "modul1_bonus1_qa.py")
    b3_betik = os.path.join(kok_dizin, "modul1_bonus3_rapor.py")

    cikti_dizini = os.path.abspath(args.cikti)
    os.makedirs(cikti_dizini, exist_ok=True)
    hastalar_csv = os.path.join(cikti_dizini, "hastalar.csv")
    randevular_csv = os.path.join(cikti_dizini, "randevular.csv")
    db_yolu = os.path.join(cikti_dizini, "mhrs_modul1.db")

    ref_args = ["--referans-tarih", args.referans_tarih] if args.referans_tarih else []

    adimlar = [
        (
            "Çekirdek 1 çalıştırılıyor",
            [
                sys.executable,
                c1_betik,
                "--hasta-sayisi", str(args.hasta_sayisi),
                "--randevu-sayisi", str(args.randevu_sayisi),
                "--seed", str(args.seed),
                "--cikti", cikti_dizini,
                "--db", db_yolu,
                *ref_args,
            ],
        ),
        (
            "Çekirdek 2 çalıştırılıyor",
            [
                sys.executable,
                c2_betik,
                "--hastalar", hastalar_csv,
                "--randevular", randevular_csv,
                "--sikayet-sayisi", str(args.sikayet_sayisi),
                "--seed", str(args.seed),
                "--cikti", cikti_dizini,
                "--db", db_yolu,
                *ref_args,
            ],
        ),
    ]

    if os.path.exists(c3_betik):
        adimlar.append(
            (
                "Çekirdek 3 çalıştırılıyor",
                [
                    sys.executable,
                    c3_betik,
                    "--cikti", cikti_dizini,
                    "--db", db_yolu,
                ],
            )
        )

    if not args.bonus_atla and os.path.exists(b2_betik):
        adimlar.append(
            (
                "Bonus 2 (Kronik Hastalık & Aciliyet Katsayısı) çalıştırılıyor",
                [
                    sys.executable,
                    b2_betik,
                    "--cikti", cikti_dizini,
                    "--db", db_yolu,
                    "--seed", str(args.seed),
                ],
            )
        )

    if not args.qa_atla and os.path.exists(b1_betik):
        adimlar.append(
            (
                "Bonus 1 (Veri Temizleme & Kalite QA) çalıştırılıyor",
                [
                    sys.executable,
                    b1_betik,
                    "--cikti", cikti_dizini,
                    "--db", db_yolu,
                    *ref_args,
                ],
            )
        )

    if not args.bonus_atla and os.path.exists(b3_betik):
        adimlar.append(
            (
                "Bonus 3 (Özet İstatistik Raporlama) çalıştırılıyor",
                [
                    sys.executable,
                    b3_betik,
                    "--cikti", cikti_dizini,
                    "--db", db_yolu,
                ],
            )
        )

    toplam = len(adimlar)
    for idx, (baslik, komut) in enumerate(adimlar, start=1):
        print(f"\n=== [{idx}/{toplam}] {baslik} ===")
        subprocess.run(komut, check=True)

    print(f"\nTamamlandı! Tüm Modül 1 çıktıları hazır: {cikti_dizini}")


if __name__ == "__main__":
    main()
