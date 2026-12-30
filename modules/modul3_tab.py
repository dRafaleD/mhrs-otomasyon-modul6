"""Modül 3 Sekmesi: Akıllı Randevu Çizelgeleme ve No-Show Tahmini.

İçerdiği Özellikler:
- Çekirdek 1: RandomForest ve Logistic Regression modellerini eğitip karşılaştırma
- Çekirdek 2: Seçilen hasta için %0–100 'Gelmeme Riski' ve 'Gelme Olasılığı' yazdırma
- Çekirdek 3: Risk puanı hesaplama ekranı + PDF Somut Senaryo Simülatörü
- Bonus 1: Gelmeme riski %70+ (Gelme olasılığı <= %30) saatlere otomatik çifte randevu (overbooking) kuralı
- Bonus 2: Model tahmin başarısı (Accuracy, Precision, Recall, F1) grafikleri ve Karmaşıklık Matrisi
- Bonus 3: Hava durumu ve haftanın gününe göre risk puanını dinamik güncelleme
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from modules.db_utils import tablo_yukle
from modules.sistem_motoru import durumu_baslat

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "RandomForest/LogReg ile gelme olasılığı tahmini, çifte randevu (overbooking) kuralı ve metrik grafikleri."

HAVA_CARPANLARI: dict[str, int] = {
    "☀️ Açık / Güneşli": 0,
    "⛅ Parçalı Bulutlu": 2,
    "🌧️ Yağmurlu": 12,
    "❄️ Karlı / Buzlanma": 18,
    "🌬️ Fırtına / Aşırı Rüzgar": 14,
}

GUN_CARPANLARI: dict[str, int] = {
    "Pazartesi": 5,
    "Salı": 0,
    "Çarşamba": -2,
    "Perşembe": 0,
    "Cuma": 6,
}

FEATURE_COLS = [
    "yas",
    "cinsiyet_kod",
    "toplam_randevu_24ay",
    "zamaninda_iptal",
    "no_show_sayisi",
    "son_12_ay_no_show",
    "no_show_orani",
    "kronik_hastalik_sayisi",
]


@st.cache_resource(show_spinner=False)
def noshow_modelleri_getir(db_path_str: str) -> dict[str, Any]:
    """`randevular`, `hasta_noshow_gecmisi` ve `hastalar` verisiyle 2 model eğitir."""
    df_randevu = tablo_yukle("randevular", db_path_str)
    df_ns = tablo_yukle("hasta_noshow_gecmisi", db_path_str)
    df_hasta = tablo_yukle("hastalar", db_path_str)

    if df_randevu.empty or df_ns.empty or df_hasta.empty:
        return {}

    gecmis = df_randevu[df_randevu["durum"].isin(["Tamamlandı", "Gelmedi"])].copy()
    if gecmis.empty:
        return {}

    gecmis["hedef_gelmedi"] = (gecmis["durum"] == "Gelmedi").astype(int)

    veri = gecmis.merge(
        df_ns[
            [
                "hasta_id",
                "yas",
                "cinsiyet",
                "toplam_randevu_24ay",
                "zamaninda_iptal",
                "no_show_sayisi",
                "son_12_ay_no_show",
                "no_show_orani",
            ]
        ],
        on="hasta_id",
        how="left",
    ).merge(
        df_hasta[["hasta_id", "kronik_hastalik_sayisi"]],
        on="hasta_id",
        how="left",
    )

    veri["cinsiyet_kod"] = (veri["cinsiyet"] == "K").astype(int)
    veri[FEATURE_COLS] = veri[FEATURE_COLS].fillna(0)

    X = veri[FEATURE_COLS]
    y = veri["hedef_gelmedi"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    modeller = {
        "RandomForest": RandomForestClassifier(
            n_estimators=60, max_depth=6, random_state=42, class_weight="balanced"
        ),
        "LogisticRegression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
            ]
        ),
    }

    metrikler = {}
    cm_map = {}
    for ad, model in modeller.items():
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        metrikler[ad] = {
            "Accuracy": round(accuracy_score(y_test, pred) * 100, 1),
            "Precision": round(precision_score(y_test, pred, zero_division=0) * 100, 1),
            "Recall": round(recall_score(y_test, pred, zero_division=0) * 100, 1),
            "F1": round(f1_score(y_test, pred, zero_division=0) * 100, 1),
        }
        cm_map[ad] = confusion_matrix(y_test, pred)

    return {
        "modeller": modeller,
        "metrikler": metrikler,
        "cm": cm_map,
        "veri_sayisi": len(veri),
        "gelmedi_orani": round(float(y.mean()) * 100, 1),
        "df_ns": df_ns,
        "df_hasta": df_hasta,
    }


# Geriye dönük uyumluluk
_noshow_modelleri_egit = noshow_modelleri_getir


def noshow_tahmin_et(
    ozellik_sozlugu: dict[str, float],
    model_adi: str,
    hava: str,
    gun: str,
    db_path_str: str,
) -> dict[str, Any]:
    """Tek bir hasta profili için Gelmeme Riski, Gelme Olasılığı ve Overbooking kararı döndürür."""
    paket = noshow_modelleri_getir(db_path_str)
    model = paket["modeller"][model_adi]
    ozellik_df = pd.DataFrame([{col: float(ozellik_sozlugu.get(col, 0)) for col in FEATURE_COLS}])

    ham_risk = float(model.predict_proba(ozellik_df)[0][1]) * 100
    dinamik_ek = HAVA_CARPANLARI.get(hava, 0) + GUN_CARPANLARI.get(gun, 0)
    gelmeme_riski = round(float(np.clip(ham_risk + dinamik_ek, 0, 100)), 1)
    gelme_olasiligi = round(100.0 - gelmeme_riski, 1)
    overbooking_gerekli = gelmeme_riski >= 70.0

    return {
        "ham_risk": round(ham_risk, 1),
        "dinamik_ek": dinamik_ek,
        "gelmeme_riski": gelmeme_riski,
        "gelme_olasiligi": gelme_olasiligi,
        "overbooking": overbooking_gerekli,
    }


def _risk_etiketi(risk: float) -> tuple[str, str]:
    if risk >= 70:
        return "Yüksek No-Show Riski → Çifte Randevu (Overbooking) Önerilir", "error"
    if risk >= 40:
        return "Orta Risk → 24 Saat Önce Teyit Mesajı Gerekli", "warning"
    return "Düşük Risk → Standart Randevu Onayı", "success"


@st.cache_data(ttl=120, show_spinner=False)
def _m3_hasta_etiketleri(db_path_str: str) -> tuple[list[str], dict[str, str]]:
    """Modül 3 selectbox için O(1) hasta etiket sözlüğü."""
    df_ns = tablo_yukle("hasta_noshow_gecmisi", db_path_str)
    if df_ns.empty:
        return [], {}
    id_list = df_ns["hasta_id"].tolist()
    etiket = {
        str(r.hasta_id): (
            f"{r.hasta_id} — {int(r.yas)} yaş, {r.cinsiyet} | "
            f"No-Show: {int(r.no_show_sayisi)}/{int(r.toplam_randevu_24ay)} ({r.no_show_risk_sinifi})"
        )
        for r in df_ns.itertuples(index=False)
    }
    return id_list, etiket


@st.cache_data(ttl=120, show_spinner=False)
def _overbooking_listesi_hesapla(
    db_path_str: str, model_adi: str, hava: str, gun: str
) -> pd.DataFrame:
    """Riski %70+ olan aktif randevuları önbellekli hesaplar (her tıklamada tekrar çalışmaz)."""
    paket = noshow_modelleri_getir(db_path_str)
    df_randevu = tablo_yukle("randevular", db_path_str)
    if not paket or df_randevu.empty:
        return pd.DataFrame()
    aktif_r = df_randevu[df_randevu["durum"].isin(["Onaylandı", "Beklemede"])].copy()
    if aktif_r.empty:
        return pd.DataFrame()

    df_ns = paket["df_ns"]
    df_hasta = paket["df_hasta"]
    birlesik = aktif_r.merge(
        df_ns[
            [
                "hasta_id",
                "yas",
                "cinsiyet",
                "toplam_randevu_24ay",
                "zamaninda_iptal",
                "no_show_sayisi",
                "son_12_ay_no_show",
                "no_show_orani",
            ]
        ],
        on="hasta_id",
        how="left",
    ).merge(df_hasta[["hasta_id", "kronik_hastalik_sayisi"]], on="hasta_id", how="left")
    birlesik["cinsiyet_kod"] = (birlesik["cinsiyet"] == "K").astype(int)
    birlesik[FEATURE_COLS] = birlesik[FEATURE_COLS].fillna(0)
    secili_model = paket["modeller"][model_adi]
    dinamik_ek = HAVA_CARPANLARI[hava] + GUN_CARPANLARI[gun]
    birlesik["risk_yuzde"] = np.clip(
        secili_model.predict_proba(birlesik[FEATURE_COLS])[:, 1] * 100 + dinamik_ek,
        0,
        100,
    ).round(1)
    birlesik["gelme_olasiligi"] = (100 - birlesik["risk_yuzde"]).round(1)
    yuksek_riskli = birlesik[birlesik["risk_yuzde"] >= 70].sort_values("risk_yuzde", ascending=False)
    if yuksek_riskli.empty:
        return pd.DataFrame()
    goster = yuksek_riskli[
        [
            "randevu_id",
            "hasta_id",
            "poliklinik",
            "doktor",
            "randevu_tarihi",
            "saat",
            "gelme_olasiligi",
            "risk_yuzde",
        ]
    ].copy()
    goster["Aksiyon"] = "⚡ +1 Esnek Yedek Kontenjan (Overbooking)"
    goster.columns = [
        "Randevu",
        "Hasta",
        "Poliklinik",
        "Doktor",
        "Tarih",
        "Saat",
        "Gelme (%)",
        "No-Show (%)",
        "Aksiyon",
    ]
    return goster.head(30)


def render(db_path: Path) -> None:
    """Modül 3 (No-Show Tahmini) sekmesini çizer."""
    durumu_baslat(db_path)
    st.subheader("📈 Modül 3: Akıllı Randevu Çizelgeleme ve No-Show Tahmini")
    st.caption(
        "RandomForest / LogisticRegression ile gelme olasılığı & gelmeme riski tahmini, "
        "%70+ riskli saatlerde esnek yedek / çifte randevu (overbooking) kuralı ve model başarı grafikleri."
    )

    paket = noshow_modelleri_getir(str(db_path))
    if not paket:
        st.error("Model eğitimi için yeterli veri bulunamadı (`mhrs_modul1.db`).")
        return

    modeller = paket["modeller"]
    metrikler = paket["metrikler"]
    df_ns = paket["df_ns"]
    df_hasta = paket["df_hasta"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Eğitim Örnek Sayısı", f"{paket['veri_sayisi']:,}")
    c2.metric("Tarihsel Gelmedi Oranı", f"%{paket['gelmedi_orani']}")
    c3.metric("RandomForest F1", f"%{metrikler['RandomForest']['F1']}")
    c4.metric("LogReg F1", f"%{metrikler['LogisticRegression']['F1']}")

    st.divider()

    # İki mod: Kayıtlı Hasta Seçimi vs PDF Özel Senaryo Simülatörü
    mod = st.radio(
        "Analiz Modu:",
        options=[
            "👤 Veritabanından Kayıtlı Hasta Seç (Modül 1)",
            "🌧️ Özel Senaryo Simülatörü (Örn: Yağmurlu Gün + 2 Kez Gelmemiş Hasta)",
        ],
        horizontal=True,
        key="m3_mod",
    )

    col_m, col_h, col_g = st.columns(3)
    with col_m:
        model_adi = st.selectbox("Tahmin Modeli:", options=list(modeller.keys()), key="m3_model")
    with col_h:
        varsayilan_hava = 2 if "Simülatör" in mod else 0
        hava = st.selectbox(
            "Hava Durumu (Bonus 3):",
            options=list(HAVA_CARPANLARI.keys()),
            index=varsayilan_hava,
            key="m3_hava",
        )
    with col_g:
        gun = st.selectbox("Randevu Günü (Bonus 3):", options=list(GUN_CARPANLARI.keys()), key="m3_gun")

    if "Kayıtlı Hasta" in mod:
        hasta_idleri, hasta_etiket = _m3_hasta_etiketleri(str(db_path))
        hasta_id = st.selectbox(
            "Hasta Seçin (Modül 1 Profili):",
            options=hasta_idleri,
            format_func=lambda hid: hasta_etiket.get(hid, hid),
            key="m3_hasta",
        )
        satir_ns = df_ns[df_ns["hasta_id"] == hasta_id].iloc[0]
        satir_h = df_hasta[df_hasta["hasta_id"] == hasta_id].iloc[0]
        ozellik = {
            "yas": float(satir_ns["yas"]),
            "cinsiyet_kod": 1.0 if satir_ns["cinsiyet"] == "K" else 0.0,
            "toplam_randevu_24ay": float(satir_ns["toplam_randevu_24ay"]),
            "zamaninda_iptal": float(satir_ns["zamaninda_iptal"]),
            "no_show_sayisi": float(satir_ns["no_show_sayisi"]),
            "son_12_ay_no_show": float(satir_ns["son_12_ay_no_show"]),
            "no_show_orani": float(satir_ns["no_show_orani"]),
            "kronik_hastalik_sayisi": float(satir_h["kronik_hastalik_sayisi"]),
        }
        profil_ozeti = (
            f"Hasta `{hasta_id}` ({satir_h['sehir']}): Son 24 ayda **{int(satir_ns['toplam_randevu_24ay'])}** randevudan "
            f"**{int(satir_ns['no_show_sayisi'])}** tanesine gelmedi • Kronik: **{satir_h['kronik_hastalik']}**"
        )
    else:
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            sim_yas = st.slider("Yaş", 18, 90, 45, key="m3_sim_yas")
        with s2:
            sim_toplam = st.slider("24 Ay Toplam Randevu", 1, 15, 5, key="m3_sim_top")
        with s3:
            sim_ns = st.slider("Geçmiş No-Show Sayısı", 0, sim_toplam, min(2, sim_toplam), key="m3_sim_ns")
        with s4:
            sim_kronik = st.slider("Kronik Hastalık Sayısı", 0, 4, 0, key="m3_sim_kr")

        ozellik = {
            "yas": float(sim_yas),
            "cinsiyet_kod": 0.0,
            "toplam_randevu_24ay": float(sim_toplam),
            "zamaninda_iptal": 1.0,
            "no_show_sayisi": float(sim_ns),
            "son_12_ay_no_show": float(sim_ns),
            "no_show_orani": round(sim_ns / max(sim_toplam, 1), 3),
            "kronik_hastalik_sayisi": float(sim_kronik),
        }
        profil_ozeti = (
            f"Simülasyon Profili: **{sim_yas}** yaş • Geçmişte **{sim_ns}/{sim_toplam}** kez randevuya gelmedi • "
            f"Hava: **{hava}** • Gün: **{gun}**"
        )

    tahmin = noshow_tahmin_et(ozellik, model_adi, hava, gun, str(db_path))
    etiket, durum_tipi = _risk_etiketi(tahmin["gelmeme_riski"])

    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Gelme Olasılığı", f"%{tahmin['gelme_olasiligi']}")
    r2.metric(
        "Gelmeme (No-Show) Riski",
        f"%{tahmin['gelmeme_riski']}",
        f"{tahmin['dinamik_ek']:+d} puan ({gun} / {hava.split()[1]})",
        delta_color="inverse",
    )
    r3.metric("Ham Model Riski", f"%{tahmin['ham_risk']}")
    r4.metric("Çizelgeleme Kararı", "Çifte Randevu" if tahmin["overbooking"] else "Standart Slot")

    st.progress(int(round(tahmin["gelmeme_riski"])))
    st.caption(profil_ozeti)

    if durum_tipi == "error":
        st.error(
            f"🚨 **{etiket}**\n\n"
            f"Gelme olasılığı **%{tahmin['gelme_olasiligi']}** (gelmeme riski **%{tahmin['gelmeme_riski']} ≥ %70**). "
            "Doktorun zamanı boş kalmasın diye bu saat dilimine otomatik **esnek yedek randevu (çifte randevu / overbooking)** açılır."
        )
    elif durum_tipi == "warning":
        st.warning(f"⚠️ **{etiket}** — Modül 4 Chatbot üzerinden 24 saat önce teyit mesajı gönderilmesi önerilir.")
    else:
        st.success(f"✅ **{etiket}** — Hastanın randevuya gelme olasılığı yüksek (**%{tahmin['gelme_olasiligi']}**).")

    st.divider()

    # Bonus 1: Önbellekli %70+ riskli otomatik overbooking listesi
    goster_overbook = _overbooking_listesi_hesapla(str(db_path), model_adi, hava, gun)
    with st.expander(
        f"🟡 Otomatik Çifte Randevu (Overbooking) Açılan Saatler — {len(goster_overbook)} Randevu (Bonus 1)",
        expanded=False,
    ):
        if goster_overbook.empty:
            st.info("Seçili hava/gün koşullarında %70 üzeri riskli aktif randevu bulunamadı.")
        else:
            st.dataframe(goster_overbook, width="stretch", hide_index=True)

    # Bonus 2: Model Performans Grafikleri
    st.markdown("#### 📊 Model Performans Karşılaştırması *(Bonus 2)*")
    grafik_satirlari = [
        {"Model": ad, "Metrik": metrik_adi, "Skor (%)": deger}
        for ad, m_sozluk in metrikler.items()
        for metrik_adi, deger in m_sozluk.items()
    ]
    grafik_df = pd.DataFrame(grafik_satirlari)

    col_g1, col_g2 = st.columns([1.4, 1])
    with col_g1:
        bar_chart = (
            alt.Chart(grafik_df)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Metrik:N", title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Skor (%):Q", scale=alt.Scale(domain=[0, 100])),
                color=alt.Color("Model:N", scale=alt.Scale(range=["#1f77b4", "#2ca02c"])),
                xOffset="Model:N",
                tooltip=["Model", "Metrik", "Skor (%)"],
            )
            .properties(height=280)
        )
        st.altair_chart(bar_chart, width="stretch")

    with col_g2:
        st.markdown(f"**Karmaşıklık Matrisi ({model_adi})**")
        cm = paket["cm"][model_adi]
        cm_df = pd.DataFrame(
            cm,
            index=["Gerçek: Geldi", "Gerçek: Gelmedi"],
            columns=["Tahmin: Geldi", "Tahmin: Gelmedi"],
        )
        st.dataframe(cm_df, width="stretch")
        st.caption(f"Test setindeki toplam **{int(cm.sum())}** randevu üzerinde değerlendirildi.")
