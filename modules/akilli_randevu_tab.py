"""Akıllı Randevu Yönlendirme Sekmesi — Uçtan Uca Entegre Akış (Modül 1 → 2 → 3 → 4/5).

Hocanın ve proje dokümanının ana senaryosunu tek ekranda birleştirir:
1. Modül 1: Hasta profilini (yaş, şehir, kronik hastalık, no-show geçmişi) yükler.
2. Modül 2: Serbest metin şikayeti analiz eder; acilse Acil Servise yönlendirir,
            değilse doğru polikliniği ve 2 cümlelik doktor özetini üretir.
3. Modül 1 + 3: Önerilen polikliniğin gerçek doktor & boş çalışma saatlerini listeler,
                seçilen hasta + gün + hava durumu için Gelme Olasılığını hesaplar,
                risk yüksekse çifte randevu (overbooking) kararı verir.
4. Modül 4 / 5 / 6: Oluşturulan randevu anında Chatbot (teyit/iptal), Yedek Liste
                    ve Başhekim Paneli istatistiklerine canlı olarak yansır.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.db_utils import tablo_yukle
from modules.modul2_tab import triyaj_analiz_et, triyaj_modeli_getir
from modules.modul3_tab import HAVA_CARPANLARI, noshow_tahmin_et
from modules.sistem_motoru import (
    VARSAYILAN_TARIHLER,
    bos_slotlari_getir,
    durumu_baslat,
    hasta_profili_getir,
    randevu_olustur,
    tarih_bilgisi,
    yedek_listeye_ekle,
)

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Şikayet yaz → AI Triyaj → Gerçek boş doktor/saat → No-Show & Overbooking → Canlı Randevu."

HIZLI_SIKAYETLER = [
    (
        "🫀 PDF Örnek 1 (Kardiyoloji)",
        "Gözlerimde kararma var, merdiven çıkarken göğsüm sıkışıyor",
    ),
    (
        "🚨 PDF Örnek 2 (Acil Servis)",
        "Sol kolum uyuştu, şiddetli göğüs ağrım var",
    ),
    (
        "🦴 Ortopedi Örneği",
        "Dün merdivenden düşüp bileğimi burktum, çok şişti ve üzerine basamıyorum",
    ),
    (
        "👁️ Göz Örneği",
        "İki gündür uzağı bulanık görüyorum ve gözlerimde batma var",
    ),
]


@st.cache_data(ttl=120, show_spinner=False)
def _hasta_secenekleri_hazirla(db_str: str) -> tuple[list[str], dict[str, str]]:
    """1.000 hasta için selectbox etiketlerini bir kez O(1) sözlük olarak hazırlar."""
    df_ns = tablo_yukle("hasta_noshow_gecmisi", db_str)
    if df_ns.empty:
        return [], {}
    yuksek = df_ns[df_ns["no_show_sayisi"] >= 2]["hasta_id"].head(5).tolist()
    diger = [h for h in df_ns["hasta_id"].tolist() if h not in yuksek]
    sirali = yuksek + diger
    etiketler = {
        str(r.hasta_id): (
            f"{r.hasta_id} • {int(r.yas)} yaş, {r.cinsiyet} | "
            f"No-Show: {int(r.no_show_sayisi)}/{int(r.toplam_randevu_24ay)} ({r.no_show_risk_sinifi})"
        )
        for r in df_ns.itertuples(index=False)
    }
    return sirali, etiketler


def render(db_path: Path) -> None:
    """Uçtan uca 1 → 2 → 3 → 4/5 Akıllı Randevu Yönlendirme akışını çizer."""
    durumu_baslat(db_path)
    db_str = str(db_path)

    st.subheader("🎯 Akıllı Randevu Yönlendirme (Uçtan Uca Modül 1 → 2 → 3 → 4 → 5)")
    st.caption(
        "Hastanın şikayetinden başlayarak doğru polikliniğe, gerçek boş doktor saatine ve "
        "no-show riskine göre akıllı randevu oluşturan merkezi otomasyon akışı."
    )

    sirali_hastalar, hasta_etiketleri = _hasta_secenekleri_hazirla(db_str)
    if not sirali_hastalar:
        st.error("Veritabanı tabloları okunamadı (`mhrs_modul1.db`).")
        return

    # =========================================================================
    # ADIM 1: HASTA PROFİLİ (MODÜL 1)
    # =========================================================================
    with st.container(border=True):
        st.markdown("### 1️⃣ Adım — Hasta Profili *(Modül 1: Veri Altyapısı)*")

        col_h1, col_h2 = st.columns([1.4, 2.2])
        with col_h1:
            secilen_hasta = st.selectbox(
                "Hasta Seçin (KVKK Anonim ID):",
                options=sirali_hastalar,
                format_func=lambda hid: hasta_etiketleri.get(hid, hid),
                key="akilli_hasta_id",
            )

        profil = hasta_profili_getir(secilen_hasta, db_path)
        with col_h2:
            p1, p2, p3, p4 = st.columns(4)
            p1.metric("Yaş / Cinsiyet", f"{profil['yas']} / {profil['cinsiyet']}")
            p2.metric("Konum (İl)", profil["sehir"])
            p3.metric(
                "Geçmiş No-Show",
                f"{profil['no_show_sayisi']} / {profil['toplam_randevu_24ay']}",
                profil["no_show_risk_sinifi"],
                delta_color="off",
            )
            p4.metric("Aciliyet Katsayısı", f"{profil['aciliyet_katsayisi']:.2f}x")
            st.caption(
                f"Kronik Hastalık: **{profil['kronik_hastalik']}** • "
                f"Tercih Dilimi: **{profil['tercih_zaman']}** • "
                f"En Sık Branş: **{profil['en_sik_poliklinik']}**"
            )

    # =========================================================================
    # ADIM 2: ŞİKAYET & AI TRİYAJ (MODÜL 2)
    # =========================================================================
    with st.container(border=True):
        st.markdown("### 2️⃣ Adım — Şikayetinizi Yazın *(Modül 2: AI Triyaj)*")

        st.caption("Hızlı sunum örnekleri (tek tıkla doldurur):")
        btn_cols = st.columns(len(HIZLI_SIKAYETLER))
        for idx, (etiket, metin) in enumerate(HIZLI_SIKAYETLER):
            if btn_cols[idx].button(etiket, width="stretch", key=f"akilli_preset_{idx}"):
                st.session_state["akilli_sikayet_metni"] = metin
                st.session_state["akilli_otomatik_calistir"] = True
                st.rerun()

        if "akilli_sikayet_metni" not in st.session_state:
            st.session_state["akilli_sikayet_metni"] = HIZLI_SIKAYETLER[0][1]

        sikayet = st.text_area(
            "Hasta şikayetini doğal dille yazın:",
            height=90,
            key="akilli_sikayet_metni",
            placeholder="Örn: Gözlerimde kararma var, merdiven çıkarken göğsüm sıkışıyor...",
        )

        analiz_tiklandi = st.button(
            "🔍 Şikayeti Analiz Et ve Uygun Randevuları Getir",
            type="primary",
            width="stretch",
            key="akilli_analiz_btn",
        )

        if analiz_tiklandi or st.session_state.pop("akilli_otomatik_calistir", False):
            if not sikayet.strip():
                st.warning("Lütfen şikayet metni girin.")
            else:
                model, _ = triyaj_modeli_getir(db_str)
                st.session_state["akilli_triyaj_sonuc"] = triyaj_analiz_et(
                    sikayet, model, profil["yas"], profil["cinsiyet"]
                )
                st.session_state["akilli_triyaj_hasta"] = secilen_hasta
                st.session_state["akilli_son_onay"] = None

        sonuc = st.session_state.get("akilli_triyaj_sonuc")
        if sonuc:
            if sonuc["acil_mi"]:
                st.error(
                    "🚨 **ACİL DURUM TESPİT EDİLDİ! Lütfen randevu beklemeyin, en yakın Acil Servise gidin veya 112'yi arayın!**\n\n"
                    f"Tetiklenen kritik semptom: `{', '.join(sonuc['acil_kelimeler'])}`"
                )
                st.info(f"📝 **Acil Servis Doktor Özeti (Bonus 1):** {sonuc['iki_cumle_ozet']}")
                st.warning(
                    "⛔ Acil vaka tespit edildiği için rutin poliklinik randevu adımı güvenlik gereği devre dışı bırakıldı."
                )
                return

            c_t1, c_t2 = st.columns([1.3, 1.7])
            with c_t1:
                st.success(
                    f"✅ Önerilen Poliklinik: **{sonuc['oneri_poliklinik']}** "
                    f"(Güven: **%{sonuc['guven_yuzde']:.1f}**)"
                )
                if sonuc["filtre_notu"]:
                    st.info(f"ℹ️ {sonuc['filtre_notu']}")
            with c_t2:
                st.info(f"📝 **Doktor İçin 2 Cümlelik Özet:** {sonuc['iki_cumle_ozet']}")

    if not sonuc:
        st.info("👆 Devam etmek için yukarıdaki **Şikayeti Analiz Et** butonuna basın.")
        return

    # =========================================================================
    # ADIM 3: GERÇEK DOKTOR & BOŞ SAATLER (MODÜL 1) + NO-SHOW KARARI (MODÜL 3)
    # =========================================================================
    poliklinik = sonuc["oneri_poliklinik"]
    with st.container(border=True):
        st.markdown(
            f"### 3️⃣ Adım — `{poliklinik}` Uygun Doktor, Boş Saat & No-Show Analizi "
            "*(Modül 1 + Modül 3)*"
        )

        f1, f2, f3 = st.columns(3)
        with f1:
            secilen_tarih = st.selectbox(
                "Randevu Tarihi (Hafta İçi Takvim):",
                options=VARSAYILAN_TARIHLER,
                format_func=lambda t: f"{t} ({tarih_bilgisi(t)[1]})",
                key="akilli_tarih",
            )
        with f2:
            secilen_hava = st.selectbox(
                "Tahmini Hava Durumu (Modül 3):",
                options=list(HAVA_CARPANLARI.keys()),
                index=2,  # Yağmurlu varsayılan -> PDF örneğini hemen gösterir
                key="akilli_hava",
            )
        with f3:
            secilen_model = st.selectbox(
                "No-Show ML Modeli:",
                options=["RandomForest", "LogisticRegression"],
                key="akilli_model",
            )

        _, gun_adi = tarih_bilgisi(secilen_tarih)
        slotlar = bos_slotlari_getir(poliklinik, secilen_tarih, db_path)

        if slotlar.empty:
            st.warning(f"{secilen_tarih} tarihinde {poliklinik} için aktif çalışma saati bulunamadı.")
            return

        musait_slotlar = slotlar[slotlar["musait_mi"]].reset_index(drop=True)
        blok_kat = str(slotlar.iloc[0]["blok_kat"])

        # Modül 3: Seçilen hasta + gün + hava durumu için canlı Gelme Olasılığı
        ozellik = {
            "yas": float(profil["yas"]),
            "cinsiyet_kod": 1.0 if profil["cinsiyet"] == "K" else 0.0,
            "toplam_randevu_24ay": float(profil["toplam_randevu_24ay"]),
            "zamaninda_iptal": float(profil["zamaninda_iptal"]),
            "no_show_sayisi": float(profil["no_show_sayisi"]),
            "son_12_ay_no_show": float(profil["son_12_ay_no_show"]),
            "no_show_orani": float(profil["no_show_orani"]),
            "kronik_hastalik_sayisi": float(profil["kronik_hastalik_sayisi"]),
        }
        tahmin = noshow_tahmin_et(ozellik, secilen_model, secilen_hava, gun_adi, db_str)

        s_col, r_col = st.columns([1.4, 1])
        with s_col:
            st.markdown(
                f"##### 📅 {poliklinik} Çalışma Takvimi — `{blok_kat}` "
                f"(**{len(musait_slotlar)}/{len(slotlar)}** slot müsait)"
            )
            st.dataframe(
                slotlar[["doktor", "saat", "zaman_dilimi", "slot_durumu", "mevcut_hasta"]],
                width="stretch",
                hide_index=True,
                height=230,
            )

        with r_col:
            st.markdown("##### 📈 Modül 3: Akıllı Çizelgeleme Kararı")
            k1, k2 = st.columns(2)
            k1.metric("Gelme Olasılığı", f"%{tahmin['gelme_olasiligi']}")
            k2.metric(
                "Gelmeme Riski",
                f"%{tahmin['gelmeme_riski']}",
                f"{tahmin['dinamik_ek']:+d} ({gun_adi})",
                delta_color="inverse",
            )
            st.progress(int(round(tahmin["gelmeme_riski"])))

            if tahmin["overbooking"]:
                st.error(
                    "⚡ **Çifte Randevu (Overbooking) Aktif!**\n\n"
                    f"Hastanın gelme olasılığı **%{tahmin['gelme_olasiligi']}** olduğu için "
                    "doktorun boş kalmaması adına bu saate **esnek yedek kontenjan** açılacaktır."
                )
            elif tahmin["gelmeme_riski"] >= 40:
                st.warning(
                    "⚠️ **Orta Risk:** Randevudan 24 saat önce Modül 4 Chatbot ile "
                    "otomatik teyit mesajı gönderilecektir."
                )
            else:
                st.success(
                    f"✅ **Düşük Risk:** Standart tekli randevu onayı uygundur "
                    f"(Gelme olasılığı **%{tahmin['gelme_olasiligi']}**)."
                )

        st.divider()

        # Randevu Onaylama veya Yedek Listeye Katılma
        if not musait_slotlar.empty:
            slot_anahtarlar = [
                f"{row['doktor_id']}|{row['saat']}"
                for _, row in musait_slotlar.iterrows()
            ]
            slot_etiketler = {
                f"{row['doktor_id']}|{row['saat']}": f"{row['saat']} — {row['doktor']} ({row['zaman_dilimi']})"
                for _, row in musait_slotlar.iterrows()
            }
            secilen_anahtar = st.selectbox(
                "Uygun doktor ve saati seçin:",
                options=slot_anahtarlar,
                format_func=lambda k: slot_etiketler[k],
                key=f"akilli_slot_{poliklinik}_{secilen_tarih}_{len(slot_anahtarlar)}",
            )
            secilen_idx = slot_anahtarlar.index(secilen_anahtar)
            secilen_satir = musait_slotlar.iloc[secilen_idx]

            b1, b2 = st.columns([1.4, 1])
            with b1:
                if st.button(
                    "✅ Randevuyu Onayla ve Sisteme Kaydet",
                    type="primary",
                    width="stretch",
                    key="akilli_onayla_btn",
                ):
                    kayit = randevu_olustur(
                        hasta_id=secilen_hasta,
                        poliklinik=poliklinik,
                        doktor_id=str(secilen_satir["doktor_id"]),
                        doktor_adi=str(secilen_satir["doktor"]),
                        tarih_str=secilen_tarih,
                        saat=str(secilen_satir["saat"]),
                        overbooking=tahmin["overbooking"],
                        kaynak="Akıllı Randevu (1→2→3)",
                    )
                    st.session_state["akilli_son_onay"] = kayit
                    st.rerun()
            with b2:
                if st.button(
                    "⏳ Yedek Listeye Kaydol (Modül 5)",
                    width="stretch",
                    key="akilli_yedek_btn",
                ):
                    yedek_listeye_ekle(
                        hasta_id=secilen_hasta,
                        poliklinik=poliklinik,
                        aciliyet_etiketi=sonuc["aciliyet_etiketi"],
                        aciliyet_skoru=sonuc["aciliyet_skoru"] * profil["aciliyet_katsayisi"],
                        db_path=db_path,
                    )
                    st.success(
                        f"⏳ `{secilen_hasta}` ({profil['sehir']}) hastası **{poliklinik}** "
                        "yedek listesine eklendi! **Modül 5** sekmesinden takip edebilirsiniz."
                    )
        else:
            st.warning(
                f"{secilen_tarih} tarihinde **{poliklinik}** için tüm saatler dolu. "
                "Aşağıdaki butonla **Modül 5 Yedek Listesine** kaydolabilirsiniz."
            )
            if st.button("⏳ Yedek Listeye Kaydol (Modül 5)", type="primary", key="akilli_dolu_yedek_btn"):
                yedek_listeye_ekle(
                    hasta_id=secilen_hasta,
                    poliklinik=poliklinik,
                    aciliyet_etiketi=sonuc["aciliyet_etiketi"],
                    aciliyet_skoru=sonuc["aciliyet_skoru"] * profil["aciliyet_katsayisi"],
                    db_path=db_path,
                )
                st.success(f"⏳ `{secilen_hasta}` yedek listeye eklendi!")

        son_onay = st.session_state.get("akilli_son_onay")
        if son_onay:
            ek_not = (
                " ⚡ **Çifte randevu (overbooking)** olarak işaretlendi (+1 kurtarma)."
                if son_onay["overbooking"]
                else ""
            )
            st.success(
                f"🎉 **Randevu Oluşturuldu: `{son_onay['randevu_id']}`**\n\n"
                f"**Hasta:** `{son_onay['hasta_id']}` • **Poliklinik:** {son_onay['poliklinik']} • "
                f"**Doktor:** {son_onay['doktor']} • **Tarih/Saat:** {son_onay['randevu_tarihi']} {son_onay['saat']}.{ek_not}\n\n"
                "👉 Şimdi **💬 Modül 4: Chatbot** sekmesine geçip bu randevuya 24 saat teyit gönderebilir, "
                "iptal ederseniz **🔄 Modül 5: Yedek Liste** üzerinden sıradaki hastaya aktarıldığını ve "
                "**🏛️ Modül 6: Başhekim Paneli** sayacının arttığını canlı görebilirsiniz!"
            )
