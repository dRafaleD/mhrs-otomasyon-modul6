"""Modül 2 Sekmesi: Akıllı Semptom Analizi ve Poliklinik Yönlendirme (AI Triyaj).

Entegrasyon sorumlusu (Modül 6 - Çekirdek 2): Sedef Elmas
Modül 2 kodları repoya eklendiğinde bu dosyanın `render(db_path)` fonksiyonu
içinden çağrılması yeterlidir; `app.py` dosyasına dokunmaya gerek yoktur.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Entegrasyon Bekliyor"
MODUL_ACIKLAMA = "Serbest metin şikayet analizi, poliklinik yönlendirme ve acil servis uyarısı."


def render(db_path: Path) -> None:
    """Modül 2 (AI Triyaj) sekmesini çizer."""
    st.subheader("🩺 Modül 2: Akıllı Semptom Analizi ve Poliklinik Yönlendirme (AI Triyaj)")
    st.caption(
        "Modül 2 Ekibi: Beytullah Erden • Muhammed Fatih Karaca • Murat Emre Ünlü • "
        "Zeynep Esin Kurtuluş • Irmak Uğurlu • Aysima Berçin"
    )

    st.info(
        "🔌 **Entegrasyon Noktası Hazır (Sorumlu: Sedef Elmas — Modül 6 Çekirdek 2)**\n\n"
        "Modül 2 ekibinin kodları repoya eklendiğinde yalnızca "
        "`modules/modul2_tab.py` içindeki `render(db_path)` fonksiyonunu güncellemek "
        "ve `MODUL_DURUMU = 'Aktif'` yapmak yeterlidir."
    )

    with st.expander("📋 Modül 2 Alt Görevleri ve Entegrasyon Sözleşmesi", expanded=True):
        st.markdown(
            """
            | Görev | Sorumlu | Beklenen Çıktı |
            |---|---|---|
            | **Çekirdek 1** | Beytullah Erden | Şikayet metnini alıp LLM/API ile uygun polikliniği döndüren fonksiyon |
            | **Çekirdek 2** | Murat Emre Ünlü | Kritik semptomlarda (göğüs ağrısı vb.) `Acil Servis` uyarısı veren filtre |
            | **Çekirdek 3** | Zeynep Esin Kurtuluş | Triyaj fonksiyonunun Streamlit giriş/çıkış arayüzü |
            | *Bonus 1* | Irmak Uğurlu | Uzun hasta şikayetini doktora 2 cümlede özetleyen AI modülü |
            | *Bonus 2* | Aysima Berçin | 30–50 örnek şikayet ile doğruluk testi tablosu |
            | *Bonus 3* | Muhammed Fatih Karaca | Yaş/cinsiyete göre branş önerisini daraltma |
            """
        )

    st.markdown("#### Örnek Veri Önizlemesi (`mhrs_modul1.db -> sikayetler`)")
    df_sikayet = tablo_yukle("sikayetler", str(db_path))
    if not df_sikayet.empty:
        st.dataframe(
            df_sikayet[
                [
                    "sikayet_id",
                    "hasta_id",
                    "kanal",
                    "sikayet_metni",
                    "hedef_poliklinik",
                    "aciliyet_etiketi",
                    "etkin_aciliyet_skoru",
                ]
            ].head(10),
            width="stretch",
            hide_index=True,
        )
