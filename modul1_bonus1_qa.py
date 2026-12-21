"""
MHRS Projesi - Modül 1 / Bonus 1
Üretilen verilerde eksik/hatalı kayıt kontrolü (Veri Temizleme QA).

Çekirdek 1, 2, 3 ve Bonus 2 çıktılarının KVKK, şema, normalizasyon,
eksik/tekrarlayan kayıt ve istatistiksel tutarlılık kurallarını denetler.
--temizle parametresi ile CSV'lerdeki boşluk, eksik zorunlu alan ve
tekrarlayan birincil anahtar kayıtlarını temizler.
"""

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

from modul1_cekirdek2 import ACIL_SURELER, SURELER, SURESIZ_BELIRTILER, tr_kucuk
from modul1_sabitler import DOKTORLAR, ILLER, POLIKLINIK_LISTESI

CSV_KURALLAR = {
    "hastalar.csv": (
        "hasta_id",
        ["hasta_id", "yas", "cinsiyet", "sehir", "tercih_zaman"],
    ),
    "doktorlar.csv": (
        "doktor_id",
        ["doktor_id", "doktor_adi", "poliklinik", "calisma_gunleri", "baslangic_saati", "bitis_saati"],
    ),
    "randevular.csv": (
        "randevu_id",
        [
            "randevu_id", "hasta_id", "doktor_id", "poliklinik", "doktor",
            "randevu_tarihi", "saat", "zaman_dilimi", "durum", "onay_durumu",
        ],
    ),
    "sikayetler.csv": (
        "sikayet_id",
        [
            "sikayet_id", "hasta_id", "tarih_saat", "kanal", "sikayet_metni",
            "hedef_poliklinik", "aciliyet_seviyesi", "aciliyet_etiketi",
        ],
    ),
    "hasta_noshow_gecmisi.csv": (
        "hasta_id",
        [
            "hasta_id", "yas", "cinsiyet", "toplam_randevu_24ay", "gelinen_randevu",
            "zamaninda_iptal", "no_show_sayisi", "son_12_ay_no_show",
            "no_show_orani", "no_show_risk_sinifi",
        ],
    ),
    "poliklinikler.csv": (
        "poliklinik_id",
        [
            "poliklinik_id", "poliklinik", "blok_kat", "calisma_gunleri",
            "hafta_sonu_acik_mi", "sabah_baslangic", "sabah_bitis", "ogle_arasi",
            "ogleden_sonra_baslangic", "ogleden_sonra_bitis", "gunluk_slot_sayisi",
            "doktor_sayisi", "aktif_mi",
        ],
    ),
    "doktor_calisma_saatleri.csv": (
        "calisma_id",
        [
            "calisma_id", "poliklinik_id", "poliklinik", "doktor", "gun_no",
            "gun_adi", "vardiya_turu", "zaman_dilimi", "saat", "slot_suresi_dk", "aktif_mi",
        ],
    ),
}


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


def csv_temizle(cikti_dizini="."):
    """CSV dosyalarındaki boşlukları düzeltir, eksik/tekrarlayan PK satırlarını temizler."""
    ozet = {}
    for dosya_adi, (pk_alan, zorunlu_alanlar) in CSV_KURALLAR.items():
        yol = os.path.join(cikti_dizini, dosya_adi)
        if not os.path.exists(yol):
            continue

        alanlar, satirlar = _csv_oku(yol)
        mevcut_zorunlu = [k for k in zorunlu_alanlar if k in alanlar]

        gorulen_pk = set()
        temiz_satirlar = []
        duzeltilen_bosluk = 0
        silinen_eksik = 0
        silinen_tekrar = 0

        for satir in satirlar:
            temiz_satir = {}
            for k in alanlar:
                val = satir.get(k)
                yeni_val = "" if val is None else val.strip()
                if val is not None and yeni_val != val:
                    duzeltilen_bosluk += 1
                temiz_satir[k] = yeni_val

            pk_val = temiz_satir.get(pk_alan, "")
            if not pk_val or any(temiz_satir.get(z, "") == "" for z in mevcut_zorunlu):
                silinen_eksik += 1
                continue

            if pk_val in gorulen_pk:
                silinen_tekrar += 1
                continue
            gorulen_pk.add(pk_val)
            temiz_satirlar.append(temiz_satir)

        if duzeltilen_bosluk or silinen_eksik or silinen_tekrar:
            _csv_yaz(yol, alanlar, temiz_satirlar)

        ozet[dosya_adi] = {
            "duzeltilen_bosluk": duzeltilen_bosluk,
            "silinen_eksik": silinen_eksik,
            "silinen_tekrar": silinen_tekrar,
        }
    return ozet


def denetle(cikti_dizini=".", db_yolu=None, referans_dt=None):
    if db_yolu is None:
        db_yolu = os.path.join(cikti_dizini, "mhrs_modul1.db")
    simdi = referans_dt or datetime.now()
    ref_iso = simdi.date().isoformat()

    sonuclar = []

    def ekle(ad, kosul, detay=""):
        sonuclar.append((ad, bool(kosul), detay))

    con = sqlite3.connect(db_yolu)
    con.execute("PRAGMA foreign_keys = ON")

    mevcut_tablolar = {
        r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }

    # 1. Foreign Key bütünlüğü
    fk_hatalari = con.execute("PRAGMA foreign_key_check").fetchall()
    ekle("1. Foreign Key Bütünlüğü", fk_hatalari == [], f"Hata sayısı={len(fk_hatalari)}")

    # 2. CSV <-> SQLite satır sayısı eşleşmesi
    aday_tablolar = [
        "hastalar",
        "doktorlar",
        "randevular",
        "sikayetler",
        "hasta_noshow_gecmisi",
        "poliklinikler",
        "doktor_calisma_saatleri",
    ]
    aktif_tablolar = [t for t in aday_tablolar if t in mevcut_tablolar]
    sayim_detay = []
    sayim_ok = len(aktif_tablolar) >= 5
    for t in aktif_tablolar:
        db_n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        csv_yol = os.path.join(cikti_dizini, f"{t}.csv")
        if not os.path.exists(csv_yol):
            sayim_ok = False
            sayim_detay.append(f"{t}={db_n}/YOK")
            continue
        _, csv_satirlar = _csv_oku(csv_yol)
        csv_n = len(csv_satirlar)
        if db_n != csv_n or db_n == 0:
            sayim_ok = False
        sayim_detay.append(f"{t}={db_n}/{csv_n}")
    ekle("2. CSV <-> SQLite Satır Eşleşmesi", sayim_ok, ", ".join(sayim_detay))

    # 3. Eksik / Boş Değer ve Tekrarlayan PK Kontrolü
    eksik_toplam = 0
    tekrar_toplam = 0
    incelenen_csv = 0
    for dosya_adi, (pk_alan, zorunlu_alanlar) in CSV_KURALLAR.items():
        yol = os.path.join(cikti_dizini, dosya_adi)
        if not os.path.exists(yol):
            continue
        incelenen_csv += 1
        alanlar, satirlar = _csv_oku(yol)
        mevcut_zorunlu = [k for k in zorunlu_alanlar if k in alanlar]
        gorulen = set()
        for satir in satirlar:
            pk_val = (satir.get(pk_alan) or "").strip()
            if not pk_val:
                eksik_toplam += 1
            elif pk_val in gorulen:
                tekrar_toplam += 1
            else:
                gorulen.add(pk_val)

            for z in mevcut_zorunlu:
                val = satir.get(z)
                if val is None or val.strip() == "":
                    eksik_toplam += 1

            if dosya_adi == "hasta_noshow_gecmisi.csv":
                ns_sayi = int(float(satir.get("no_show_sayisi") or 0))
                son_t = (satir.get("son_no_show_tarihi") or "").strip()
                if ns_sayi > 0 and son_t == "":
                    eksik_toplam += 1
                if ns_sayi == 0 and son_t != "":
                    eksik_toplam += 1

    ekle(
        "3. Eksik Değer & Tekrarlayan PK Kontrolü",
        incelenen_csv >= 5 and eksik_toplam == 0 and tekrar_toplam == 0,
        f"dosya={incelenen_csv}, eksik={eksik_toplam}, tekrarlayan_pk={tekrar_toplam}",
    )

    # 4. KVKK PII kontrolü
    h_kolonlar = {r[1] for r in con.execute("PRAGMA table_info(hastalar)").fetchall()}
    yasakli = {"ad_soyad", "telefon", "tc_kimlik", "email"} & h_kolonlar
    ekle("4. KVKK PII Temizliği", len(yasakli) == 0, f"Yasaklı sütunlar={sorted(yasakli)}")

    # 5. Poliklinik ve doktor normalizasyonu
    dok_tablo = {
        r[0]: (r[1], r[2])
        for r in con.execute("SELECT doktor_id, doktor_adi, poliklinik FROM doktorlar").fetchall()
    }
    dok_uyum = len(dok_tablo) == len(DOKTORLAR)
    for did, dok_adi, pol in con.execute(
        "SELECT doktor_id, doktor, poliklinik FROM randevular"
    ).fetchall():
        if dok_tablo.get(did) != (dok_adi, pol):
            dok_uyum = False
            break
    r_pols = {r[0] for r in con.execute("SELECT DISTINCT poliklinik FROM randevular").fetchall()}
    s_pols = {r[0] for r in con.execute("SELECT DISTINCT hedef_poliklinik FROM sikayetler").fetchall()}
    pol_uyum = r_pols == set(POLIKLINIK_LISTESI) and r_pols == (s_pols - {"Acil Servis"})
    ekle(
        "5. Poliklinik & Doktor Normalizasyonu",
        dok_uyum and pol_uyum,
        f"Doktor={len(dok_tablo)}/24, Poliklinik={len(r_pols)}/12",
    )

    # 6. Çekirdek 3 Çalışma Saatleri Uyumu
    if "poliklinikler" in mevcut_tablolar and "doktor_calisma_saatleri" in mevcut_tablolar:
        p_n = con.execute("SELECT COUNT(*) FROM poliklinikler").fetchone()[0]
        cs_aktif = con.execute(
            "SELECT COUNT(*) FROM doktor_calisma_saatleri WHERE aktif_mi = 1"
        ).fetchone()[0]
        cs_pasif = con.execute(
            "SELECT COUNT(*) FROM doktor_calisma_saatleri WHERE aktif_mi = 0"
        ).fetchone()[0]

        cs_kolonlar = {
            r[1] for r in con.execute("PRAGMA table_info(doktor_calisma_saatleri)").fetchall()
        }
        if "doktor_id" in cs_kolonlar:
            cs_dok_uyum = True
            for did, dok_adi, pol in con.execute(
                "SELECT DISTINCT doktor_id, doktor, poliklinik FROM doktor_calisma_saatleri"
            ).fetchall():
                if dok_tablo.get(did) != (dok_adi, pol):
                    cs_dok_uyum = False
                    break
            aktif_slotlar = {
                (r[0], r[1], r[2])
                for r in con.execute(
                    "SELECT doktor_id, gun_no, saat FROM doktor_calisma_saatleri WHERE aktif_mi = 1"
                ).fetchall()
            }
            eslesmeyen_randevu = 0
            for did, tarih, saat in con.execute(
                "SELECT doktor_id, randevu_tarihi, saat FROM randevular"
            ).fetchall():
                gun_no = datetime.strptime(tarih, "%Y-%m-%d").weekday() + 1
                if (did, gun_no, saat) not in aktif_slotlar:
                    eslesmeyen_randevu += 1
        else:
            cs_dok_uyum = False
            eslesmeyen_randevu = -1

        c3_ok = (
            p_n == 12
            and cs_aktif == 960
            and cs_pasif == 384
            and cs_dok_uyum
            and eslesmeyen_randevu == 0
        )
        ekle(
            "6. Çekirdek 3 Çalışma Saatleri Uyumu",
            c3_ok,
            f"poliklinik={p_n}/12, aktif={cs_aktif}, pasif={cs_pasif}, eslesmeyen_randevu={eslesmeyen_randevu}",
        )

    # 7. Randevu bütünlüğü (hafta içi, slot çakışması, tarih-durum uyumu)
    randevular = con.execute(
        "SELECT randevu_id, hasta_id, doktor_id, randevu_tarihi, saat, durum FROM randevular"
    ).fetchall()
    doktor_slots = set()
    hasta_slots = set()
    hafta_sonu = 0
    cakisma = 0
    tarih_durum_hata = 0
    for _, hid, did, tarih, saat, durum in randevular:
        dt = datetime.strptime(f"{tarih} {saat}", "%Y-%m-%d %H:%M")
        if dt.weekday() >= 5:
            hafta_sonu += 1
        if dt < simdi and durum in ("Beklemede", "Onaylandı"):
            tarih_durum_hata += 1
        if dt >= simdi and durum in ("Tamamlandı", "Gelmedi"):
            tarih_durum_hata += 1
        if durum != "İptal Edildi":
            if (did, tarih, saat) in doktor_slots or (hid, tarih, saat) in hasta_slots:
                cakisma += 1
            doktor_slots.add((did, tarih, saat))
            hasta_slots.add((hid, tarih, saat))
    ekle(
        "7. Randevu Takvim & Slot Bütünlüğü",
        hafta_sonu == 0 and cakisma == 0 and tarih_durum_hata == 0,
        f"hafta_sonu={hafta_sonu}, cakisma={cakisma}, tarih_durum_hata={tarih_durum_hata}",
    )

    # 8. Klinik ve demografik kurallar
    erkek_kadin_dogum = con.execute(
        """
        SELECT COUNT(*) FROM randevular r JOIN hastalar h ON r.hasta_id = h.hasta_id
        WHERE r.poliklinik = 'Kadın Hastalıkları ve Doğum' AND h.cinsiyet = 'E'
        """
    ).fetchone()[0] + con.execute(
        """
        SELECT COUNT(*) FROM sikayetler s JOIN hastalar h ON s.hasta_id = h.hasta_id
        WHERE s.hedef_poliklinik = 'Kadın Hastalıkları ve Doğum' AND h.cinsiyet = 'E'
        """
    ).fetchone()[0]
    yas_uyumsuz = con.execute(
        """
        SELECT COUNT(*) FROM sikayetler s JOIN hastalar h ON s.hasta_id = h.hasta_id
        WHERE h.yas > 48 AND (LOWER(s.sikayet_metni) LIKE '%hamilelik%' OR LOWER(s.sikayet_metni) LIKE '%adet%')
        """
    ).fetchone()[0]
    tum_sureler = [tr_kucuk(s) for s in (SURELER + ACIL_SURELER)]
    suresiz_kucuk = [tr_kucuk(b) for b in SURESIZ_BELIRTILER]
    uyumsuz_sure = 0
    for (metin,) in con.execute("SELECT sikayet_metni FROM sikayetler").fetchall():
        m = tr_kucuk(metin)
        for b in suresiz_kucuk:
            for sr in tum_sureler:
                if f"{sr} {b}" in m:
                    uyumsuz_sure += 1
    ekle(
        "8. Klinik & Demografik Kurallar",
        erkek_kadin_dogum == 0 and yas_uyumsuz == 0 and uyumsuz_sure == 0,
        f"erkek_jinekoloji={erkek_kadin_dogum}, yas>48_hamilelik/adet={yas_uyumsuz}, uyumsuz_sure={uyumsuz_sure}",
    )

    # 9. Kronolojik ID sırası
    r_ids = con.execute("SELECT randevu_id, randevu_tarihi, saat FROM randevular ORDER BY randevu_id").fetchall()
    s_ids = con.execute("SELECT sikayet_id, tarih_saat FROM sikayetler ORDER BY sikayet_id").fetchall()
    r_kron = [r[0] for r in r_ids] == [f"R{i:06d}" for i in range(1, len(r_ids) + 1)] and [
        (r[1], r[2]) for r in r_ids
    ] == sorted((r[1], r[2]) for r in r_ids)
    s_kron = [s[0] for s in s_ids] == [f"S{i:06d}" for i in range(1, len(s_ids) + 1)] and [
        s[1] for s in s_ids
    ] == sorted(s[1] for s in s_ids)
    ekle("9. Kronolojik ID Sırası", r_kron and s_kron, f"randevu={r_kron}, sikayet={s_kron}")

    # 10. No-show aritmetiği ve randevular <-> hasta_noshow_gecmisi tutarlılığı
    aritmetik_hata = con.execute(
        """
        SELECT COUNT(*) FROM hasta_noshow_gecmisi
        WHERE gelinen_randevu + zamaninda_iptal + no_show_sayisi != toplam_randevu_24ay
           OR son_12_ay_no_show > no_show_sayisi
        """
    ).fetchone()[0]
    gozlem_hata = con.execute(
        """
        WITH r_ozet AS (
            SELECT
                hasta_id,
                SUM(CASE WHEN durum = 'Gelmedi' THEN 1 ELSE 0 END) AS r_gelmedi,
                SUM(CASE WHEN durum IN ('Tamamlandı', 'Gelmedi')
                           OR (durum = 'İptal Edildi' AND randevu_tarihi <= ?)
                    THEN 1 ELSE 0 END) AS r_gecmis_toplam
            FROM randevular
            GROUP BY hasta_id
        )
        SELECT COUNT(*)
        FROM r_ozet ro
        JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = ro.hasta_id
        WHERE ns.no_show_sayisi < ro.r_gelmedi
           OR ns.toplam_randevu_24ay < ro.r_gecmis_toplam
        """,
        (ref_iso,),
    ).fetchone()[0]

    risk_oranlari = dict(
        con.execute(
            """
            SELECT
                ns.no_show_risk_sinifi,
                1.0 * SUM(CASE WHEN r.durum = 'Gelmedi' THEN 1 ELSE 0 END) / COUNT(*) AS gelmedi_orani
            FROM randevular r
            JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = r.hasta_id
            WHERE r.durum IN ('Tamamlandı', 'Gelmedi')
            GROUP BY ns.no_show_risk_sinifi
            """
        ).fetchall()
    )
    yuksek_oran = risk_oranlari.get("Yüksek", 0.0)
    dusuk_oran = risk_oranlari.get("Düşük", 0.0)
    korelasyon_ok = yuksek_oran > dusuk_oran
    ekle(
        "10. No-Show Aritmetik & Randevu Korelasyonu",
        aritmetik_hata == 0 and gozlem_hata == 0 and korelasyon_ok,
        f"aritmetik={aritmetik_hata}, gozlem={gozlem_hata}, "
        f"Gelmedi(Yüksek={yuksek_oran:.1%} vs Düşük={dusuk_oran:.1%})",
    )

    # 11. Şehir geçerliliği ve büyükşehir payı
    sehirler = [r[0] for r in con.execute("SELECT sehir FROM hastalar").fetchall()]
    gecerli_il = set(sehirler).issubset(set(ILLER))
    buyuksehir_pay = sum(1 for s in sehirler if s in ("İstanbul", "Ankara", "İzmir")) / len(sehirler)
    ekle(
        "11. İl Geçerliliği & Nüfus Ağırlığı",
        gecerli_il and buyuksehir_pay > 0.20,
        f"farklı_il={len(set(sehirler))}/81, İst+Ank+İzm=%{100 * buyuksehir_pay:.1f}",
    )

    # 12. Bonus 2 tutarlılığı (mevcutsa)
    if {"kronik_hastalik", "kronik_hastalik_sayisi", "aciliyet_katsayisi"}.issubset(h_kolonlar):
        b2_hata = con.execute(
            """
            SELECT COUNT(*) FROM hastalar
            WHERE kronik_hastalik IS NULL OR TRIM(kronik_hastalik) = ''
               OR aciliyet_katsayisi IS NULL
               OR aciliyet_katsayisi < 1.0 OR aciliyet_katsayisi > 3.0
               OR (kronik_hastalik_sayisi = 0 AND kronik_hastalik != 'Yok')
               OR (kronik_hastalik_sayisi > 0 AND kronik_hastalik = 'Yok')
            """
        ).fetchone()[0]
        ort_yasli = con.execute(
            "SELECT AVG(aciliyet_katsayisi) FROM hastalar WHERE yas >= 55"
        ).fetchone()[0] or 0.0
        ort_genc = con.execute(
            "SELECT AVG(aciliyet_katsayisi) FROM hastalar WHERE yas < 35"
        ).fetchone()[0] or 0.0

        s_kolonlar = {r[1] for r in con.execute("PRAGMA table_info(sikayetler)").fetchall()}
        skor_hata = 0
        if "etkin_aciliyet_skoru" in s_kolonlar:
            skor_hata = con.execute(
                """
                SELECT COUNT(*) FROM sikayetler
                WHERE etkin_aciliyet_skoru IS NULL
                   OR etkin_aciliyet_skoru < 1.0 OR etkin_aciliyet_skoru > 9.0
                """
            ).fetchone()[0]

        ekle(
            "12. Bonus 2 Kronik Hastalık & Aciliyet Katsayısı",
            b2_hata == 0 and skor_hata == 0 and ort_yasli > ort_genc,
            f"hata={b2_hata}, skor_hata={skor_hata}, ort(yas>=55={ort_yasli:.2f} > yas<35={ort_genc:.2f})",
        )

    con.close()
    return sonuclar


def main():
    ap = argparse.ArgumentParser(
        description="MHRS Modül 1 / Bonus 1 - Veri Temizleme & Kalite Denetimi (QA)"
    )
    ap.add_argument("--cikti", default=".", help="CSV ve veritabanı klasörü")
    ap.add_argument("--db", default="mhrs_modul1.db", help="SQLite veritabanı adı veya yolu")
    ap.add_argument("--referans-tarih", help="Sabit referans tarih (YYYY-MM-DD)")
    ap.add_argument(
        "--temizle",
        action="store_true",
        help="Denetim öncesi CSV dosyalarındaki boşluk, eksik ve tekrarlayan PK kayıtlarını temizle",
    )
    args = ap.parse_args()

    if args.temizle:
        temizlik = csv_temizle(args.cikti)
        for dosya, ist in temizlik.items():
            if any(ist.values()):
                print(
                    f"[TEMİZLİK] {dosya}: boşluk={ist['duzeltilen_bosluk']}, "
                    f"eksik_silinen={ist['silinen_eksik']}, tekrar_silinen={ist['silinen_tekrar']}"
                )

    db_yolu = (
        args.db
        if os.path.isabs(args.db) or os.path.dirname(args.db)
        else os.path.join(args.cikti, args.db)
    )
    referans_dt = (
        datetime.strptime(args.referans_tarih, "%Y-%m-%d").replace(hour=12, minute=0)
        if args.referans_tarih
        else None
    )

    sonuclar = denetle(cikti_dizini=args.cikti, db_yolu=db_yolu, referans_dt=referans_dt)
    hepsi_ok = True
    for ad, ok, detay in sonuclar:
        etiket = "GEÇTİ" if ok else "HATA"
        if not ok:
            hepsi_ok = False
        print(f"[{etiket}] {ad}: {detay}")

    sys.exit(0 if hepsi_ok else 1)


if __name__ == "__main__":
    main()
