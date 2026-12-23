"""Modül 6 Sekmesi: Yönetici Paneli ve Sistem İstatistikleri.

Çatı (Çekirdek 1): Eren Erdoğan
Yönetici Dashboard'u grafikleri (Bonus 1): Toplam randevu, iptal oranı,
no-show oranı, poliklinik ve zaman dilimi analizleri (interaktif filtreli).
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from modules.db_utils import sistem_ozeti_getir, tablo_yukle

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Genel sistem özeti, filtreli randevu & iptal oranı grafikleri ve yönetici dashboard'u."


def render(db_path: Path) -> None:
    """Modül 6 (Yönetici Paneli) sekmesini çizer."""
    st.subheader("🏛️ Modül 6: Sistem Yönetimi ve Yönetici Paneli")
    st.caption(
        "Modül 6 Ekibi: Eren Erdoğan (Çekirdek 1) • Sedef Elmas (Çekirdek 2) • "
        "Kadir Can Yıldırım (Çekirdek 3) • Mustafa Hilal (Bonus 1) • Seyit Ahmet Yalçın"
    )

    ozet = sistem_ozeti_getir(str(db_path))
    if not ozet["db_var"]:
        st.warning("Veritabanı henüz oluşturulmamış (`mhrs_modul1.db`).")
        return

    df_randevu = tablo_yukle("randevular", str(db_path))
    if df_randevu.empty:
        st.warning("`randevular` tablosu boş.")
        return

    # İnteraktif poliklinik & zaman dilimi filtresi
    f1, f2 = st.columns([2, 1])
    with f1:
        pol_listesi = sorted(df_randevu["poliklinik"].dropna().unique().tolist())
        secilen_pol = st.multiselect(
            "Poliklinik Filtresi (boş = tümü):",
            options=pol_listesi,
            default=[],
            key="m6_pol_filter",
        )
    with f2:
        zaman_sec = st.selectbox(
            "Zaman Dilimi:",
            options=["Tümü", "Sabah", "Öğleden Sonra"],
            key="m6_zaman_filter",
        )

    filtreli = df_randevu.copy()
    if secilen_pol:
        filtreli = filtreli[filtreli["poliklinik"].isin(secilen_pol)]
    if zaman_sec != "Tümü":
        filtreli = filtreli[filtreli["zaman_dilimi"] == zaman_sec]

    toplam = len(filtreli)
    iptal = int((filtreli["durum"] == "İptal Edildi").sum())
    gelmedi = int((filtreli["durum"] == "Gelmedi").sum())
    tamamlandi = int((filtreli["durum"] == "Tamamlandı").sum())
    iptal_orani = round((iptal / toplam) * 100, 1) if toplam else 0.0
    gelmedi_orani = round((gelmedi / toplam) * 100, 1) if toplam else 0.0
    tamam_orani = round((tamamlandi / toplam) * 100, 1) if toplam else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Randevu", f"{toplam:,}")
    c2.metric("İptal Oranı", f"%{iptal_orani}", f"{iptal:,} iptal")
    c3.metric("Gelmedi (No-Show) Oranı", f"%{gelmedi_orani}", f"{gelmedi:,} gelmedi")
    c4.metric("Tamamlanma Oranı", f"%{tamam_orani}", f"{tamamlandi:,} tamamlandı")

    st.divider()

    col_l, col_r = st.columns(2)
    with col_l:
        st.markdown("##### 📊 Randevu Durumu Dağılımı")
        durum_df = filtreli["durum"].value_counts().reset_index()
        durum_df.columns = ["Durum", "Adet"]
        chart_durum = (
            alt.Chart(durum_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Durum:N", sort="-y", title=None, axis=alt.Axis(labelAngle=-15)),
                y=alt.Y("Adet:Q", title="Randevu Sayısı"),
                color=alt.Color("Durum:N", legend=None),
                tooltip=["Durum", "Adet"],
            )
            .properties(height=290)
        )
        st.altair_chart(chart_durum, width="stretch")

    with col_r:
        st.markdown("##### 🏥 Poliklinik Bazlı İptal Oranı (%)")
        pol_ozet = (
            filtreli.groupby("poliklinik")
            .agg(
                toplam=("randevu_id", "count"),
                iptal=("durum", lambda s: (s == "İptal Edildi").sum()),
            )
            .reset_index()
        )
        pol_ozet["iptal_orani"] = ((pol_ozet["iptal"] / pol_ozet["toplam"]) * 100).round(1)
        chart_iptal = (
            alt.Chart(pol_ozet)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, color="#e15759")
            .encode(
                y=alt.Y("poliklinik:N", sort="-x", title=None),
                x=alt.X("iptal_orani:Q", title="İptal Oranı (%)"),
                tooltip=["poliklinik", "toplam", "iptal", "iptal_orani"],
            )
            .properties(height=290)
        )
        st.altair_chart(chart_iptal, width="stretch")

    # Günlük trend grafiği
    st.markdown("##### 📈 Tarihsel Randevu ve İptal Trendi")
    gunluk = (
        filtreli.groupby(["randevu_tarihi", "durum"])
        .size()
        .reset_index(name="adet")
    )
    chart_trend = (
        alt.Chart(gunluk)
        .mark_line(point=True)
        .encode(
            x=alt.X("randevu_tarihi:T", title="Tarih"),
            y=alt.Y("adet:Q", title="Randevu Adedi"),
            color=alt.Color("durum:N", title="Durum"),
            tooltip=["randevu_tarihi", "durum", "adet"],
        )
        .properties(height=260)
    )
    st.altair_chart(chart_trend, width="stretch")
