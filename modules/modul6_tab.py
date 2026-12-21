"""Modül 6 Sekmesi: Yönetici Paneli ve Sistem İstatistikleri.

Çatı (Çekirdek 1): Eren Erdoğan
Yönetici Dashboard'u grafikleri (Bonus 1): Mustafa Hilal
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import sistem_ozeti_getir, tablo_yukle

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Genel sistem özeti, randevu & iptal istatistikleri ve yönetici dashboard alanı."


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

    sayilar = ozet["tablo_sayilari"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam Randevu", f"{sayilar.get('randevular', 0):,}")
    c2.metric("İptal Oranı", f"%{ozet['iptal_orani']}")
    c3.metric("Gelmedi (No-Show) Oranı", f"%{ozet['gelmedi_orani']}")
    c4.metric("Kayıtlı Hasta", f"{sayilar.get('hastalar', 0):,}")

    st.divider()

    df_randevu = tablo_yukle("randevular", str(db_path))
    if not df_randevu.empty:
        col_l, col_r = st.columns(2)
        with col_l:
            st.markdown("##### Randevu Durumu Dağılımı")
            durum_sayilari = df_randevu["durum"].value_counts()
            st.bar_chart(durum_sayilari)
        with col_r:
            st.markdown("##### Poliklinik Bazlı Randevu Yoğunluğu")
            pol_sayilari = df_randevu["poliklinik"].value_counts()
            st.bar_chart(pol_sayilari)

    st.info(
        "📊 **Yönetici Dashboard Genişletme Alanı (Bonus 1 — Mustafa Hilal)**\n\n"
        "Detaylı iptal oranı analizleri, zaman serisi grafikleri ve filtreli "
        "yönetici raporları doğrudan `modules/modul6_tab.py` içerisine eklenebilir."
    )
