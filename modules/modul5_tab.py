"""Modül 5 Sekmesi: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu.

Ortak sistem motoruna (`sistem_motoru.py`) doğrudan bağlıdır:
- Çekirdek 1: Yedek liste tablosu ve 'Randevuyu İptal Et' butonu tetikleyicisi
- Çekirdek 2: İptal olan randevuyu en uygun yedek hastaya atama (Modül 4 iptalleri dahil)
- Çekirdek 3: Yedek liste, onay bekleyen teklifler ve atama sonuçlarını Streamlit'te gösterme
- Bonus 1: Şikayet aciliyeti + konum (şehir/il uyumu) + bekleme süresine göre akıllı sıralama
- Bonus 2: 'Yarın 14:00 için boş randevu oluştu, onaylıyor musunuz?' bildirimi ve ilk onaylayana atama
- Bonus 3: Hangi iptalin kime aktarıldığını tarih/saat ile tutan log (kayıt) tablosu
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from modules.sistem_motoru import (
    AKTIF_DURUMLAR,
    durumu_baslat,
    randevu_iptal_ve_teklif_olustur,
    teklifi_yanitla,
)

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Aciliyet + konum + bekleme sıralı yedek liste, onaylı teklif akışı ve tarih/saatli loglar."


def render(db_path: Path) -> None:
    """Modül 5 (İptal & Yedek Liste) sekmesini çizer."""
    durumu_baslat(db_path)

    st.subheader("🔄 Modül 5: İptal, Akıllı Sıra ve Yedek Liste Otomasyonu")
    st.caption(
        "İptal edilen randevuları anında yakalar; şikayet aciliyeti, konum (şehir) ve bekleme süresine göre "
        "en uygun yedek hastaya onay bildirimi gönderip ilk onaylayana atar."
    )

    df_r: pd.DataFrame = st.session_state["canli_randevular"]
    aktif_df = df_r[df_r["durum"].isin(AKTIF_DURUMLAR)].head(25)
    yedek_df: pd.DataFrame = st.session_state["canli_yedek_liste"]
    teklifler: list[dict] = st.session_state["aktif_teklifler"]
    loglar: list[dict] = st.session_state["atama_loglari"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("İzlenen Aktif Randevu", f"{len(aktif_df)}")
    m2.metric("Yedek Listedeki Hasta", f"{len(yedek_df)}")
    m3.metric("Onay Bekleyen Teklif", f"{len(teklifler)}")
    m4.metric("Kurtarılan (Atanan)", f"{st.session_state['canli_kurtarilan_yedek']}")

    son_bildirim = st.session_state.get("son_teklif_bildirimi")
    if son_bildirim:
        tip, metin = son_bildirim
        if tip == "success":
            st.success(metin)
        elif tip == "warning":
            st.warning(metin)
        else:
            st.info(metin)

    # =========================================================================
    # ONAY BEKLEYEN YEDEK HASTA TEKLİFLERİ (Modül 4 veya Modül 5 iptallerinden)
    # =========================================================================
    if teklifler:
        st.markdown("### 📲 Onay Bekleyen Boş Slot Bildirimleri *(İlk Onaylayana Atanır)*")
        for teklif in list(teklifler):
            with st.container(border=True):
                st.markdown(teklif["bildirim_metni"])
                st.caption(
                    f"Teklif: `{teklif['teklif_id']}` • Randevu: `{teklif['randevu_id']}` • "
                    f"İptal Eden: `{teklif['iptal_eden']}` ({teklif['hedef_sehir']}) • "
                    f"Aday: `{teklif['aday_hasta_id']}` ({teklif['aday_sehir']} — {teklif['aday_aciliyet']}) • "
                    f"Skor: **{teklif['aday_skor']}** ({teklif['eslesme_detayi']})"
                )
                b_onay, b_red = st.columns(2)
                with b_onay:
                    if st.button(
                        f"✅ {teklif['aday_hasta_id']} Onaylıyor (Randevuyu Ata)",
                        type="primary",
                        width="stretch",
                        key=f"m5_onay_{teklif['teklif_id']}",
                    ):
                        teklifi_yanitla(teklif["teklif_id"], onaylandi=True, db_path=db_path)
                        st.rerun()
                with b_red:
                    if st.button(
                        f"❌ {teklif['aday_hasta_id']} Reddetti (Sıradakine Geç)",
                        width="stretch",
                        key=f"m5_red_{teklif['teklif_id']}",
                    ):
                        teklifi_yanitla(teklif["teklif_id"], onaylandi=False, db_path=db_path)
                        st.rerun()

    st.divider()

    # =========================================================================
    # ÇEKİRDEK 1 & 2: RANDEVUYU İPTAL ET TETİKLEYİCİSİ
    # =========================================================================
    st.markdown("#### 🚫 Randevu İptal Tetikleyicisi")
    if not aktif_df.empty:
        rid_listesi = aktif_df["randevu_id"].tolist()
        son_rid = st.session_state.get("son_olusturulan_randevu_id")
        if son_rid and son_rid in rid_listesi and st.session_state.get("m5_son_senkron_rid") != son_rid:
            st.session_state["m5_secilen_rid"] = son_rid
            st.session_state["m5_son_senkron_rid"] = son_rid
        elif st.session_state.get("m5_secilen_rid") not in rid_listesi:
            st.session_state["m5_secilen_rid"] = rid_listesi[0]
        varsayilan_idx = rid_listesi.index(st.session_state["m5_secilen_rid"])

        c_sol, c_mod, c_btn = st.columns([2.2, 1.1, 1.1])
        with c_sol:
            secilen_rid = st.selectbox(
                "İptal edilecek aktif randevuyu seçin:",
                options=rid_listesi,
                index=varsayilan_idx,
                format_func=lambda rid: (
                    f"{rid} — "
                    f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'poliklinik'].iloc[0]} | "
                    f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'hasta_id'].iloc[0]} | "
                    f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'randevu_tarihi'].iloc[0]} "
                    f"{aktif_df.loc[aktif_df['randevu_id'] == rid, 'saat'].iloc[0]}"
                ),
                key="m5_secilen_rid",
            )
        with c_mod:
            atama_modu = st.radio(
                "Atama Şekli:",
                options=["📲 Onay Teklifi Gönder", "⚡ Anında Otomatik Ata"],
                key="m5_atama_modu",
            )
        with c_btn:
            st.write("")
            st.write("")
            if st.button("🚫 Randevuyu İptal Et", type="primary", width="stretch", key="m5_iptal_btn"):
                randevu_iptal_ve_teklif_olustur(
                    secilen_rid,
                    kaynak="Modül 5 Paneli",
                    db_path=db_path,
                    otomatik_ata=("Anında" in atama_modu),
                )
                st.rerun()

    tab_a, tab_b, tab_c = st.tabs(
        [
            "⏳ Akıllı Yedek Liste (Aciliyet + Konum + Bekleme)",
            "📅 Aktif Randevular",
            f"📜 Atama Logları ({len(loglar)})",
        ]
    )
    with tab_a:
        st.caption(
            "Skorlama formülü: `Poliklinik Uyumu (+50) + (Etkin Aciliyet × 10) + Aynı Şehir/Konum (+15) + (Bekleme Saati × 0.4)`"
        )
        if yedek_df.empty:
            st.info("Yedek listede bekleyen hasta kalmadı.")
        else:
            st.dataframe(
                yedek_df[
                    [
                        "hasta_id",
                        "poliklinik",
                        "sehir",
                        "aciliyet_etiketi",
                        "aciliyet_skoru",
                        "bekleme_saat",
                        "oncelik_puani",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )

    with tab_b:
        st.dataframe(
            aktif_df[
                ["randevu_id", "hasta_id", "poliklinik", "doktor", "randevu_tarihi", "saat", "durum", "kaynak"]
            ],
            width="stretch",
            hide_index=True,
        )

    with tab_c:
        if not loglar:
            st.info("Henüz işlem kaydı yok. Modül 4'ten veya yukarıdan bir randevu iptal ederek deneyebilirsiniz.")
        else:
            st.dataframe(pd.DataFrame(loglar), width="stretch", hide_index=True)
