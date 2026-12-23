"""Modül 4 Sekmesi: İletişim ve Diyalog Otomasyonu (Chatbot).

İçerdiği Özellikler:
- Çekirdek 1: Streamlit üzerinde mesajlaşma ekranı (`st.chat_input`) ve temel akış
- Çekirdek 2: Kullanıcı mesajından 'Randevu Al', 'İptal Et', 'Teyit' niyetini anlama
- Çekirdek 3: Mesaj içinden bölüm (poliklinik) ve saat bilgisini ayıklayıp işleme alma
- Bonus 1: Randevuya 24 saat kala gönderilecek teyit mesajı simülasyonu
- Bonus 2: Hastanın 'Evet/Hayır' teyit yanıtına göre randevu durumunu güncelleme
- Bonus 3: Anlaşılmayan veya eksik mesajlarda kullanıcıyı yönlendiren diyaloglar
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Doğal dil ile randevu alma, iptal etme, bölüm/saat ayıklama ve 24 saat teyit otomasyonu."

BOLUM_ESANLAMLARI: dict[str, list[str]] = {
    "Kardiyoloji": ["kardiyoloji", "kalp"],
    "Dahiliye": ["dahiliye", "iç hastalıkları", "ic hastaliklari"],
    "Göz Hastalıkları": ["göz", "goz", "göz hastalıkları"],
    "Kulak Burun Boğaz": ["kbb", "kulak burun boğaz", "kulak", "boğaz", "burun"],
    "Ortopedi": ["ortopedi", "kemik", "eklem", "diz"],
    "Dermatoloji": ["dermatoloji", "cildiye", "cilt", "deri"],
    "Nöroloji": ["nöroloji", "noroloji", "sinir", "baş ağrısı"],
    "Gastroenteroloji": ["gastro", "gastroenteroloji", "mide", "sindirim"],
    "Göğüs Hastalıkları": ["göğüs", "gogus", "akciğer", "astım"],
    "Psikiyatri": ["psikiyatri", "ruh sağlığı", "psikoloji"],
    "Üroloji": ["üroloji", "uroloji", "böbrek", "idrar"],
    "Kadın Hastalıkları ve Doğum": ["kadın doğum", "kadın hastalıkları", "jinekoloji"],
}


def niyet_analiz_et(mesaj: str) -> str:
    """Kullanıcı mesajından temel niyeti (intent) belirler (Çekirdek 2)."""
    kucuk = mesaj.lower().strip()

    if kucuk in {"evet", "onaylıyorum", "onayla", "geleceğim", "gelecegim", "tamam", "tabii"}:
        return "teyit_evet"
    if kucuk in {"hayır", "hayir", "gelemeyeceğim", "gelemeyecegim", "iptal", "vazgeçtim"}:
        return "teyit_hayir"

    if any(k in kucuk for k in ["iptal", "vazgeç", "sildirmek", "sil", "gelemeyeceğim"]):
        return "iptal_et"
    if any(k in kucuk for k in ["randevu al", "randevu istiyorum", "muayene olmak", "randevu", "yer var mı", "almak istiyorum"]):
        return "randevu_al"
    if any(k in kucuk for k in ["merhaba", "selam", "iyi günler", "günaydın", "hey"]):
        return "selamlama"
    if any(k in kucuk for k in ["yardım", "nasıl", "ne yapabilirsin"]):
        return "yardim"
    return "bilinmiyor"


def bolum_ve_saat_ayikla(mesaj: str) -> tuple[str | None, str | None]:
    """Mesaj içinden poliklinik ve saat (SS:DD) bilgisini ayıklar (Çekirdek 3)."""
    kucuk = mesaj.lower()

    bulunan_bolum = None
    for bolum, kelimeler in BOLUM_ESANLAMLARI.items():
        if any(k in kucuk for k in kelimeler):
            bulunan_bolum = bolum
            break

    saat_eslesme = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", kucuk)
    bulunan_saat = None
    if saat_eslesme:
        bulunan_saat = f"{int(saat_eslesme.group(1)):02d}:{saat_eslesme.group(2)}"
    else:
        tek_saat = re.search(r"\bsaat\s+([01]?\d|2[0-3])\b", kucuk)
        if tek_saat:
            bulunan_saat = f"{int(tek_saat.group(1)):02d}:00"

    return bulunan_bolum, bulunan_saat


def _state_hazirla(db_path: Path) -> None:
    if "m4_mesajlar" not in st.session_state:
        st.session_state["m4_mesajlar"] = [
            {
                "role": "assistant",
                "content": (
                    "Merhaba! Ben **MHRS Akıllı Randevu Asistanı** 👋\n\n"
                    "Bana doğal dille yazabilirsiniz:\n"
                    "- *\"Kardiyoloji bölümüne saat 10:00'da randevu almak istiyorum\"*\n"
                    "- *\"Dahiliye randevumu iptal etmek istiyorum\"*\n"
                    "- Yukarıdaki simülasyondan 24 saat teyit mesajı gönderip **Evet / Hayır** ile yanıtlayabilirsiniz."
                ),
            }
        ]
    if "m4_teyit_bekleyen" not in st.session_state:
        df_r = tablo_yukle("randevular", str(db_path))
        if not df_r.empty:
            aday = df_r[df_r["durum"].isin(["Onaylandı", "Beklemede"])].head(1)
            if not aday.empty:
                r = aday.iloc[0]
                st.session_state["m4_aktif_randevu"] = {
                    "randevu_id": str(r["randevu_id"]),
                    "hasta_id": str(r["hasta_id"]),
                    "poliklinik": str(r["poliklinik"]),
                    "doktor": str(r["doktor"]),
                    "tarih": str(r["randevu_tarihi"]),
                    "saat": str(r["saat"]),
                    "durum": str(r["durum"]),
                }
        st.session_state["m4_teyit_bekleyen"] = False
    if "m4_islemler" not in st.session_state:
        st.session_state["m4_islemler"] = []


def _yanit_uret(kullanici_mesaji: str) -> str:
    niyet = niyet_analiz_et(kullanici_mesaji)
    bolum, saat = bolum_ve_saat_ayikla(kullanici_mesaji)
    aktif = st.session_state.get("m4_aktif_randevu")

    # Bonus 2: Teyit yanıtı (Evet / Hayır)
    if st.session_state.get("m4_teyit_bekleyen") and niyet in {"teyit_evet", "teyit_hayir"} and aktif:
        st.session_state["m4_teyit_bekleyen"] = False
        if niyet == "teyit_evet":
            aktif["durum"] = "Teyit Edildi (Gelecek)"
            st.session_state["m4_islemler"].append(
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "24s Teyit → Evet",
                    "Detay": f"{aktif['randevu_id']} ({aktif['poliklinik']} {aktif['saat']}) onaylandı",
                }
            )
            return (
                f"✅ Teşekkürler! **{aktif['randevu_id']}** numaralı "
                f"**{aktif['poliklinik']}** ({aktif['tarih']} {aktif['saat']}) randevunuz "
                "**Teyit Edildi (Gelecek)** olarak güncellendi."
            )
        else:
            aktif["durum"] = "İptal Edildi"
            st.session_state["m4_islemler"].append(
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "24s Teyit → Hayır",
                    "Detay": f"{aktif['randevu_id']} ({aktif['poliklinik']} {aktif['saat']}) iptal edildi",
                }
            )
            return (
                f"🔄 Anlaşıldı. **{aktif['randevu_id']}** numaralı randevunuz "
                "**İptal Edildi** olarak güncellendi ve boşalan slot yedek listeye aktarıldı."
            )

    if niyet == "selamlama":
        return "Merhaba! Size randevu **alma**, **iptal etme** veya **teyit** konularında yardımcı olabilirim. Hangi bölüm için işlem yapmak istersiniz?"

    if niyet == "yardim":
        return (
            "Şu komutları kullanabilirsiniz:\n"
            "- **Randevu almak için:** `Ortopedi için 14:00 randevu almak istiyorum`\n"
            "- **İptal etmek için:** `Kardiyoloji 10:00 randevumu iptal et`\n"
            "- **Teyit yanıtı için:** `Evet` veya `Hayır`"
        )

    if niyet == "randevu_al":
        if bolum and saat:
            st.session_state["m4_islemler"].append(
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "Randevu Al",
                    "Detay": f"{bolum} — {saat}",
                }
            )
            return (
                f"✅ **Niyet:** `Randevu Al` | **Bölüm:** `{bolum}` | **Saat:** `{saat}`\n\n"
                f"**{bolum}** polikliniğinde saat **{saat}** için ön randevu talebiniz oluşturuldu!"
            )
        eksik = []
        if not bolum:
            eksik.append("**bölüm** (örn: Kardiyoloji, Dahiliye, Göz)")
        if not saat:
            eksik.append("**saat** (örn: 10:00, 14:30)")
        return (
            f"📝 Randevu almak istediğinizi anladım, ancak şu bilgiler eksik: {', '.join(eksik)}.\n\n"
            "Örnek: *\"Göz Hastalıkları için 11:00'de randevu al\"*"
        )

    if niyet == "iptal_et":
        hedef_bolum = bolum or (aktif["poliklinik"] if aktif else "Belirtilmedi")
        hedef_saat = saat or (aktif["saat"] if aktif else "Belirtilmedi")
        if aktif and (bolum is None or bolum == aktif["poliklinik"]):
            aktif["durum"] = "İptal Edildi"
        st.session_state["m4_islemler"].append(
            {
                "Zaman": datetime.now().strftime("%H:%M:%S"),
                "İşlem": "İptal Et",
                "Detay": f"{hedef_bolum} — {hedef_saat}",
            }
        )
        return (
            f"🗑️ **Niyet:** `İptal Et` | **Bölüm:** `{hedef_bolum}` | **Saat:** `{hedef_saat}`\n\n"
            "Randevu iptal talebiniz işleme alındı. Boşalan kontenjan Modül 5 yedek listesine bildirildi."
        )

    # Bonus 3: Anlaşılmayan mesajlarda yönlendirici diyalog
    return (
        "🤔 Mesajınızı tam olarak anlayamadım.\n\n"
        "Lütfen **yapmak istediğiniz işlemi**, **poliklinik adını** ve **saat bilgisini** yazın:\n"
        "- *\"Dahiliye bölümüne saat 09:00 randevu al\"*\n"
        "- *\"KBB 13:30 randevumu iptal et\"*"
    )


def render(db_path: Path) -> None:
    """Modül 4 (Chatbot) sekmesini çizer."""
    st.subheader("💬 Modül 4: İletişim ve Diyalog Otomasyonu (Chatbot)")
    st.caption(
        "Doğal dil niyet analizi (Randevu Al / İptal Et), bölüm-saat ayıklama, "
        "24 saat teyit simülasyonu ve Evet/Hayır durum güncelleme."
    )

    _state_hazirla(db_path)

    # Bonus 1 & 2: 24 Saat Kala Teyit Simülasyonu Paneli
    aktif = st.session_state.get("m4_aktif_randevu")
    if aktif:
        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 1.2, 1])
            with c1:
                st.markdown(
                    f"**⏰ 24 Saat Kala Teyit Simülasyonu *(Bonus 1 & 2)***  \n"
                    f"Aktif Randevu: `{aktif['randevu_id']}` • **{aktif['poliklinik']}** "
                    f"({aktif['doktor']}) — {aktif['tarih']} {aktif['saat']}"
                )
            with c2:
                st.metric("Randevu Durumu", aktif["durum"])
            with c3:
                if st.button("📨 Teyit Mesajı Gönder", width="stretch", key="m4_teyit_btn"):
                    st.session_state["m4_teyit_bekleyen"] = True
                    st.session_state["m4_mesajlar"].append(
                        {
                            "role": "assistant",
                            "content": (
                                f"🔔 **24 Saat Hatırlatması:** {aktif['tarih']} günü saat **{aktif['saat']}**'daki "
                                f"**{aktif['poliklinik']}** ({aktif['doktor']}) randevunuza gelecek misiniz?\n\n"
                                "Lütfen sohbet kutusuna **`Evet`** veya **`Hayır`** yazın."
                            ),
                        }
                    )
                    st.rerun()

    # Çekirdek 1: Sohbet Ekranı
    col_chat, col_log = st.columns([1.8, 1])
    with col_chat:
        st.markdown("#### Sohbet Akışı")
        chat_kutusu = st.container(height=360, border=True)
        with chat_kutusu:
            for msg in st.session_state["m4_mesajlar"]:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

        kullanici_girisi = st.chat_input(
            "Örn: Kardiyoloji bölümüne saat 10:00'da randevu al...",
            key="m4_chat_input",
        )
        if kullanici_girisi:
            st.session_state["m4_mesajlar"].append({"role": "user", "content": kullanici_girisi})
            cevap = _yanit_uret(kullanici_girisi)
            st.session_state["m4_mesajlar"].append({"role": "assistant", "content": cevap})
            st.rerun()

    with col_log:
        st.markdown("#### Hızlı Test Komutları")
        for idx, (etiket, komut) in enumerate(
            [
                ("📅 Kardiyoloji 10:00 Al", "Kardiyoloji bölümüne saat 10:00'da randevu al"),
                ("🗑️ KBB İptal Et", "KBB 13:30 randevumu iptal et"),
                ("✅ Teyit: Evet", "Evet"),
                ("❌ Teyit: Hayır", "Hayır"),
            ]
        ):
            if st.button(etiket, width="stretch", key=f"m4_quick_{idx}"):
                st.session_state["m4_mesajlar"].append({"role": "user", "content": komut})
                st.session_state["m4_mesajlar"].append({"role": "assistant", "content": _yanit_uret(komut)})
                st.rerun()

        if st.button("🧹 Sohbeti Temizle", width="stretch", key="m4_clear"):
            st.session_state["m4_mesajlar"] = st.session_state["m4_mesajlar"][:1]
            st.session_state["m4_teyit_bekleyen"] = False
            st.rerun()

        st.markdown("#### İşlem Özeti")
        if st.session_state["m4_islemler"]:
            st.dataframe(pd.DataFrame(st.session_state["m4_islemler"]), width="stretch", hide_index=True)
        else:
            st.caption("Henüz sohbet üzerinden işlem yapılmadı.")
