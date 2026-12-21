"""
MHRS Projesi - Modül 1 / Bonus 3
Veri seti özet istatistiklerini çıkaran raporlama betiği.

mhrs_modul1.db içindeki tüm tabloları analiz eder; konsola özet basar,
Markdown (modul1_ozet_raporu.md) ve JSON (modul1_ozet_istatistikler.json) çıktısı üretir.
Yalnızca Python standart kütüphanesi kullanır.
"""

import argparse
import json
import os
import sqlite3
import statistics
from collections import Counter


def _yas_grubu(yas: int) -> str:
    if yas < 30:
        return "18-29"
    if yas < 45:
        return "30-44"
    if yas < 65:
        return "45-64"
    return "65+"


def istatistikleri_hesapla(db_yolu: str) -> dict:
    con = sqlite3.connect(db_yolu)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    tablolar = sorted(
        r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    )
    tablo_sayilari = {
        t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in tablolar
    }

    # --- Hasta Demografisi & Bonus 2 ---
    h_sutunlar = {r[1] for r in cur.execute("PRAGMA table_info(hastalar)").fetchall()}
    hastalar = cur.execute("SELECT * FROM hastalar").fetchall()
    yaslar = [h["yas"] for h in hastalar]
    cinsiyet_dag = dict(Counter(h["cinsiyet"] for h in hastalar))
    tercih_dag = dict(Counter(h["tercih_zaman"] for h in hastalar))
    il_dag = Counter(h["sehir"] for h in hastalar).most_common(10)

    yas_grup_sayim = Counter(_yas_grubu(y) for y in yaslar)
    yas_gruplari = {
        g: yas_grup_sayim.get(g, 0) for g in ("18-29", "30-44", "45-64", "65+")
    }

    hasta_ozet = {
        "toplam_hasta": len(hastalar),
        "cinsiyet": cinsiyet_dag,
        "yas_istatistik": {
            "min": min(yaslar) if yaslar else 0,
            "ortalama": round(sum(yaslar) / len(yaslar), 2) if yaslar else 0.0,
            "medyan": round(statistics.median(yaslar), 2) if yaslar else 0.0,
            "maks": max(yaslar) if yaslar else 0,
        },
        "yas_gruplari": yas_gruplari,
        "en_yogun_10_il": [{"il": il, "hasta_sayisi": n} for il, n in il_dag],
        "tercih_zaman": tercih_dag,
    }

    bonus2_ozet = None
    if {"kronik_hastalik", "kronik_hastalik_sayisi", "aciliyet_katsayisi"}.issubset(h_sutunlar):
        hastalik_sayac = Counter()
        kronikli = 0
        grup_katsayilar = {g: [] for g in ("18-29", "30-44", "45-64", "65+")}
        for h in hastalar:
            grup_katsayilar[_yas_grubu(h["yas"])].append(float(h["aciliyet_katsayisi"]))
            if h["kronik_hastalik_sayisi"] > 0 and h["kronik_hastalik"] != "Yok":
                kronikli += 1
                for parca in str(h["kronik_hastalik"]).split("; "):
                    hastalik_sayac[parca] += 1
        bonus2_ozet = {
            "kronik_hastalikli_hasta": kronikli,
            "kronik_hastalik_orani_yuzde": round(100.0 * kronikli / max(len(hastalar), 1), 1),
            "hastalik_dagilimi": dict(hastalik_sayac.most_common()),
            "yas_grubu_ort_aciliyet_katsayisi": {
                g: round(sum(v) / len(v), 2) if v else 0.0
                for g, v in grup_katsayilar.items()
            },
        }

    # --- Randevu Özeti ---
    randevular = cur.execute("SELECT * FROM randevular").fetchall()
    r_durum = dict(Counter(r["durum"] for r in randevular))
    r_poliklinik = dict(Counter(r["poliklinik"] for r in randevular).most_common())
    r_zaman = dict(Counter(r["zaman_dilimi"] for r in randevular))
    doktor_sayisi = tablo_sayilari.get("doktorlar") or len({r["doktor"] for r in randevular}) or 1
    iptal_n = r_durum.get("İptal Edildi", 0)
    randevu_ozet = {
        "toplam_randevu": len(randevular),
        "durum_dagilimi": r_durum,
        "iptal_orani_yuzde": round(100.0 * iptal_n / max(len(randevular), 1), 1),
        "zaman_dilimi": r_zaman,
        "doktor_basina_ort_randevu": round(len(randevular) / doktor_sayisi, 1),
        "poliklinik_dagilimi": r_poliklinik,
    }

    # --- Şikayet & Triyaj Özeti ---
    sikayet_ozet = None
    if "sikayetler" in tablolar:
        s_sutunlar = {r[1] for r in cur.execute("PRAGMA table_info(sikayetler)").fetchall()}
        sikayetler = cur.execute("SELECT * FROM sikayetler").fetchall()
        sikayet_ozet = {
            "toplam_sikayet": len(sikayetler),
            "kanal_dagilimi": dict(Counter(s["kanal"] for s in sikayetler).most_common()),
            "aciliyet_dagilimi": dict(Counter(s["aciliyet_etiketi"] for s in sikayetler)),
            "poliklinik_dagilimi": dict(
                Counter(s["hedef_poliklinik"] for s in sikayetler).most_common()
            ),
        }
        if "etkin_aciliyet_skoru" in s_sutunlar and sikayetler:
            skorlar = [float(s["etkin_aciliyet_skoru"]) for s in sikayetler]
            sikayet_ozet["ort_etkin_aciliyet_skoru"] = round(sum(skorlar) / len(skorlar), 2)

    # --- No-Show Analizi ---
    noshow_ozet = None
    if "hasta_noshow_gecmisi" in tablolar:
        ns_satirlar = cur.execute("SELECT * FROM hasta_noshow_gecmisi").fetchall()
        toplam_r24 = sum(n["toplam_randevu_24ay"] for n in ns_satirlar)
        toplam_ns24 = sum(n["no_show_sayisi"] for n in ns_satirlar)

        yas_ns = {g: [0, 0] for g in ("18-29", "30-44", "45-64", "65+")}
        for n in ns_satirlar:
            g = _yas_grubu(n["yas"])
            yas_ns[g][0] += n["no_show_sayisi"]
            yas_ns[g][1] += n["toplam_randevu_24ay"]

        risk_gelmedi_rows = cur.execute(
            """
            SELECT
                ns.no_show_risk_sinifi AS risk,
                COUNT(*) AS toplam,
                SUM(CASE WHEN r.durum = 'Gelmedi' THEN 1 ELSE 0 END) AS gelmedi
            FROM randevular r
            JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = r.hasta_id
            WHERE r.durum IN ('Tamamlandı', 'Gelmedi')
            GROUP BY ns.no_show_risk_sinifi
            """
        ).fetchall()

        noshow_ozet = {
            "risk_sinifi_dagilimi": dict(Counter(n["no_show_risk_sinifi"] for n in ns_satirlar)),
            "genel_24ay_noshow_orani_yuzde": round(100.0 * toplam_ns24 / max(toplam_r24, 1), 1),
            "yas_grubu_noshow_orani_yuzde": {
                g: round(100.0 * v[0] / max(v[1], 1), 1) for g, v in yas_ns.items()
            },
            "risk_sinifi_gercek_gelmedi_orani_yuzde": {
                r["risk"]: round(100.0 * r["gelmedi"] / max(r["toplam"], 1), 1)
                for r in risk_gelmedi_rows
            },
        }

    # --- Çekirdek 3 Kapasite Özeti ---
    kapasite_ozet = None
    if "poliklinikler" in tablolar and "doktor_calisma_saatleri" in tablolar:
        aktif_slot = cur.execute(
            "SELECT COUNT(*) FROM doktor_calisma_saatleri WHERE aktif_mi = 1"
        ).fetchone()[0]
        pasif_slot = cur.execute(
            "SELECT COUNT(*) FROM doktor_calisma_saatleri WHERE aktif_mi = 0"
        ).fetchone()[0]
        kapasite_ozet = {
            "poliklinik_sayisi": tablo_sayilari["poliklinikler"],
            "aktif_hafta_ici_slot": aktif_slot,
            "pasif_hafta_sonu_slot": pasif_slot,
        }

    con.close()

    return {
        "tablo_satir_sayilari": tablo_sayilari,
        "hasta_demografisi": hasta_ozet,
        "bonus2_kronik_aciliyet": bonus2_ozet,
        "randevu_ozeti": randevu_ozet,
        "sikayet_triyaj_ozeti": sikayet_ozet,
        "noshow_analizi": noshow_ozet,
        "cekirdek3_kapasite": kapasite_ozet,
    }


def _md_tablo(basliklar, satirlar):
    cizgi = ["---"] * len(basliklar)
    alanlar = [
        "| " + " | ".join(basliklar) + " |",
        "| " + " | ".join(cizgi) + " |",
    ]
    for s in satirlar:
        alanlar.append("| " + " | ".join(str(x) for x in s) + " |")
    return "\n".join(alanlar)


def markdown_rapor_olustur(veri: dict) -> str:
    satirlar = ["# MHRS Modül 1 – Veri Seti Özet İstatistik Raporu\n"]

    satirlar.append("## 1. Tablo Satır Sayıları\n")
    satirlar.append(
        _md_tablo(
            ["Tablo", "Kayıt Sayısı"],
            [[t, n] for t, n in veri["tablo_satir_sayilari"].items()],
        )
    )

    h = veri["hasta_demografisi"]
    ys = h["yas_istatistik"]
    satirlar.append("\n## 2. Hasta Demografisi\n")
    satirlar.append(
        f"- **Toplam Hasta:** {h['toplam_hasta']} | **Cinsiyet:** {h['cinsiyet']} | "
        f"**Tercih:** {h['tercih_zaman']}\n"
        f"- **Yaş:** min={ys['min']}, ort={ys['ortalama']}, medyan={ys['medyan']}, maks={ys['maks']}\n"
    )
    satirlar.append(
        _md_tablo(
            ["Yaş Grubu", "Hasta Sayısı"],
            [[g, n] for g, n in h["yas_gruplari"].items()],
        )
    )
    satirlar.append("\n### En Yoğun 10 İl\n")
    satirlar.append(
        _md_tablo(
            ["İl", "Hasta Sayısı"],
            [[x["il"], x["hasta_sayisi"]] for x in h["en_yogun_10_il"]],
        )
    )

    b2 = veri["bonus2_kronik_aciliyet"]
    if b2:
        satirlar.append("\n## 3. Kronik Hastalık & Aciliyet Katsayısı (Bonus 2)\n")
        satirlar.append(
            f"- **Kronik Hastalığı Olan Hasta:** {b2['kronik_hastalikli_hasta']} "
            f"(%{b2['kronik_hastalik_orani_yuzde']})\n"
        )
        satirlar.append(
            _md_tablo(
                ["Kronik Hastalık", "Hasta Sayısı"],
                [[k, n] for k, n in b2["hastalik_dagilimi"].items()],
            )
        )
        satirlar.append("\n")
        satirlar.append(
            _md_tablo(
                ["Yaş Grubu", "Ort. Aciliyet Katsayısı"],
                [[g, v] for g, v in b2["yas_grubu_ort_aciliyet_katsayisi"].items()],
            )
        )

    r = veri["randevu_ozeti"]
    satirlar.append("\n## 4. Randevu Özeti\n")
    satirlar.append(
        f"- **Toplam Randevu:** {r['toplam_randevu']} | "
        f"**İptal Oranı:** %{r['iptal_orani_yuzde']} | "
        f"**Doktor Başına Ortalama:** {r['doktor_basina_ort_randevu']}\n"
        f"- **Zaman Dilimi:** {r['zaman_dilimi']}\n"
    )
    satirlar.append(
        _md_tablo(["Durum", "Adet"], [[d, n] for d, n in r["durum_dagilimi"].items()])
    )
    satirlar.append("\n### Poliklinik Bazlı Randevular\n")
    satirlar.append(
        _md_tablo(
            ["Poliklinik", "Randevu Sayısı"],
            [[p, n] for p, n in r["poliklinik_dagilimi"].items()],
        )
    )

    s = veri["sikayet_triyaj_ozeti"]
    if s:
        satirlar.append("\n## 5. Şikayet & Triyaj Özeti\n")
        ek_skor = (
            f" | **Ort. Etkin Aciliyet Skoru:** {s['ort_etkin_aciliyet_skoru']}"
            if "ort_etkin_aciliyet_skoru" in s
            else ""
        )
        satirlar.append(
            f"- **Toplam Şikayet:** {s['toplam_sikayet']}{ek_skor}\n"
            f"- **Aciliyet Dağılımı:** {s['aciliyet_dagilimi']}\n"
        )
        satirlar.append(
            _md_tablo(
                ["Kanal", "Şikayet Sayısı"],
                [[k, n] for k, n in s["kanal_dagilimi"].items()],
            )
        )

    ns = veri["noshow_analizi"]
    if ns:
        satirlar.append("\n## 6. No-Show Analizi\n")
        satirlar.append(
            f"- **Genel 24 Aylık No-Show Oranı:** %{ns['genel_24ay_noshow_orani_yuzde']}\n"
            f"- **Risk Sınıfı Dağılımı:** {ns['risk_sinifi_dagilimi']}\n"
        )
        satirlar.append(
            _md_tablo(
                ["Yaş Grubu", "24 Aylık No-Show Oranı (%)"],
                [[g, v] for g, v in ns["yas_grubu_noshow_orani_yuzde"].items()],
            )
        )
        satirlar.append("\n")
        satirlar.append(
            _md_tablo(
                ["Risk Sınıfı", "Randevulardaki Gerçek 'Gelmedi' Oranı (%)"],
                [
                    [rk, v]
                    for rk, v in ns["risk_sinifi_gercek_gelmedi_orani_yuzde"].items()
                ],
            )
        )

    k = veri["cekirdek3_kapasite"]
    if k:
        satirlar.append("\n## 7. Poliklinik & Çalışma Saati Kapasitesi (Çekirdek 3)\n")
        satirlar.append(
            f"- **Poliklinik Sayısı:** {k['poliklinik_sayisi']} | "
            f"**Aktif Hafta İçi Slot:** {k['aktif_hafta_ici_slot']} | "
            f"**Pasif Hafta Sonu Slot:** {k['pasif_hafta_sonu_slot']}\n"
        )

    satirlar.append("")
    return "\n".join(satirlar)


def _yol_coz(cikti_dizini, hedef):
    return (
        hedef
        if os.path.isabs(hedef) or os.path.dirname(hedef)
        else os.path.join(cikti_dizini, hedef)
    )


def main():
    ap = argparse.ArgumentParser(
        description="MHRS Modül 1 / Bonus 3 - Veri seti özet istatistik raporlayıcı"
    )
    ap.add_argument("--cikti", default=".", help="Çıktı klasörü")
    ap.add_argument("--db", default="mhrs_modul1.db", help="SQLite veritabanı adı veya yolu")
    ap.add_argument("--rapor-md", default="modul1_ozet_raporu.md", help="Markdown rapor dosyası")
    ap.add_argument(
        "--rapor-json", default="modul1_ozet_istatistikler.json", help="JSON istatistik dosyası"
    )
    args = ap.parse_args()

    os.makedirs(args.cikti, exist_ok=True)
    db_yolu = _yol_coz(args.cikti, args.db)
    md_yolu = _yol_coz(args.cikti, args.rapor_md)
    json_yolu = _yol_coz(args.cikti, args.rapor_json)

    veri = istatistikleri_hesapla(db_yolu)
    md_icerik = markdown_rapor_olustur(veri)

    with open(md_yolu, "w", encoding="utf-8") as f:
        f.write(md_icerik)
    with open(json_yolu, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)

    print("Bonus 3 özet istatistik raporu oluşturuldu:")
    print(f"  Tablolar : {veri['tablo_satir_sayilari']}")
    print(f"  Randevu  : {veri['randevu_ozeti']['durum_dagilimi']}")
    if veri["noshow_analizi"]:
        print(
            f"  No-Show  : genel=%{veri['noshow_analizi']['genel_24ay_noshow_orani_yuzde']}, "
            f"risk={veri['noshow_analizi']['risk_sinifi_dagilimi']}"
        )
    print(f"  Çıktılar : {md_yolu}, {json_yolu}")


if __name__ == "__main__":
    main()
