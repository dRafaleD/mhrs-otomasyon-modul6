"""Modül 4 Sekmesi: İletişim ve Diyalog Otomasyonu (Chatbot).

Entegrasyon sorumlusu (Modül 6 - Çekirdek 3): Kadir Can Yıldırım
Modül 4 kodları repoya eklendiğinde bu dosyanın `render(db_path)` fonksiyonu
içinden çağrılması yeterlidir; `app.py` dosyasına dokunmaya gerek yoktur.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

MODUL_DURUMU = "Entegrasyon Bekliyor"
MODUL_ACIKLAMA = "Doğal dil ile randevu alma, iptal etme ve 24 saat teyit sohbet arayüzü."


def render(db_path: Path) -> None:
    """Modül 4 (Chatbot) sekmesini çizer."""
    st.subheader("💬 Modül 4: İletişim ve Diyalog Otomasyonu (Chatbot)")
    st.caption(
        "Modül 4 Ekibi: Fırat Can Karakoç • İlhan Derin Dinçer • Nevra Esen • "
        "Mihriban Üçkuyulu • Emir Hamurcu"
    )

    st.info(
        "🔌 **Entegrasyon Noktası Hazır (Sorumlu: Kadir Can Yıldırım — Modül 6 Çekirdek 3)**\n\n"
        "Modül 4 ekibinin chatbot kodları repoya eklendiğinde yalnızca "
        "`modules/modul4_tab.py` içindeki `render(db_path)` fonksiyonunu güncellemek "
        "ve `MODUL_DURUMU = 'Aktif'` yapmak yeterlidir."
    )

    with st.expander("📋 Modül 4 Alt Görevleri ve Entegrasyon Sözleşmesi", expanded=True):
        st.markdown(
            """
            | Görev | Sorumlu | Beklenen Çıktı |
            |---|---|---|
            | **Çekirdek 1** | Fırat Can Karakoç | Streamlit mesajlaşma ekranı (`st.chat_input`) ve temel akış |
            | **Çekirdek 2** | Nevra Esen | Kullanıcı mesajından `Randevu Al` / `İptal Et` niyetini anlama |
            | **Çekirdek 3** | Mihriban Üçkuyulu | Mesaj içinden bölüm ve saat bilgisini ayıklayıp işleme alma |
            | *Bonus 1* | Emir Hamurcu | Randevuya 24 saat kala gönderilecek teyit mesajı simülasyonu |
            | *Bonus 2* | Emir Hamurcu | Hastanın `Evet/Hayır` yanıtına göre randevu durumunu güncelleme |
            | *Bonus 3* | İlhan Derin Dinçer | Anlaşılmayan veya eksik mesajlarda yönlendirici diyaloglar |
            """
        )

    st.caption(
        f"Bağlı veritabanı yolu: `{db_path.name}` "
        "(Chatbot entegrasyonunda `st.session_state` üzerinden sohbet geçmişi tutulabilir.)"
    )
