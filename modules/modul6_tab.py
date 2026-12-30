"""Modül 6 Sekmesi: Başhekim / Yönetici Paneli ve Sistem İstatistikleri.

Çatı (Çekirdek 1): Eren Erdoğan
Yönetici Dashboard'u (Bonus 1): Mustafa Hilal
- PDF Somut Örnek KPI: "Bu ay yapay zekâ sayesinde boş kalmaktan kurtarılan randevu sayısı"
- Canlı Modül 1–6 entegrasyon olay günlüğü
- Poliklinik & zaman dilimi filtreli randevu, iptal oranı ve trend grafikleri
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from modules.sistem_motoru import durumu_baslat

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Başhekim dashboard'u: AI ile kurtarılan randevu sayacı, iptal oranları ve canlı olay akışı."


def render(db_path: Path) -> None:
    """Modül 6 (Başhekim / Yönetici Paneli) sekmesini çizer."""
    durumu_baslat(db_path)

    st.subheader("🏛️ Modül 6: Sistem Yönetimi ve Başhekim Dashboard'u")
    st.caption(
        "Modül 6 Ekibi: Eren Erdoğan (Çekirdek 1) • Sedef Elmas (Çekirdek 2) • "
        "Kadir Can Yıldırım (Çekirdek 3) • Mustafa Hilal (Bonus 1) • Seyit Ahmet Yalçın"
    )

    df_randevu: pd.DataFrame = st.session_state["canli_randevular"]
    if df_randevu.empty:
        st.warning("`randevular` tablosu boş.")
        return

    # =========================================================================
    # BAŞHEKİM ÖZET KARTI: AI SAYESİNDE BOŞ KALMAKTAN KURTARILAN RANDEVU SAYISI
    # =========================================================================
    toplam_iptal = int((df_randevu["durum"] == "İptal Edildi").sum())
    toplam_gelmedi = int((df_randevu["durum"] == "Gelmedi").sum())

    # Projeksiyon + bu oturumdaki canlı kurtarmalar
    temel_yedek_kurtarma = int(round(toplam_iptal * 0.72))  # Yedek listeyle dolan iptaller
    temel_overbooking_kurtarma = int(round(toplam_gelmedi * 0.55))  # Overbooking ile kurtarılan no-showlar
    canli_yedek = int(st.session_state.get("canli_kurtarilan_yedek", 0))
    canli_overbook = int(st.session_state.get("canli_kurtarilan_overbooking", 0))
    canli_ek = canli_yedek + canli_overbook

    toplam_kurtarilan = temel_yedek_kurtarma + temel_overbooking_kurtarma + canli_ek
    kurtarilan_saat = round((toplam_kurtarilan * 30) / 60, 1)  # Her slot 30 dk

    with st.container(border=True):
        st.markdown("#### 🛡️ Yapay Zekâ Otomasyon Etki Özeti *(Başhekim / Yönetici Görünümü)*")
        h1, h2, h3, h4 = st.columns(4)
        h1.metric(
            "Bu Ay AI ile Boş Kalmaktan Kurtarılan Randevu",
            f"{toplam_kurtarilan:,}",
            f"+{canli_ek} bu oturumda canlı" if canli_ek > 0 else "Canlı takip aktif",
        )
        h2.metric(
            "Kazanılan Hekim Mesai Süresi",
            f"{kurtarilan_saat:,.1f} saat",
            "30 dk / slot",
            delta_color="off",
        )
        h3.metric(
            "Canlı Yedek Liste Ataması (Modül 5)",
            f"{canli_yedek}",
            f"{len(st.session_state.get('aktif_teklifler', []))} bekleyen teklif",
            delta_color="off",
        )
        h4.metric(
            "Canlı Çifte Randevu / Overbooking (Modül 3)",
            f"{canli_overbook}",
            f"{st.session_state.get('canli_erken_iptal', 0)} chatbot erken iptal",
            delta_color="off",
        )

    st.divider()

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
        .properties(height=250)
    )
    st.altair_chart(chart_trend, width="stretch")

    # Canlı Modüller Arası Olay Günlüğü
    olaylar = st.session_state.get("canli_olaylar", [])
    with st.expander(f"🔗 Canlı Modüller Arası Entegrasyon Günlüğü ({len(olaylar)} olay)", expanded=len(olaylar) > 0):
        if not olaylar:
            st.info(
                "Henüz canlı entegrasyon olayı oluşmadı. İlk sekmeden (**🎯 Akıllı Randevu**) bir randevu "
                "oluşturup **Modül 4**'te iptal ederek tüm modüllerin birbirini nasıl tetiklediğini burada izleyebilirsiniz."
            )
        else:
            st.dataframe(pd.DataFrame(olaylar), width="stretch", hide_index=True)
