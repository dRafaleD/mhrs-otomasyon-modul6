"""Modül 3 Sekmesi: Akıllı Randevu Çizelgeleme ve No-Show Tahmini.

İçerdiği Özellikler:
- Çekirdek 1: RandomForest ve Logistic Regression modellerini eğitip karşılaştırma
- Çekirdek 2: Seçilen hasta için %0–100 arası 'Gelmeme Riski' yazdırma
- Çekirdek 3: Risk puanı hesaplama ekranı (Streamlit arayüzü)
- Bonus 1: Riski %70 üzeri olan saatlere otomatik yedek kontenjan açma kuralı
- Bonus 2: Model tahmin başarısı (Accuracy, Precision, Recall, F1) grafikleri ve Confusion Matrix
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

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "RandomForest/LogReg ile %0–100 no-show risk tahmini, yedek kontenjan kuralı ve metrik grafikleri."

HAVA_CARPANLARI: dict[str, int] = {
    "☀️ Açık / Güneşli": 0,
    "⛅ Parçalı Bulutlu": 2,
    "🌧️ Yağmurlu": 9,
    "❄️ Karlı / Buzlanma": 16,
    "🌬️ Fırtına / Aşırı Rüzgar": 13,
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
def _noshow_modelleri_egit(db_path_str: str) -> dict[str, Any]:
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
            n_estimators=120, max_depth=6, random_state=42, class_weight="balanced"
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


def _risk_etiketi(risk: float) -> tuple[str, str]:
    if risk >= 70:
        return "Yüksek Risk (Yedek Kontenjan Önerilir)", "error"
    if risk >= 40:
        return "Orta Risk (SMS / Teyit Hatırlatması)", "warning"
    return "Düşük Risk (Standart Randevu)", "success"


def render(db_path: Path) -> None:
    """Modül 3 (No-Show Tahmini) sekmesini çizer."""
    st.subheader("📈 Modül 3: Akıllı Randevu Çizelgeleme ve No-Show Tahmini")
    st.caption(
        "RandomForest / LogisticRegression ile %0–100 gelmeme riski tahmini, "
        "%70 üzeri otomatik yedek kontenjan kuralı, hava durumu/gün ayarı ve model başarı grafikleri."
    )

    paket = _noshow_modelleri_egit(str(db_path))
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

    # Çekirdek 2 & 3 + Bonus 1 & 3: Canlı Risk Hesaplama Ekranı
    st.markdown("#### 🎯 Hasta Bazlı Gelmeme (No-Show) Riski Hesaplama")
    col_a, col_b, col_c, col_d = st.columns([1.3, 1, 1.2, 1])
    with col_a:
        hasta_id = st.selectbox("Hasta Seçin:", options=df_ns["hasta_id"].tolist(), key="m3_hasta")
    with col_b:
        model_adi = st.selectbox("Tahmin Modeli:", options=list(modeller.keys()), key="m3_model")
    with col_c:
        hava = st.selectbox("Hava Durumu (Bonus 3):", options=list(HAVA_CARPANLARI.keys()), key="m3_hava")
    with col_d:
        gun = st.selectbox("Randevu Günü (Bonus 3):", options=list(GUN_CARPANLARI.keys()), key="m3_gun")

    satir_ns = df_ns[df_ns["hasta_id"] == hasta_id].iloc[0]
    satir_h = df_hasta[df_hasta["hasta_id"] == hasta_id].iloc[0]

    ozellik = pd.DataFrame(
        [
            {
                "yas": float(satir_ns["yas"]),
                "cinsiyet_kod": 1 if satir_ns["cinsiyet"] == "K" else 0,
                "toplam_randevu_24ay": float(satir_ns["toplam_randevu_24ay"]),
                "zamaninda_iptal": float(satir_ns["zamaninda_iptal"]),
                "no_show_sayisi": float(satir_ns["no_show_sayisi"]),
                "son_12_ay_no_show": float(satir_ns["son_12_ay_no_show"]),
                "no_show_orani": float(satir_ns["no_show_orani"]),
                "kronik_hastalik_sayisi": float(satir_h["kronik_hastalik_sayisi"]),
            }
        ]
    )

    secili_model = modeller[model_adi]
    ham_risk = float(secili_model.predict_proba(ozellik)[0][1]) * 100
    dinamik_ek = HAVA_CARPANLARI[hava] + GUN_CARPANLARI[gun]
    guncel_risk = float(np.clip(ham_risk + dinamik_ek, 0, 100))

    etiket, durum_tipi = _risk_etiketi(guncel_risk)

    r1, r2, r3 = st.columns([1.2, 1.2, 1.6])
    r1.metric("Ham Model Riski", f"%{ham_risk:.1f}")
    r2.metric(
        "Dinamik Güncel Risk",
        f"%{guncel_risk:.1f}",
        f"{dinamik_ek:+d} puan ({gun} / {hava.split()[1]})",
    )
    with r3:
        st.markdown("**Risk Seviyesi Barı**")
        st.progress(int(round(guncel_risk)))
        st.caption(f"Hasta geçmişi: **{int(satir_ns['no_show_sayisi'])}** no-show / **{int(satir_ns['toplam_randevu_24ay'])}** randevu • Kronik: **{satir_h['kronik_hastalik']}**")

    if durum_tipi == "error":
        st.error(
            f"🚨 **{etiket}** — Risk **%70 eşiğini aştı**! "
            "*(Bonus 1 Kuralı)* Bu saat dilimi için otomatik **+1 yedek kontenjan** açılması tetiklendi."
        )
    elif durum_tipi == "warning":
        st.warning(f"⚠️ **{etiket}** — Hastaya randevudan 24 saat önce teyit mesajı gönderilmesi önerilir.")
    else:
        st.success(f"✅ **{etiket}** — Hasta randevuya gelme eğilimi yüksek.")

    st.divider()

    # Bonus 1: Riski %70 üzeri olan aktif randevular için otomatik yedek kontenjan listesi
    df_randevu = tablo_yukle("randevular", str(db_path))
    if not df_randevu.empty:
        aktif_r = df_randevu[df_randevu["durum"].isin(["Onaylandı", "Beklemede"])].copy()
        if not aktif_r.empty:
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
            birlesik["risk_yuzde"] = np.clip(
                secili_model.predict_proba(birlesik[FEATURE_COLS])[:, 1] * 100 + dinamik_ek,
                0,
                100,
            ).round(1)
            yuksek_riskli = birlesik[birlesik["risk_yuzde"] >= 70].sort_values("risk_yuzde", ascending=False)

            with st.expander(
                f"🟡 Otomatik Yedek Kontenjan Önerilen Saatler — {len(yuksek_riskli)} Randevu (Bonus 1)",
                expanded=False,
            ):
                if yuksek_riskli.empty:
                    st.info("Seçili hava/gün koşullarında %70 üzeri riskli aktif randevu bulunamadı.")
                else:
                    goster = yuksek_riskli[
                        ["randevu_id", "hasta_id", "poliklinik", "doktor", "randevu_tarihi", "saat", "risk_yuzde"]
                    ].copy()
                    goster["Aksiyon"] = "🔄 +1 Yedek Kontenjan Aç"
                    goster.columns = ["Randevu", "Hasta", "Poliklinik", "Doktor", "Tarih", "Saat", "Risk (%)", "Aksiyon"]
                    st.dataframe(goster.head(30), width="stretch", hide_index=True)

    # Bonus 2: Model Tahmin Başarısı Grafikleri (Accuracy / Precision / Recall / F1)
    st.markdown("#### 📊 Model Performans Karşılaştırması *(Bonus 2)*")
    grafik_satirlari = []
    for ad, m_sozluk in metrikler.items():
        for metrik_adi, deger in m_sozluk.items():
            grafik_satirlari.append({"Model": ad, "Metrik": metrik_adi, "Skor (%)": deger})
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
        st.caption(
            f"Test setindeki toplam **{int(cm.sum())}** randevu üzerinde değerlendirildi."
        )
