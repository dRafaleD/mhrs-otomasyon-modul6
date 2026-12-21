"""Modül 3 Sekmesi: Akıllı Randevu Çizelgeleme ve No-Show Tahmini.

Entegrasyon sorumlusu (Modül 6 - Çekirdek 2): Sedef Elmas
Modül 3 kodları repoya eklendiğinde bu dosyanın `render(db_path)` fonksiyonu
içinden çağrılması yeterlidir; `app.py` dosyasına dokunmaya gerek yoktur.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Entegrasyon Bekliyor"
MODUL_ACIKLAMA = "Makine öğrenmesi ile hasta bazlı %0–100 gelmeme (no-show) riski tahmini."


def render(db_path: Path) -> None:
    """Modül 3 (No-Show Tahmini) sekmesini çizer."""
    st.subheader("📈 Modül 3: Akıllı Randevu Çizelgeleme ve No-Show Tahmini")
    st.caption(
        "Modül 3 Ekibi: Atakan Mergen • Zeynep Berra Ürün • Duru Rençber • "
        "Ebrar Yapıcı • Bedirhan Çetin"
    )

    st.info(
        "🔌 **Entegrasyon Noktası Hazır (Sorumlu: Sedef Elmas — Modül 6 Çekirdek 2)**\n\n"
        "Modül 3 ekibinin tahmin modeli ve arayüzü repoya eklendiğinde yalnızca "
        "`modules/modul3_tab.py` içindeki `render(db_path)` fonksiyonunu güncellemek "
        "ve `MODUL_DURUMU = 'Aktif'` yapmak yeterlidir."
    )

    with st.expander("📋 Modül 3 Alt Görevleri ve Entegrasyon Sözleşmesi", expanded=True):
        st.markdown(
            """
            | Görev | Sorumlu | Beklenen Çıktı |
            |---|---|---|
            | **Çekirdek 1** | Atakan Mergen | RandomForest / LogisticRegression ile no-show tahmin modeli |
            | **Çekirdek 2** | Zeynep Berra Ürün | Seçilen hasta için ekrana %0–100 arası 'Gelmeme Riski' yazdırma |
            | **Çekirdek 3** | Duru Rençber | Risk puanı hesaplama ekranını Streamlit arayüzüne bağlama |
            | *Bonus 1* | Ebrar Yapıcı | Riski %70 üzeri saatlere otomatik yedek kontenjan açma kuralı |
            | *Bonus 2* | Bedirhan Çetin | Model başarısını (Accuracy / F1) gösteren grafik ekranı |
            | *Bonus 3* | *(Açık)* | Hava durumu veya gün bilgisine göre dinamik risk güncelleme |
            """
        )

    st.markdown("#### Örnek Veri Önizlemesi (`mhrs_modul1.db -> hasta_noshow_gecmisi`)")
    df_noshow = tablo_yukle("hasta_noshow_gecmisi", str(db_path))
    if not df_noshow.empty:
        st.dataframe(df_noshow.head(10), width="stretch", hide_index=True)
