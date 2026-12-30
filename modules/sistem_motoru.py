"""Ortak Sistem Motoru — Modül 1–6 Arası Canlı Entegrasyon Omurgası.

Tüm modüllerin tek bir bütün halinde çalışmasını sağlar:
- Modül 1 veritabanından gerçek hasta profili, doktor ve boş saat slotlarını çeker.
- Modül 2–3'ten oluşturulan randevuları canlı havuza ekler (overbooking dahil).
- Modül 4 Chatbot'tan gelen 24 saat teyit/iptal aksiyonlarını doğrudan Modül 5'e aktarır.
- Modül 5'te aciliyet + konum (şehir) + bekleme süresine göre en uygun yedek hastaya
  'Onaylıyor musunuz?' teklifi gönderir; ilk onaylayana atayıp Modül 6 Başhekim
  Panelindeki 'Boş Kalmaktan Kurtarılan Randevu' sayacını anında günceller.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from modules.db_utils import tablo_yukle

GUN_ADLARI_TR = {
    0: "Pazartesi",
    1: "Salı",
    2: "Çarşamba",
    3: "Perşembe",
    4: "Cuma",
    5: "Cumartesi",
    6: "Pazar",
}

AKTIF_DURUMLAR = {
    "Onaylandı",
    "Beklemede",
    "Teyit Edildi (Gelecek)",
    "Yeniden Atandı (Yedek)",
}

# Modül 1 verisindeki aktif hafta içi takvim günleri
VARSAYILAN_TARIHLER = [
    "2026-12-09",
    "2026-12-10",
    "2026-12-11",
    "2026-12-14",
    "2026-12-15",
    "2026-12-16",
    "2026-12-17",
    "2026-12-18",
    "2026-12-21",
    "2026-12-22",
    "2026-12-23",
]


def tarih_bilgisi(tarih_str: str) -> tuple[int, str]:
    """ISO tarihinden SQLite gun_no (1=Pzt..5=Cum) ve Türkçe gün adını döndürür."""
    d = date.fromisoformat(tarih_str)
    weekday = d.weekday()  # 0=Pzt .. 6=Paz
    gun_no = weekday + 1 if weekday < 6 else 0
    return gun_no, GUN_ADLARI_TR[weekday]


def olay_kaydet(modul_akisi: str, mesaj: str) -> None:
    """Modüller arası canlı iletişim akış günlüğüne olay ekler."""
    st.session_state.setdefault("canli_olaylar", []).insert(
        0,
        {
            "Saat": datetime.now().strftime("%H:%M:%S"),
            "Akış": modul_akisi,
            "Olay": mesaj,
        },
    )


def durumu_baslat(db_path: Path) -> None:
    """Tüm modüllerin paylaştığı canlı oturum durumunu bir kez başlatır."""
    if st.session_state.get("sistem_baslatildi"):
        return

    db_str = str(db_path)
    df_r = tablo_yukle("randevular", db_str).copy()
    if not df_r.empty:
        df_r["overbooking"] = False
        df_r["kaynak"] = "Modül 1 (Veritabanı)"
    st.session_state["canli_randevular"] = df_r

    df_s = tablo_yukle("sikayetler", db_str)
    df_h = tablo_yukle("hastalar", db_str)
    if not df_s.empty and not df_h.empty:
        yedek = (
            df_s[["hasta_id", "hedef_poliklinik", "aciliyet_etiketi", "etkin_aciliyet_skoru"]]
            .drop_duplicates(subset=["hasta_id"])
            .merge(df_h[["hasta_id", "sehir", "yas", "kronik_hastalik"]], on="hasta_id", how="left")
            .head(36)
            .copy()
            .reset_index(drop=True)
        )
        yedek["bekleme_saat"] = [(i * 5 + 3) % 48 + 2 for i in range(len(yedek))]
        yedek.rename(
            columns={
                "hedef_poliklinik": "poliklinik",
                "etkin_aciliyet_skoru": "aciliyet_skoru",
            },
            inplace=True,
        )
        yedek["sehir"] = yedek["sehir"].fillna("İstanbul")
        yedek["oncelik_puani"] = (
            yedek["aciliyet_skoru"].astype(float) * 10
            + yedek["bekleme_saat"].astype(float) * 0.4
        ).round(2)
        st.session_state["canli_yedek_liste"] = yedek.sort_values(
            "oncelik_puani", ascending=False
        ).reset_index(drop=True)
    else:
        st.session_state["canli_yedek_liste"] = pd.DataFrame()

    st.session_state["aktif_teklifler"] = []
    st.session_state["atama_loglari"] = []
    st.session_state["canli_olaylar"] = []
    st.session_state["canli_kurtarilan_yedek"] = 0
    st.session_state["canli_kurtarilan_overbooking"] = 0
    st.session_state["canli_erken_iptal"] = 0
    st.session_state["son_olusturulan_randevu_id"] = None
    st.session_state["son_teklif_bildirimi"] = None
    st.session_state["sistem_baslatildi"] = True


def hasta_profili_getir(hasta_id: str, db_path: Path) -> dict[str, Any]:
    """Modül 1 tablolarından tek bir hastanın eksiksiz profilini döndürür."""
    db_str = str(db_path)
    df_h = tablo_yukle("hastalar", db_str)
    df_ns = tablo_yukle("hasta_noshow_gecmisi", db_str)
    df_r = st.session_state.get("canli_randevular")
    if df_r is None or df_r.empty:
        df_r = tablo_yukle("randevular", db_str)

    h_row = df_h[df_h["hasta_id"] == hasta_id].iloc[0]
    ns_row = df_ns[df_ns["hasta_id"] == hasta_id].iloc[0]

    hasta_randevulari = df_r[df_r["hasta_id"] == hasta_id]
    en_sik_pol = (
        str(hasta_randevulari["poliklinik"].mode().iloc[0])
        if not hasta_randevulari.empty
        else "Henüz yok"
    )

    return {
        "hasta_id": hasta_id,
        "yas": int(h_row["yas"]),
        "cinsiyet": str(h_row["cinsiyet"]),
        "sehir": str(h_row["sehir"]),
        "tercih_zaman": str(h_row["tercih_zaman"]),
        "kronik_hastalik": str(h_row["kronik_hastalik"]),
        "kronik_hastalik_sayisi": int(h_row["kronik_hastalik_sayisi"]),
        "aciliyet_katsayisi": float(h_row["aciliyet_katsayisi"]),
        "toplam_randevu_24ay": int(ns_row["toplam_randevu_24ay"]),
        "gelinen_randevu": int(ns_row["gelinen_randevu"]),
        "zamaninda_iptal": int(ns_row["zamaninda_iptal"]),
        "no_show_sayisi": int(ns_row["no_show_sayisi"]),
        "son_12_ay_no_show": int(ns_row["son_12_ay_no_show"]),
        "no_show_orani": float(ns_row["no_show_orani"]),
        "no_show_risk_sinifi": str(ns_row["no_show_risk_sinifi"]),
        "en_sik_poliklinik": en_sik_pol,
    }


def bos_slotlari_getir(poliklinik: str, tarih_str: str, db_path: Path) -> pd.DataFrame:
    """Belirli poliklinik ve tarih için Modül 1'deki gerçek doktor & slot durumunu döndürür."""
    durumu_baslat(db_path)
    db_str = str(db_path)
    gun_no, gun_adi = tarih_bilgisi(tarih_str)

    df_cs = tablo_yukle("doktor_calisma_saatleri", db_str)
    df_pol = tablo_yukle("poliklinikler", db_str)
    df_r = st.session_state["canli_randevular"]

    slotlar = df_cs[
        (df_cs["poliklinik"] == poliklinik)
        & (df_cs["gun_no"] == gun_no)
        & (df_cs["aktif_mi"] == 1)
    ].copy()

    if slotlar.empty:
        return pd.DataFrame()

    blok_kat = ""
    pol_match = df_pol[df_pol["poliklinik"] == poliklinik]
    if not pol_match.empty:
        blok_kat = str(pol_match.iloc[0]["blok_kat"])

    aktif_gun = df_r[
        (df_r["poliklinik"] == poliklinik)
        & (df_r["randevu_tarihi"] == tarih_str)
        & (df_r["durum"].isin(AKTIF_DURUMLAR))
    ]
    dolu_harita: dict[tuple[str, str], str] = {}
    for _, row in aktif_gun.iterrows():
        dolu_harita[(str(row["doktor_id"]), str(row["saat"]))] = str(row["hasta_id"])

    slotlar["tarih"] = tarih_str
    slotlar["gun_adi"] = gun_adi
    slotlar["blok_kat"] = blok_kat
    slotlar["mevcut_hasta"] = [
        dolu_harita.get((str(r["doktor_id"]), str(r["saat"])), "")
        for _, r in slotlar.iterrows()
    ]
    slotlar["musait_mi"] = slotlar["mevcut_hasta"] == ""
    slotlar["slot_durumu"] = slotlar["musait_mi"].map(
        {True: "✅ Müsait", False: "⛔ Dolu"}
    )
    return slotlar.sort_values(["saat", "doktor"]).reset_index(drop=True)


def randevu_olustur(
    hasta_id: str,
    poliklinik: str,
    doktor_id: str,
    doktor_adi: str,
    tarih_str: str,
    saat: str,
    overbooking: bool = False,
    kaynak: str = "Akıllı Randevu (1→2→3)",
) -> dict[str, Any]:
    """Canlı randevu havuzuna yeni randevu ekler ve tüm modüllere yansıtır."""
    df_r: pd.DataFrame = st.session_state["canli_randevular"]
    yeni_num = len(df_r) + 1
    yeni_id = f"R{yeni_num:06d}"
    while not df_r.empty and (df_r["randevu_id"] == yeni_id).any():
        yeni_num += 1
        yeni_id = f"R{yeni_num:06d}"

    saat_int = int(saat.split(":")[0])
    zaman_dilimi = "Sabah" if saat_int < 12 else "Öğleden Sonra"
    onay_notu = (
        "Onaylandı (+1 Çifte Randevu / Overbooking)"
        if overbooking
        else "Onaylandı"
    )

    yeni_kayit = {
        "randevu_id": yeni_id,
        "hasta_id": hasta_id,
        "doktor_id": doktor_id,
        "poliklinik": poliklinik,
        "doktor": doktor_adi,
        "randevu_tarihi": tarih_str,
        "saat": saat,
        "zaman_dilimi": zaman_dilimi,
        "durum": "Onaylandı",
        "onay_durumu": onay_notu,
        "overbooking": overbooking,
        "kaynak": kaynak,
    }

    st.session_state["canli_randevular"] = pd.concat(
        [pd.DataFrame([yeni_kayit]), df_r], ignore_index=True
    )
    st.session_state["son_olusturulan_randevu_id"] = yeni_id

    if overbooking:
        st.session_state["canli_kurtarilan_overbooking"] += 1
        olay_kaydet(
            "Modül 2 → 1 → 3 → 6",
            f"{yeni_id} ({poliklinik} {tarih_str} {saat}) oluşturuldu — "
            "Yüksek no-show riski nedeniyle çifte randevu (overbooking) açıldı.",
        )
    else:
        olay_kaydet(
            "Modül 2 → 1 → 3",
            f"{hasta_id} için {yeni_id} ({poliklinik} — {doktor_adi}, {tarih_str} {saat}) oluşturuldu.",
        )

    return yeni_kayit


def yedek_listeye_ekle(
    hasta_id: str,
    poliklinik: str,
    aciliyet_etiketi: str,
    aciliyet_skoru: float,
    db_path: Path,
) -> None:
    """Hastayı konum ve aciliyet bilgileriyle Modül 5 yedek listesine ekler."""
    durumu_baslat(db_path)
    profil = hasta_profili_getir(hasta_id, db_path)
    yedek_df: pd.DataFrame = st.session_state["canli_yedek_liste"]

    yeni_satir = {
        "hasta_id": hasta_id,
        "poliklinik": poliklinik,
        "aciliyet_etiketi": aciliyet_etiketi,
        "aciliyet_skoru": round(float(aciliyet_skoru), 2),
        "sehir": profil["sehir"],
        "yas": profil["yas"],
        "kronik_hastalik": profil["kronik_hastalik"],
        "bekleme_saat": 1,
        "oncelik_puani": round(float(aciliyet_skoru) * 10 + 0.4, 2),
    }

    st.session_state["canli_yedek_liste"] = (
        pd.concat([pd.DataFrame([yeni_satir]), yedek_df], ignore_index=True)
        .sort_values("oncelik_puani", ascending=False)
        .reset_index(drop=True)
    )
    olay_kaydet(
        "Modül 2 → Modül 5",
        f"{hasta_id} ({profil['sehir']}) {poliklinik} yedek listesine eklendi (Aciliyet: {aciliyet_etiketi}).",
    )


def yedek_adaylari_sirala(
    poliklinik: str,
    hedef_sehir: str | None = None,
    haric_hastalar: set[str] | None = None,
) -> pd.DataFrame:
    """Yedek listeyi aciliyet + konum (şehir uyumu) + bekleme süresine göre sıralar."""
    yedek_df: pd.DataFrame = st.session_state["canli_yedek_liste"].copy()
    if yedek_df.empty:
        return yedek_df

    if haric_hastalar:
        yedek_df = yedek_df[~yedek_df["hasta_id"].isin(haric_hastalar)].copy()
    if yedek_df.empty:
        return yedek_df

    yedek_df["poliklinik_uyumu"] = (yedek_df["poliklinik"] == poliklinik).astype(int)
    if hedef_sehir:
        yedek_df["konum_puani"] = (yedek_df["sehir"] == hedef_sehir).astype(int) * 15
    else:
        yedek_df["konum_puani"] = 0

    yedek_df["toplam_skor"] = (
        yedek_df["poliklinik_uyumu"] * 50
        + yedek_df["aciliyet_skoru"].astype(float) * 10
        + yedek_df["konum_puani"].astype(float)
        + yedek_df["bekleme_saat"].astype(float) * 0.4
    ).round(2)

    return yedek_df.sort_values("toplam_skor", ascending=False).reset_index(drop=True)


def randevu_iptal_ve_teklif_olustur(
    randevu_id: str,
    kaynak: str,
    db_path: Path,
    otomatik_ata: bool = False,
) -> dict[str, Any]:
    """Randevuyu iptal eder ve Modül 5 üzerinden en uygun yedek hastaya teklif gönderir."""
    durumu_baslat(db_path)
    df_r: pd.DataFrame = st.session_state["canli_randevular"]
    maske = df_r["randevu_id"] == randevu_id
    if not maske.any():
        return {"ok": False, "mesaj": f"{randevu_id} bulunamadı."}

    r = df_r[maske].iloc[0]
    eski_hasta = str(r["hasta_id"])
    poliklinik = str(r["poliklinik"])
    doktor = str(r["doktor"])
    tarih_str = str(r["randevu_tarihi"])
    saat = str(r["saat"])

    # İptal eden hastanın şehrini hedef konum olarak al (hastane ili simülasyonu)
    df_h = tablo_yukle("hastalar", str(db_path))
    h_match = df_h[df_h["hasta_id"] == eski_hasta]
    hedef_sehir = str(h_match.iloc[0]["sehir"]) if not h_match.empty else "İstanbul"

    df_r.loc[maske, "durum"] = "İptal Edildi"
    df_r.loc[maske, "onay_durumu"] = f"İptal - {kaynak}"
    st.session_state["canli_randevular"] = df_r
    if "Chatbot" in kaynak:
        st.session_state["canli_erken_iptal"] += 1

    adaylar = yedek_adaylari_sirala(poliklinik, hedef_sehir, haric_hastalar={eski_hasta})
    if adaylar.empty:
        olay_kaydet(f"{kaynak} → Modül 5", f"{randevu_id} iptal edildi; yedek listede uygun aday yok.")
        return {"ok": True, "teklif": None, "mesaj": "Randevu iptal edildi ancak yedek listede bekleyen hasta yok."}

    en_uygun = adaylar.iloc[0]
    aday_id = str(en_uygun["hasta_id"])
    aday_sehir = str(en_uygun["sehir"])
    konum_notu = "Aynı Şehir (+15)" if aday_sehir == hedef_sehir else f"Farklı Şehir ({aday_sehir})"
    pol_notu = "Aynı Poliklinik" if str(en_uygun["poliklinik"]) == poliklinik else f"Genel Havuz ({en_uygun['poliklinik']})"

    teklif_id = f"TKL-{len(st.session_state['aktif_teklifler']) + len(st.session_state['atama_loglari']) + 1:03d}"
    teklif = {
        "teklif_id": teklif_id,
        "randevu_id": randevu_id,
        "poliklinik": poliklinik,
        "doktor": doktor,
        "tarih": tarih_str,
        "saat": saat,
        "iptal_eden": eski_hasta,
        "hedef_sehir": hedef_sehir,
        "aday_hasta_id": aday_id,
        "aday_sehir": aday_sehir,
        "aday_aciliyet": str(en_uygun["aciliyet_etiketi"]),
        "aday_skor": float(en_uygun["toplam_skor"]),
        "eslesme_detayi": f"{pol_notu} • {konum_notu}",
        "reddedenler": [eski_hasta],
        "bildirim_metni": (
            f"📲 **{aday_id} ({aday_sehir})** hastasına bildirim gönderildi: "
            f"*\"{tarih_str} saat {saat} için {poliklinik} ({doktor}) bölümünde boş randevu oluştu, onaylıyor musunuz?\"*"
        ),
        "olusturma": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    st.session_state["aktif_teklifler"].insert(0, teklif)
    olay_kaydet(
        f"{kaynak} → Modül 5",
        f"{randevu_id} ({poliklinik} {saat}) iptal edildi → {aday_id} ({aday_sehir}) hastasına onay bildirimi gönderildi.",
    )

    if otomatik_ata:
        return teklifi_yanitla(teklif_id, onaylandi=True, db_path=db_path)

    st.session_state["son_teklif_bildirimi"] = ("info", teklif["bildirim_metni"])
    return {"ok": True, "teklif": teklif, "mesaj": teklif["bildirim_metni"]}


def teklifi_yanitla(
    teklif_id: str,
    onaylandi: bool,
    db_path: Path,
) -> dict[str, Any]:
    """Yedek hastanın 'Onaylıyor musunuz?' yanıtını işler (İlk onaylayana atar)."""
    durumu_baslat(db_path)
    teklifler: list[dict[str, Any]] = st.session_state["aktif_teklifler"]
    hedef_idx = next((i for i, t in enumerate(teklifler) if t["teklif_id"] == teklif_id), None)
    if hedef_idx is None:
        return {"ok": False, "mesaj": "Teklif bulunamadı."}

    teklif = teklifler.pop(hedef_idx)
    simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if onaylandi:
        df_r: pd.DataFrame = st.session_state["canli_randevular"]
        maske = df_r["randevu_id"] == teklif["randevu_id"]
        if maske.any():
            df_r.loc[maske, "hasta_id"] = teklif["aday_hasta_id"]
            df_r.loc[maske, "durum"] = "Yeniden Atandı (Yedek)"
            df_r.loc[maske, "onay_durumu"] = "Yedek Hasta Onayladı"
            st.session_state["canli_randevular"] = df_r

        # Yedek listeden düş
        yedek_df: pd.DataFrame = st.session_state["canli_yedek_liste"]
        st.session_state["canli_yedek_liste"] = yedek_df[
            yedek_df["hasta_id"] != teklif["aday_hasta_id"]
        ].reset_index(drop=True)

        st.session_state["canli_kurtarilan_yedek"] += 1
        st.session_state["atama_loglari"].insert(
            0,
            {
                "İşlem Zamanı": simdi,
                "Randevu ID": teklif["randevu_id"],
                "Poliklinik": teklif["poliklinik"],
                "Slot": f"{teklif['tarih']} {teklif['saat']}",
                "İptal Eden": teklif["iptal_eden"],
                "Atanan Hasta": f"{teklif['aday_hasta_id']} ({teklif['aday_sehir']})",
                "Skor": teklif["aday_skor"],
                "Sonuç": "✅ Onaylandı & Atandı",
                "Eşleşme": teklif["eslesme_detayi"],
            },
        )
        bildirim = (
            f"✅ **RANDEVU KURTARILDI!** `{teklif['aday_hasta_id']}` hastası teklifi onayladı — "
            f"**{teklif['poliklinik']}** ({teklif['tarih']} {teklif['saat']}) randevusu saniyeler içinde dolduruldu!"
        )
        st.session_state["son_teklif_bildirimi"] = ("success", bildirim)
        olay_kaydet(
            "Modül 5 → Modül 6",
            f"{teklif['randevu_id']} slotu {teklif['aday_hasta_id']} tarafından onaylandı (Kurtarılan Randevu +1).",
        )
        return {"ok": True, "mesaj": bildirim}

    # Reddetti → sıradaki en uygun hastaya otomatik geç!
    reddedenler = set(teklif["reddedenler"]) | {teklif["aday_hasta_id"]}
    st.session_state["atama_loglari"].insert(
        0,
        {
            "İşlem Zamanı": simdi,
            "Randevu ID": teklif["randevu_id"],
            "Poliklinik": teklif["poliklinik"],
            "Slot": f"{teklif['tarih']} {teklif['saat']}",
            "İptal Eden": teklif["iptal_eden"],
            "Atanan Hasta": f"{teklif['aday_hasta_id']} ({teklif['aday_sehir']})",
            "Skor": teklif["aday_skor"],
            "Sonuç": "❌ Reddetti → Sıradakine Geçildi",
            "Eşleşme": teklif["eslesme_detayi"],
        },
    )

    sonraki_adaylar = yedek_adaylari_sirala(
        teklif["poliklinik"], teklif["hedef_sehir"], haric_hastalar=reddedenler
    )
    if sonraki_adaylar.empty:
        bildirim = f"⚠️ `{teklif['aday_hasta_id']}` reddetti; yedek listede başka uygun hasta kalmadı."
        st.session_state["son_teklif_bildirimi"] = ("warning", bildirim)
        return {"ok": True, "mesaj": bildirim}

    yeni_aday = sonraki_adaylar.iloc[0]
    yeni_id = str(yeni_aday["hasta_id"])
    yeni_sehir = str(yeni_aday["sehir"])
    konum_notu = "Aynı Şehir (+15)" if yeni_sehir == teklif["hedef_sehir"] else f"Farklı Şehir ({yeni_sehir})"
    pol_notu = "Aynı Poliklinik" if str(yeni_aday["poliklinik"]) == teklif["poliklinik"] else f"Genel Havuz ({yeni_aday['poliklinik']})"

    yeni_teklif = {
        **teklif,
        "teklif_id": f"TKL-{len(st.session_state['aktif_teklifler']) + len(st.session_state['atama_loglari']) + 1:03d}",
        "aday_hasta_id": yeni_id,
        "aday_sehir": yeni_sehir,
        "aday_aciliyet": str(yeni_aday["aciliyet_etiketi"]),
        "aday_skor": float(yeni_aday["toplam_skor"]),
        "eslesme_detayi": f"{pol_notu} • {konum_notu}",
        "reddedenler": list(reddedenler),
        "bildirim_metni": (
            f"📲 `{teklif['aday_hasta_id']}` reddetti → Sıradaki en uygun hasta **{yeni_id} ({yeni_sehir})** "
            f"için bildirim gönderildi: *\"{teklif['tarih']} saat {teklif['saat']} için {teklif['poliklinik']} "
            f"boş randevu oluştu, onaylıyor musunuz?\"*"
        ),
        "olusturma": simdi,
    }
    st.session_state["aktif_teklifler"].insert(0, yeni_teklif)
    st.session_state["son_teklif_bildirimi"] = ("info", yeni_teklif["bildirim_metni"])
    olay_kaydet(
        "Modül 5 (Sıra Geçişi)",
        f"{teklif['aday_hasta_id']} reddetti → teklif otomatik olarak {yeni_id} ({yeni_sehir}) hastasına aktarıldı.",
    )
    return {"ok": True, "mesaj": yeni_teklif["bildirim_metni"]}
