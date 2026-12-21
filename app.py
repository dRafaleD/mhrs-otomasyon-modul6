"""MHRS Projesi — Ana Streamlit Uygulama Çatısı (app.py).

Modül 6: Sistem Mimarisi, Entegrasyon ve Yönetim Paneli
Çekirdek 1 Sorumlusu: Eren Erdoğan

Bu dosya tüm 6 modülü tek bir Streamlit arayüzünde sekmeler (`st.tabs`)
halinde toplar. Her sekme hata izolasyonu (`try/except`) ile çalıştırılır;
böylece Bağımsızlık İlkesi gereği bir modüldeki hata diğer modülleri
çökertmez.

Çalıştırma:
    streamlit run app.py
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Callable

import streamlit as st

from modules import (
    modul1_tab,
    modul2_tab,
    modul3_tab,
    modul4_tab,
    modul5_tab,
    modul6_tab,
)
from modules.db_utils import get_db_path, sistem_ozeti_getir

# ---------------------------------------------------------------------------
# Sayfa Yapılandırması
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MHRS Akıllı Randevu & Otomasyon Sistemi",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Modül kayıt defteri: Sekme etiketi, modül nesnesi ve entegrasyon sorumlusu
MODUL_KAYITLARI = [
    {
        "etiket": "📊 Modül 1: Veri Yönetimi",
        "kisa_ad": "Modül 1 (Veri)",
        "modul": modul1_tab,
        "entegrasyon": "Sedef Elmas (Çekirdek 2)",
    },
    {
        "etiket": "🩺 Modül 2: AI Triyaj",
        "kisa_ad": "Modül 2 (Triyaj)",
        "modul": modul2_tab,
        "entegrasyon": "Sedef Elmas (Çekirdek 2)",
    },
    {
        "etiket": "📈 Modül 3: No-Show Tahmini",
        "kisa_ad": "Modül 3 (No-Show)",
        "modul": modul3_tab,
        "entegrasyon": "Sedef Elmas (Çekirdek 2)",
    },
    {
        "etiket": "💬 Modül 4: Chatbot",
        "kisa_ad": "Modül 4 (Chatbot)",
        "modul": modul4_tab,
        "entegrasyon": "Kadir Can Yıldırım (Çekirdek 3)",
    },
    {
        "etiket": "🔄 Modül 5: İptal & Yedek Liste",
        "kisa_ad": "Modül 5 (Yedek Liste)",
        "modul": modul5_tab,
        "entegrasyon": "Kadir Can Yıldırım (Çekirdek 3)",
    },
    {
        "etiket": "🏛️ Modül 6: Yönetici Paneli",
        "kisa_ad": "Modül 6 (Yönetici)",
        "modul": modul6_tab,
        "entegrasyon": "Eren Erdoğan & Mustafa Hilal",
    },
]


def guvenli_modul_calistir(
    modul_adi: str,
    render_fn: Callable[[Path], None],
    db_path: Path,
) -> None:
    """Bir modülü hata izolasyonu ile çalıştırır (Bağımsızlık İlkesi)."""
    try:
        render_fn(db_path)
    except Exception as exc:  # noqa: BLE001
        st.error(
            f"**{modul_adi}** yüklenirken bir hata oluştu. "
            "Diğer modüller etkilenmeden çalışmaya devam eder."
        )
        with st.expander("Teknik Hata Detayı"):
            st.code(f"{type(exc).__name__}: {exc}\n\n{traceback.format_exc()}")


def kenar_cubugunu_ciz(db_path: Path) -> None:
    """Sol kenar çubuğunda sistem ve modül entegrasyon durumunu gösterir."""
    with st.sidebar:
        st.markdown("## 🏥 MHRS Otomasyon")
        st.caption("Yapay Zeka Destekli Otomasyon Dersi")
        st.divider()

        ozet = sistem_ozeti_getir(str(db_path))
        st.markdown("### 🗄️ Veri Altyapısı")
        if ozet["db_var"]:
            sayilar = ozet["tablo_sayilari"]
            st.success("SQLite veritabanı bağlı (`mhrs_modul1.db`)")
            st.caption(
                f"Hasta: **{sayilar.get('hastalar', 0):,}** • "
                f"Randevu: **{sayilar.get('randevular', 0):,}** • "
                f"Şikayet: **{sayilar.get('sikayetler', 0):,}**"
            )
            st.caption("🔒 KVKK Uyumlu (Anonim ID)")
        else:
            st.error("`mhrs_modul1.db` bulunamadı!")

        if st.button("🔄 Veriyi Yenile", width="stretch"):
            st.cache_data.clear()
            st.rerun()

        st.divider()
        st.markdown("### 🧩 Modül Entegrasyon Durumu")
        for kayit in MODUL_KAYITLARI:
            durum = getattr(kayit["modul"], "MODUL_DURUMU", "Bilinmiyor")
            ikon = "✅" if durum == "Aktif" else "⏳"
            st.markdown(f"{ikon} **{kayit['kisa_ad']}** — `{durum}`")

        st.divider()
        st.markdown("### 👥 Modül 6 Ekibi")
        st.caption(
            "**Çekirdek 1 (Ana Çatı):** Eren Erdoğan\n\n"
            "**Çekirdek 2 (Modül 1-2-3):** Sedef Elmas\n\n"
            "**Çekirdek 3 (Modül 4-5):** Kadir Can Yıldırım\n\n"
            "**Bonus 1 (Dashboard):** Mustafa Hilal\n\n"
            "**Üye:** Seyit Ahmet Yalçın"
        )


def main() -> None:
    """Ana Streamlit uygulamasını başlatır."""
    db_path = get_db_path()
    kenar_cubugunu_ciz(db_path)

    # Üst Başlık
    st.title("🏥 MHRS Akıllı Randevu ve Otomasyon Sistemi")
    st.markdown(
        "Tüm modülleri tek bir çatı altında toplayan merkezi yönetim ve "
        "entegrasyon arayüzü *(Modül 6 — Çekirdek 1)*."
    )

    # Tüm Modüller Sekmeler Halinde (st.tabs)
    sekme_etiketleri = [kayit["etiket"] for kayit in MODUL_KAYITLARI]
    sekmeler = st.tabs(sekme_etiketleri)

    for sekme, kayit in zip(sekmeler, MODUL_KAYITLARI):
        with sekme:
            guvenli_modul_calistir(
                modul_adi=kayit["kisa_ad"],
                render_fn=kayit["modul"].render,
                db_path=db_path,
            )


if __name__ == "__main__":
    main()
