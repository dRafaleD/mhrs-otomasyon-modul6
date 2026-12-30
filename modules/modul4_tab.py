"""Modül 4 Sekmesi: İletişim ve Diyalog Otomasyonu (Chatbot & 24 Saat Teyit).

Ortak sistem motoruna (`sistem_motoru.py`) doğrudan bağlıdır:
- Çekirdek 1: Streamlit mesajlaşma ekranı (`st.chat_input`) ve sohbet akışı
- Çekirdek 2: Doğal dilden 'Randevu Al', 'İptal Et', 'Teyit (Evet/Hayır/Gelemeyeceğim)' niyeti anlama
- Çekirdek 3: Mesaj içinden poliklinik ve saat (SS:DD) bilgisini ayıklayıp gerçek randevu oluşturma
- Bonus 1: Randevuya 24 saat kala gönderilecek teyit mesajı simülasyonu
- Bonus 2: Hastanın 'Evet / Gelemeyeceğim / İptal Et' yanıtına göre ortak randevu tablosunu
           anında güncelleme ve iptalde Modül 5 Yedek Liste teklif motorunu otomatik tetikleme
- Bonus 3: Anlaşılmayan veya eksik mesajlarda yönlendirici diyaloglar
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from modules.db_utils import tablo_yukle
from modules.sistem_motoru import (
    AKTIF_DURUMLAR,
    VARSAYILAN_TARIHLER,
    durumu_baslat,
    olay_kaydet,
    randevu_iptal_ve_teklif_olustur,
    randevu_olustur,
)

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Doğal dil ile randevu alma, iptal etme, 24 saat teyit ve Modül 5 otomatik yedek tetikleme."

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

    if kucuk in {"evet", "onaylıyorum", "onayla", "geleceğim", "gelecegim", "tamam", "tabii", "geliyorum"}:
        return "teyit_evet"
    if kucuk in {
        "hayır",
        "hayir",
        "gelemeyeceğim",
        "gelemeyecegim",
        "iptal",
        "iptal et",
        "vazgeçtim",
        "gelmeyeceğim",
    }:
        return "teyit_hayir"

    if any(k in kucuk for k in ["iptal", "vazgeç", "sildirmek", "sil", "gelemeyeceğim", "gelemeyecegim"]):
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


def _chat_state_hazirla(db_path: Path) -> None:
    durumu_baslat(db_path)
    if "m4_mesajlar" not in st.session_state:
        st.session_state["m4_mesajlar"] = [
            {
                "role": "assistant",
                "content": (
                    "Merhaba! Ben **MHRS Akıllı Randevu Asistanı** 👋\n\n"
                    "Bana doğal dille yazabilirsiniz:\n"
                    "- *\"Kardiyoloji bölümüne saat 10:30'da randevu almak istiyorum\"*\n"
                    "- *\"Dahiliye randevumu iptal etmek istiyorum\"*\n"
                    "- Yukarıdaki **24 Saat Teyit Gönder** butonuna basıp **`Evet`** veya **`Gelemeyeceğim`** yazarak "
                    "**Modül 5 Yedek Liste** otomasyonunu anında tetikleyebilirsiniz."
                ),
            }
        ]
    st.session_state.setdefault("m4_teyit_bekleyen_rid", None)
    st.session_state.setdefault("m4_islemler", [])


def _aktif_randevu_getir(secili_rid: str | None) -> dict | None:
    df_r: pd.DataFrame = st.session_state["canli_randevular"]
    if df_r.empty:
        return None
    if secili_rid:
        m = df_r[df_r["randevu_id"] == secili_rid]
        if not m.empty:
            return m.iloc[0].to_dict()
    aktif = df_r[df_r["durum"].isin(AKTIF_DURUMLAR)]
    return aktif.iloc[0].to_dict() if not aktif.empty else None


def _yanit_uret(kullanici_mesaji: str, secili_rid: str | None, db_path: Path) -> str:
    niyet = niyet_analiz_et(kullanici_mesaji)
    bolum, saat = bolum_ve_saat_ayikla(kullanici_mesaji)
    hedef_rid = st.session_state.get("m4_teyit_bekleyen_rid") or secili_rid
    aktif = _aktif_randevu_getir(hedef_rid)

    # Bonus 2: 24 Saat Teyit Yanıtı (Evet / Gelemeyeceğim / Hayır / İptal Et)
    if st.session_state.get("m4_teyit_bekleyen_rid") and niyet in {"teyit_evet", "teyit_hayir", "iptal_et"} and aktif:
        rid = str(aktif["randevu_id"])
        st.session_state["m4_teyit_bekleyen_rid"] = None

        if niyet == "teyit_evet":
            df_r = st.session_state["canli_randevular"]
            df_r.loc[df_r["randevu_id"] == rid, "durum"] = "Teyit Edildi (Gelecek)"
            df_r.loc[df_r["randevu_id"] == rid, "onay_durumu"] = "Chatbot 24s Teyit Edildi"
            st.session_state["canli_randevular"] = df_r
            olay_kaydet("Modül 4 (Chatbot)", f"{rid} ({aktif['poliklinik']} {aktif['saat']}) 24 saat teyidiyle onaylandı.")
            st.session_state["m4_islemler"].insert(
                0,
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "24s Teyit → Evet",
                    "Detay": f"{rid} ({aktif['poliklinik']} {aktif['saat']}) onaylandı",
                },
            )
            return (
                f"✅ Teşekkürler! **{rid}** numaralı **{aktif['poliklinik']}** "
                f"({aktif['randevu_tarihi']} {aktif['saat']}) randevunuz **Teyit Edildi (Gelecek)** olarak güncellendi."
            )

        # Gelemeyeceğim / Hayır / İptal Et → GERÇEK İPTAL + MODÜL 5 TETİKLEME!
        sonuc = randevu_iptal_ve_teklif_olustur(
            rid, kaynak="Chatbot (Modül 4)", db_path=db_path, otomatik_ata=False
        )
        st.session_state["m4_islemler"].insert(
            0,
            {
                "Zaman": datetime.now().strftime("%H:%M:%S"),
                "İşlem": "24s Teyit → İptal",
                "Detay": f"{rid} iptal edildi → Modül 5 tetiklendi",
            },
        )
        return (
            f"🔄 Anlaşıldı. **{rid}** numaralı **{aktif['poliklinik']}** ({aktif['randevu_tarihi']} {aktif['saat']}) "
            "randevunuz **anında iptal edildi**.\n\n"
            f"⚡ **Modül 5 (Yedek Liste) Otomatik Tetiklendi:**  \n{sonuc['mesaj']}\n\n"
            "👉 **🔄 Modül 5: İptal & Yedek Liste** sekmesinden yedek hastanın onayını verebilirsiniz!"
        )

    if niyet == "selamlama":
        return "Merhaba! Size randevu **alma**, **iptal etme** veya **24 saat teyit** işlemlerinde yardımcı olabilirim. Hangi bölüm için işlem yapmak istersiniz?"

    if niyet == "yardim":
        return (
            "Şu doğal dil komutlarını kullanabilirsiniz:\n"
            "- **Randevu almak için:** `Kardiyoloji için saat 10:30 randevu al`\n"
            "- **İptal etmek için:** `Randevumu iptal et` veya `Gelemeyeceğim`\n"
            "- **Teyit yanıtı için:** `Evet` veya `Gelemeyeceğim`"
        )

    if niyet == "randevu_al":
        if bolum and saat:
            from modules.sistem_motoru import bos_slotlari_getir

            slotlar = bos_slotlari_getir(bolum, VARSAYILAN_TARIHLER[0], db_path)
            musait = slotlar[slotlar["musait_mi"]] if not slotlar.empty else pd.DataFrame()
            saat_eslesme = musait[musait["saat"] == saat] if not musait.empty else pd.DataFrame()

            if not saat_eslesme.empty:
                secilen = saat_eslesme.iloc[0]
                dok_id = str(secilen["doktor_id"])
                dok_adi = str(secilen["doktor"])
                secilen_saat = saat
                ek_bilgi = ""
            elif not musait.empty:
                secilen = musait.iloc[0]
                dok_id = str(secilen["doktor_id"])
                dok_adi = str(secilen["doktor"])
                secilen_saat = str(secilen["saat"])
                ek_bilgi = f" *(İstediğiniz {saat} saati dolu/mesai dışı olduğu için en yakın boş saat olan **{secilen_saat}** seçildi.)*"
            else:
                df_dok = tablo_yukle("doktorlar", str(db_path))
                dok_eslesme = df_dok[df_dok["poliklinik"] == bolum]
                dok_id = str(dok_eslesme.iloc[0]["doktor_id"]) if not dok_eslesme.empty else "D001"
                dok_adi = str(dok_eslesme.iloc[0]["doktor_adi"]) if not dok_eslesme.empty else "Dr. Nöbetçi"
                secilen_saat = saat
                ek_bilgi = ""

            kayit = randevu_olustur(
                hasta_id="H00001",
                poliklinik=bolum,
                doktor_id=dok_id,
                doktor_adi=dok_adi,
                tarih_str=VARSAYILAN_TARIHLER[0],
                saat=secilen_saat,
                overbooking=False,
                kaynak="Chatbot (Modül 4)",
            )
            st.session_state["m4_islemler"].insert(
                0,
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "Randevu Al",
                    "Detay": f"{kayit['randevu_id']} — {bolum} {secilen_saat}",
                },
            )
            return (
                f"✅ **Niyet:** `Randevu Al` | **Bölüm:** `{bolum}` | **Saat:** `{secilen_saat}`\n\n"
                f"**{kayit['randevu_id']}** numaralı randevunuz oluşturuldu: **{dok_adi}** — "
                f"{kayit['randevu_tarihi']} **{secilen_saat}**!{ek_bilgi}"
            )

        eksik = []
        if not bolum:
            eksik.append("**bölüm** (örn: Kardiyoloji, Dahiliye, Göz)")
        if not saat:
            eksik.append("**saat** (örn: 10:30, 14:30)")
        return (
            f"📝 Randevu almak istediğinizi anladım ancak şu bilgiler eksik: {', '.join(eksik)}.\n\n"
            "Örnek: *\"Göz Hastalıkları için 11:30'da randevu al\"*"
        )

    if niyet in {"iptal_et", "teyit_hayir"}:
        if aktif and str(aktif["durum"]) in AKTIF_DURUMLAR:
            rid = str(aktif["randevu_id"])
            sonuc = randevu_iptal_ve_teklif_olustur(
                rid, kaynak="Chatbot (Modül 4)", db_path=db_path, otomatik_ata=False
            )
            st.session_state["m4_islemler"].insert(
                0,
                {
                    "Zaman": datetime.now().strftime("%H:%M:%S"),
                    "İşlem": "İptal Et → Modül 5",
                    "Detay": f"{rid} ({aktif['poliklinik']} {aktif['saat']})",
                },
            )
            return (
                f"🗑️ **Niyet:** `İptal Et` — **{rid}** ({aktif['poliklinik']} • {aktif['randevu_tarihi']} {aktif['saat']}) iptal edildi.\n\n"
                f"⚡ **Modül 5 (Yedek Liste) Otomatik Tetiklendi:**  \n{sonuc['mesaj']}"
            )
        return "Şu an iptal edilecek aktif bir randevu seçili değil. Yukarıdan aktif bir randevu seçebilirsiniz."

    return (
        "🤔 Mesajınızı tam olarak anlayamadım.\n\n"
        "Lütfen **yapmak istediğiniz işlemi**, **poliklinik adını** ve **saat bilgisini** yazın:\n"
        "- *\"Dahiliye bölümüne saat 09:30 randevu al\"*\n"
        "- *\"Randevumu iptal et\"* veya 24 saat teyit için *\"Evet\"* / *\"Gelemeyeceğim\"*"
    )


def render(db_path: Path) -> None:
    """Modül 4 (Chatbot) sekmesini çizer."""
    _chat_state_hazirla(db_path)

    st.subheader("💬 Modül 4: İletişim ve Diyalog Otomasyonu (Chatbot & 24s Teyit)")
    st.caption(
        "Doğal dil niyet analizi, bölüm/saat ayıklama, 24 saat kala teyit simülasyonu ve "
        "iptal anında Modül 5 Yedek Liste motorunu gerçek zamanlı tetikleme."
    )

    df_r: pd.DataFrame = st.session_state["canli_randevular"]
    aktif_df = df_r[df_r["durum"].isin(AKTIF_DURUMLAR)].head(25)

    secili_rid = None
    if not aktif_df.empty:
        rid_listesi = aktif_df["randevu_id"].tolist()
        son_rid = st.session_state.get("son_olusturulan_randevu_id")
        if son_rid and son_rid in rid_listesi and st.session_state.get("m4_son_senkron_rid") != son_rid:
            st.session_state["m4_secili_rid"] = son_rid
            st.session_state["m4_son_senkron_rid"] = son_rid
        elif st.session_state.get("m4_secili_rid") not in rid_listesi:
            st.session_state["m4_secili_rid"] = rid_listesi[0]
        varsayilan_idx = rid_listesi.index(st.session_state["m4_secili_rid"])

        with st.container(border=True):
            c1, c2, c3 = st.columns([2.2, 1, 1.1])
            with c1:
                secili_rid = st.selectbox(
                    "⏰ 24 Saat Teyit Gönderilecek Aktif Randevu *(Akıllı Randevu'dan aldıklarınız en üsttedir)*:",
                    options=rid_listesi,
                    index=varsayilan_idx,
                    format_func=lambda rid: (
                        f"{rid} — "
                        f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'poliklinik'].iloc[0]} | "
                        f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'doktor'].iloc[0]} | "
                        f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'randevu_tarihi'].iloc[0]} "
                        f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'saat'].iloc[0]} "
                        f"({aktif_df.loc[aktif_df['randevu_id'] == rid, 'hasta_id'].iloc[0]})"
                    ),
                    key="m4_secili_rid",
                )
            aktif_kayit = aktif_df[aktif_df["randevu_id"] == secili_rid].iloc[0]
            with c2:
                st.metric("Mevcut Durum", str(aktif_kayit["durum"]))
            with c3:
                st.write("")
                if st.button("📨 24s Teyit Gönder", type="primary", width="stretch", key="m4_teyit_btn"):
                    st.session_state["m4_teyit_bekleyen_rid"] = secili_rid
                    st.session_state["m4_mesajlar"].append(
                        {
                            "role": "assistant",
                            "content": (
                                f"🔔 **24 Saat Teyit Mesajı (`{secili_rid}`):**  \n"
                                f"*\"{aktif_kayit['randevu_tarihi']} günü saat **{aktif_kayit['saat']}**'te "
                                f"**{aktif_kayit['poliklinik']}** ({aktif_kayit['doktor']}) randevunuz var. "
                                "Gelecek misiniz? (**Evet** / **Gelemeyeceğim**)\"*"
                            ),
                        }
                    )
                    st.rerun()

    col_chat, col_log = st.columns([1.8, 1])
    with col_chat:
        st.markdown("#### Sohbet Akışı")
        chat_kutusu = st.container(height=360, border=True)
        with chat_kutusu:
            for msg in st.session_state["m4_mesajlar"]:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

        kullanici_girisi = st.chat_input(
            "Örn: Kardiyoloji bölümüne saat 10:30'da randevu al veya Gelemeyeceğim...",
            key="m4_chat_input",
        )
        if kullanici_girisi:
            st.session_state["m4_mesajlar"].append({"role": "user", "content": kullanici_girisi})
            cevap = _yanit_uret(kullanici_girisi, secili_rid, db_path)
            st.session_state["m4_mesajlar"].append({"role": "assistant", "content": cevap})
            st.rerun()

    with col_log:
        st.markdown("#### Hızlı Test Komutları")
        for idx, (etiket, komut) in enumerate(
            [
                ("📅 Kardiyoloji 10:30 Al", "Kardiyoloji bölümüne saat 10:30'da randevu al"),
                ("✅ Teyit: Evet", "Evet"),
                ("❌ Teyit: Gelemeyeceğim (İptal → Modül 5)", "Gelemeyeceğim"),
                ("🗑️ Aktif Randevuyu İptal Et", "Randevumu iptal etmek istiyorum"),
            ]
        ):
            if st.button(etiket, width="stretch", key=f"m4_quick_{idx}"):
                st.session_state["m4_mesajlar"].append({"role": "user", "content": komut})
                st.session_state["m4_mesajlar"].append(
                    {"role": "assistant", "content": _yanit_uret(komut, secili_rid, db_path)}
                )
                st.rerun()

        if st.button("🧹 Sohbeti Temizle", width="stretch", key="m4_clear"):
            st.session_state["m4_mesajlar"] = st.session_state["m4_mesajlar"][:1]
            st.session_state["m4_teyit_bekleyen_rid"] = None
            st.rerun()

        st.markdown("#### Sohbet İşlem Özeti")
        if st.session_state["m4_islemler"]:
            st.dataframe(pd.DataFrame(st.session_state["m4_islemler"]), width="stretch", hide_index=True)
        else:
            st.caption("Henüz sohbet üzerinden işlem yapılmadı.")
