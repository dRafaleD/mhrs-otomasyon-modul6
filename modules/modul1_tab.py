"""Modül 1 Sekmesi: Veri Yönetimi ve Sentetik Veri Ekibi.

Modül 1'in ürettiği KVKK uyumlu SQLite/CSV veritabanını ve özet istatistik
raporunu doğrudan Streamlit üzerinde görüntüler.
Entegrasyon sorumlusu (Modül 6 - Çekirdek 2): Sedef Elmas
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import (
    TABLOLAR,
    ozet_rapor_md_oku,
    sistem_ozeti_getir,
    tablo_yukle,
)

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "KVKK uyumlu sentetik hasta, doktor, poliklinik, randevu ve şikayet verileri."


def render(db_path: Path) -> None:
    """Modül 1 sekmesini çizer."""
    st.subheader("📊 Modül 1: Veri Yönetimi ve Sentetik Veri Altyapısı")
    st.caption(
        "Ekip: Hanefi Emre Sağır • Onur Vatansever • Ceyda Orbay • "
        "Duygu Kaplanlar • Oğuzhan Esmer"
    )

    ozet = sistem_ozeti_getir(str(db_path))
    if not ozet["db_var"]:
        st.error(
            "`mhrs_modul1.db` veritabanı bulunamadı. "
            "Lütfen terminalden `python modul1_calistir.py` komutunu çalıştırın."
        )
        return

    sayilar = ozet["tablo_sayilari"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Hasta Sayısı", f"{sayilar.get('hastalar', 0):,}")
    c2.metric("Doktor Sayısı", f"{sayilar.get('doktorlar', 0):,}")
    c3.metric("Poliklinik", f"{sayilar.get('poliklinikler', 0):,}")
    c4.metric("Randevu Sayısı", f"{sayilar.get('randevular', 0):,}")
    c5.metric("Şikayet Kaydı", f"{sayilar.get('sikayetler', 0):,}")

    st.divider()

    col_sel, col_limit = st.columns([2, 1])
    with col_sel:
        secilen_tablo = st.selectbox(
            "İncelemek istediğiniz tabloyu seçin:",
            options=TABLOLAR,
            format_func=lambda t: f"{t} ({sayilar.get(t, 0):,} kayıt)",
            key="m1_tablo_secim",
        )
    with col_limit:
        satir_sayisi = st.slider(
            "Gösterilecek satır sayısı",
            min_value=10,
            max_value=500,
            value=50,
            step=10,
            key="m1_satir_sayisi",
        )

    if secilen_tablo == "randevular" and "canli_randevular" in st.session_state:
        df = st.session_state["canli_randevular"]
    else:
        df = tablo_yukle(secilen_tablo, str(db_path))
    if df.empty:
        st.warning(f"`{secilen_tablo}` tablosu boş.")
    else:
        arama = st.text_input(
            "Tabloda hızlı arama (herhangi bir sütunda):",
            placeholder="Örn: Kardiyoloji, H00001, İstanbul, Acil...",
            key="m1_arama",
        )
        gosterilecek = df
        if arama.strip():
            maske = (
                df.astype(str)
                .apply(lambda col: col.str.contains(arama.strip(), case=False, na=False))
                .any(axis=1)
            )
            gosterilecek = df[maske]

        st.caption(
            f"Toplam **{len(gosterilecek):,}** eşleşen kayıttan ilk "
            f"**{min(satir_sayisi, len(gosterilecek))}** tanesi gösteriliyor."
        )
        st.dataframe(gosterilecek.head(satir_sayisi), width="stretch", hide_index=True)

    rapor_md = ozet_rapor_md_oku()
    if rapor_md:
        with st.expander("📄 Modül 1 Özet İstatistik Raporunu Görüntüle (Bonus 3)"):
            st.markdown(rapor_md)
