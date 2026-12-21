"""Modül 5 Sekmesi: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu.

Entegrasyon sorumlusu (Modül 6 - Çekirdek 3): Kadir Can Yıldırım
Modül 5 kodları repoya eklendiğinde bu dosyanın `render(db_path)` fonksiyonu
içinden çağrılması yeterlidir; `app.py` dosyasına dokunmaya gerek yoktur.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Entegrasyon Bekliyor"
MODUL_ACIKLAMA = "İptal edilen randevuları tespit edip yedek listedeki uygun hastaya aktarma."


def render(db_path: Path) -> None:
    """Modül 5 (İptal & Yedek Liste) sekmesini çizer."""
    st.subheader("🔄 Modül 5: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu")
    st.caption(
        "Modül 5 Ekibi: Arda Oral • Hüseyin Kutsi Balcı • Eylül Yılmaz • "
        "Semih Arda Işık • Sezin Bekci • Erdal Demirbaş"
    )

    st.info(
        "🔌 **Entegrasyon Noktası Hazır (Sorumlu: Kadir Can Yıldırım — Modül 6 Çekirdek 3)**\n\n"
        "Modül 5 ekibinin yedek liste ve iptal otomasyonu kodları repoya eklendiğinde "
        "yalnızca `modules/modul5_tab.py` içindeki `render(db_path)` fonksiyonunu "
        "güncellemek ve `MODUL_DURUMU = 'Aktif'` yapmak yeterlidir."
    )

    with st.expander("📋 Modül 5 Alt Görevleri ve Entegrasyon Sözleşmesi", expanded=True):
        st.markdown(
            """
            | Görev | Sorumlu | Beklenen Çıktı |
            |---|---|---|
            | **Çekirdek 1** | Eylül Yılmaz | Yedek liste tablosu ve `Randevuyu İptal Et` butonu tetikleyicisi |
            | **Çekirdek 2** | Semih Arda Işık | İptal olan randevuyu yedek listedeki ilk/en acil hastaya atama |
            | **Çekirdek 3** | Hüseyin Kutsi Balcı | Yedek liste ve otomatik atama sonuçlarını Streamlit'te gösterme |
            | *Bonus 1* | *(Açık)* | Bekleyen hastaları aciliyet ve bekleme süresine göre sıralama |
            | *Bonus 2* | Sezin Bekci | Yedek hastaya `Size randevu çıktı` bildirimi / ekran uyarısı |
            | *Bonus 3* | Arda Oral | Hangi iptalin kime aktarıldığını tarih/saat ile tutan log tablosu |
            """
        )

    st.markdown("#### Aktif / Beklemedeki Örnek Randevular (`mhrs_modul1.db -> randevular`)")
    df_randevu = tablo_yukle("randevular", str(db_path))
    if not df_randevu.empty:
        aktif = df_randevu[df_randevu["durum"].isin(["Onaylandı", "Beklemede", "İptal Edildi"])]
        st.dataframe(aktif.head(10), width="stretch", hide_index=True)
