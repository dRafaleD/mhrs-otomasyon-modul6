"""MHRS Projesi — Ana Streamlit Uygulama Çatısı (app.py).

Modül 6: Sistem Mimarisi, Entegrasyon ve Yönetim Paneli
Çekirdek 1 Sorumlusu: Eren Erdoğan

Bu dosya tüm 6 modülü ve uçtan uca entegre Akıllı Randevu (1→2→3→4→5)
akışını tek bir Streamlit arayüzünde sekmeler (`st.tabs`) halinde toplar.
Her sekme hata izolasyonu (`try/except`) ile çalıştırılır; böylece
Bağımsızlık İlkesi gereği bir modüldeki hata diğer modülleri çökertmez.

Çalıştırma:
    streamlit run app.py
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Callable

import streamlit as st

from modules import (
    akilli_randevu_tab,
    modul1_tab,
    modul2_tab,
    modul3_tab,
    modul4_tab,
    modul5_tab,
    modul6_tab,
)
from modules.db_utils import get_db_path, sistem_ozeti_getir
from modules.sistem_motoru import durumu_baslat

# ---------------------------------------------------------------------------
# Sayfa Yapılandırması
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MHRS Akıllı Randevu & Otomasyon Sistemi",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Modül kayıt defteri: İlk sekme uçtan uca Akıllı Randevu akışı, ardından Modül 1–6
MODUL_KAYITLARI = [
    {
        "etiket": "🎯 Akıllı Randevu (1→2→3)",
        "kisa_ad": "Uçtan Uca Akış",
        "modul": akilli_randevu_tab,
        "entegrasyon": "Tüm Modüller (Entegre)",
    },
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
    """Sol kenar çubuğunda sistem, canlı otomasyon ve modül durumlarını gösterir."""
    with st.sidebar:
        st.markdown("## 🏥 MHRS Otomasyon")
        st.caption("Yapay Zeka Destekli Otomasyon Dersi")
        st.divider()

        ozet = sistem_ozeti_getir(str(db_path))
        st.markdown("### 🗄️ Veri Altyapısı")
        if ozet["db_var"]:
            sayilar = ozet["tablo_sayilari"]
            canli_r_sayisi = len(st.session_state.get("canli_randevular", []))
            st.success("SQLite veritabanı bağlı (`mhrs_modul1.db`)")
            st.caption(
                f"Hasta: **{sayilar.get('hastalar', 0):,}** • "
                f"Randevu: **{canli_r_sayisi:,}** • "
                f"Şikayet: **{sayilar.get('sikayetler', 0):,}**"
            )
            st.caption("🔒 KVKK Uyumlu (Anonim ID)")
        else:
            st.error("`mhrs_modul1.db` bulunamadı!")

        bekleyen_teklif = len(st.session_state.get("aktif_teklifler", []))
        kurtarilan = (
            st.session_state.get("canli_kurtarilan_yedek", 0)
            + st.session_state.get("canli_kurtarilan_overbooking", 0)
        )
        if bekleyen_teklif > 0:
            st.warning(f"📲 Modül 5'te **{bekleyen_teklif}** onay bekleyen yedek teklif var!")
        if kurtarilan > 0:
            st.info(f"🛡️ Bu oturumda **+{kurtarilan}** randevu AI ile kurtarıldı!")

        col_b1, col_b2 = st.columns(2)
        if col_b1.button("🔄 Yenile", width="stretch"):
            st.cache_data.clear()
            st.rerun()
        if col_b2.button("♻️ Demoyu Sıfırla", width="stretch"):
            st.session_state.clear()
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
    durumu_baslat(db_path)
    kenar_cubugunu_ciz(db_path)

    st.title("🏥 MHRS Akıllı Randevu ve Otomasyon Sistemi")
    st.markdown(
        "Şikayet analizinden uygun randevuya yönlendirme, no-show tahmini, chatbot teyit, "
        "akıllı yedek liste ve başhekim yönetim panelini tek çatıda birleştiren entegre otomasyon."
    )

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
