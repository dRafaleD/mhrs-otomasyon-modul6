"""Modül 5 Sekmesi: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu.

İçerdiği Özellikler:
- Çekirdek 1: Yedek liste tablosu ve 'Randevuyu İptal Et' butonu tetikleyicisi
- Çekirdek 2: İptal olan randevuyu yedek listedeki en uygun/en acil hastaya otomatik atama
- Çekirdek 3: Yedek liste ve otomatik atama sonuçlarını Streamlit ekranında gösterme
- Bonus 1: Bekleyen hastaları aciliyet skoru ve bekleme süresine göre sıralama algoritması
- Bonus 2: Yedek hastaya 'Size randevu çıktı' bildirimi / ekran uyarısı üretme
- Bonus 3: Hangi iptalin kime aktarıldığını tarih/saat ile tutan log (kayıt) tablosu
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "İptal tetikleyici, aciliyet+bekleme sıralı yedek liste, otomatik atama ve işlem logları."


def _state_hazirla(db_path: Path) -> None:
    if "m5_baslatildi" in st.session_state:
        return

    df_r = tablo_yukle("randevular", str(db_path))
    df_s = tablo_yukle("sikayetler", str(db_path))

    # Aktif randevular (iptal edilebilecek örnek havuz)
    if not df_r.empty:
        aktif = df_r[df_r["durum"].isin(["Onaylandı", "Beklemede"])].head(15).copy()
        st.session_state["m5_aktif_randevular"] = aktif.reset_index(drop=True)
    else:
        st.session_state["m5_aktif_randevular"] = pd.DataFrame()

    # Gerçek şikayet kayıtlarından öncelik puanlı yedek liste oluştur (Bonus 1)
    if not df_s.empty:
        yedek = (
            df_s[["hasta_id", "hedef_poliklinik", "aciliyet_etiketi", "etkin_aciliyet_skoru"]]
            .drop_duplicates(subset=["hasta_id"])
            .head(25)
            .copy()
            .reset_index(drop=True)
        )
        yedek["bekleme_saat"] = [(i * 3 + 4) % 48 + 2 for i in range(len(yedek))]
        yedek.rename(
            columns={
                "hedef_poliklinik": "poliklinik",
                "etkin_aciliyet_skoru": "aciliyet_skoru",
            },
            inplace=True,
        )
        yedek["oncelik_puani"] = (
            yedek["aciliyet_skoru"].astype(float) * 10 + yedek["bekleme_saat"].astype(float) * 0.5
        ).round(2)
        st.session_state["m5_yedek_liste"] = yedek.sort_values(
            "oncelik_puani", ascending=False
        ).reset_index(drop=True)
    else:
        st.session_state["m5_yedek_liste"] = pd.DataFrame()

    st.session_state["m5_loglar"] = []
    st.session_state["m5_son_bildirim"] = None
    st.session_state["m5_baslatildi"] = True


def _iptal_ve_otomatik_ata(randevu_id: str) -> None:
    aktif_df: pd.DataFrame = st.session_state["m5_aktif_randevular"]
    yedek_df: pd.DataFrame = st.session_state["m5_yedek_liste"]

    secili_maske = aktif_df["randevu_id"] == randevu_id
    if not secili_maske.any():
        return

    randevu = aktif_df[secili_maske].iloc[0]
    poliklinik = str(randevu["poliklinik"])
    tarih_saat = f"{randevu['randevu_tarihi']} {randevu['saat']}"
    eski_hasta = str(randevu["hasta_id"])

    # Önce aynı polikliniği bekleyen en yüksek öncelikli hastayı ara; yoksa genel en acil hastayı al
    ayni_pol = yedek_df[yedek_df["poliklinik"] == poliklinik].sort_values("oncelik_puani", ascending=False)
    if not ayni_pol.empty:
        atanan_idx = ayni_pol.index[0]
        eslesme_turu = "Aynı Poliklinik + En Yüksek Öncelik"
    elif not yedek_df.empty:
        atanan_idx = yedek_df.sort_values("oncelik_puani", ascending=False).index[0]
        eslesme_turu = "Genel Havuz + En Yüksek Öncelik"
    else:
        st.session_state["m5_son_bildirim"] = (
            "warning",
            f"**{randevu_id}** iptal edildi ancak yedek listede bekleyen hasta kalmadı.",
        )
        return

    atanan = yedek_df.loc[atanan_idx]
    yeni_hasta = str(atanan["hasta_id"])

    # Randevuyu yeni hastaya devret ve yedekten çıkar
    aktif_df.loc[secili_maske, "hasta_id"] = yeni_hasta
    aktif_df.loc[secili_maske, "durum"] = "Yeniden Atandı (Yedek)"
    st.session_state["m5_yedek_liste"] = yedek_df.drop(index=atanan_idx).reset_index(drop=True)
    st.session_state["m5_aktif_randevular"] = aktif_df

    # Bonus 3: Tarih/saatli log kaydı
    simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state["m5_loglar"].insert(
        0,
        {
            "İşlem Zamanı": simdi,
            "Randevu ID": randevu_id,
            "Poliklinik": poliklinik,
            "Slot": tarih_saat,
            "İptal Eden": eski_hasta,
            "Atanan Yedek Hasta": yeni_hasta,
            "Öncelik Puanı": float(atanan["oncelik_puani"]),
            "Eşleşme": eslesme_turu,
        },
    )

    # Bonus 2: Ekran bildirimi
    st.session_state["m5_son_bildirim"] = (
        "success",
        f"📲 **SİZE RANDEVU ÇIKTI! ({yeni_hasta})** — "
        f"`{eski_hasta}` hastasının iptal ettiği **{poliklinik}** ({tarih_saat}) randevusu "
        f"otomatik olarak **{yeni_hasta}** hastasına atandı! "
        f"*(Öncelik Puanı: {atanan['oncelik_puani']} — {eslesme_turu})*",
    )


def render(db_path: Path) -> None:
    """Modül 5 (İptal & Yedek Liste) sekmesini çizer."""
    st.subheader("🔄 Modül 5: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu")
    st.caption(
        "Aciliyet ve bekleme süresine göre sıralanmış yedek liste, tek tıkla iptal & otomatik atama, "
        "anlık bildirim uyarısı ve tarih/saatli işlem log tablosu."
    )

    _state_hazirla(db_path)

    aktif_df: pd.DataFrame = st.session_state["m5_aktif_randevular"]
    yedek_df: pd.DataFrame = st.session_state["m5_yedek_liste"]
    loglar: list[dict] = st.session_state["m5_loglar"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("İzlenen Randevu", f"{len(aktif_df)}")
    m2.metric("Yedek Listedeki Hasta", f"{len(yedek_df)}")
    m3.metric("Otomatik Atama", f"{len(loglar)}")
    m4.metric(
        "En Yüksek Öncelik",
        f"{yedek_df['oncelik_puani'].max():.1f}" if not yedek_df.empty else "0.0",
    )

    # Bonus 2: Bildirim Kutusu
    son_bildirim = st.session_state.get("m5_son_bildirim")
    if son_bildirim:
        tip, metin = son_bildirim
        if tip == "success":
            st.success(metin)
        else:
            st.warning(metin)

    st.divider()

    # Çekirdek 1 & 2: Randevuyu İptal Et ve Otomatik Ata
    c_sol, c_sag = st.columns([2.2, 1])
    with c_sol:
        secilen_rid = st.selectbox(
            "İptal edilecek aktif randevuyu seçin:",
            options=aktif_df["randevu_id"].tolist() if not aktif_df.empty else [],
            format_func=lambda rid: (
                f"{rid} — "
                f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'poliklinik'].iloc[0]} | "
                f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'hasta_id'].iloc[0]} | "
                f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'saat'].iloc[0]}"
            ),
            key="m5_secilen_rid",
        )
    with c_sag:
        st.write("")
        st.write("")
        if st.button("🚫 Randevuyu İptal Et & Yedeğe Ata", type="primary", width="stretch", key="m5_iptal_btn"):
            if secilen_rid:
                _iptal_ve_otomatik_ata(secilen_rid)
                st.rerun()

    tab_a, tab_b, tab_c = st.tabs(
        ["⏳ Akıllı Yedek Liste (Bonus 1)", "📅 Aktif Randevular", f"📜 Atama Logları ({len(loglar)})"]
    )
    with tab_a:
        st.caption("Sıralama formülü: `Öncelik Puanı = (Etkin Aciliyet Skoru × 10) + (Bekleme Saati × 0.5)`")
        if yedek_df.empty:
            st.info("Yedek listede bekleyen hasta kalmadı.")
        else:
            st.dataframe(yedek_df, width="stretch", hide_index=True)

    with tab_b:
        st.dataframe(
            aktif_df[["randevu_id", "hasta_id", "poliklinik", "doktor", "randevu_tarihi", "saat", "durum"]],
            width="stretch",
            hide_index=True,
        )

    with tab_c:
        if not loglar:
            st.info("Henüz otomatik atama yapılmadı. Yukarıdan bir randevuyu iptal ederek deneyebilirsiniz.")
        else:
            st.dataframe(pd.DataFrame(loglar), width="stretch", hide_index=True)
