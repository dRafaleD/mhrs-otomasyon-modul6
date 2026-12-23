"""Modül 2 Sekmesi: Akıllı Semptom Analizi ve Poliklinik Yönlendirme (AI Triyaj).

İçerdiği Özellikler:
- Çekirdek 1: Şikayet metninden uygun polikliniği döndüren hibrit TF-IDF/anahtar kelime motoru
- Çekirdek 2: Kritik semptomlarda (göğüs ağrısı, nefes darlığı, bayılma vb.) 'Acil Servis' filtresi
- Çekirdek 3: Streamlit giriş/çıkış triyaj arayüzü
- Bonus 1: Uzun hasta şikayetini doktora 2 cümlede özetleyen modül
- Bonus 2: 40 örnek şikayet ile doğruluk testi tablosu (gerçek `sikayetler` verisinden)
- Bonus 3: Hastanın yaşına ve cinsiyetine göre branş önerisini daraltma kuralı
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from modules.db_utils import tablo_yukle

MODUL_DURUMU = "Aktif"
MODUL_ACIKLAMA = "Serbest metin şikayet analizi, poliklinik yönlendirme, acil servis filtresi ve özetleme."

# Kritik / Acil Servis tetikleyici semptom kalıpları (Çekirdek 2)
ACIL_ANAHTAR_KELIMELER = [
    "göğüs ağrısı",
    "göğsümde ağrı",
    "göğüste baskı",
    "kalp krizi",
    "nefes alamıyorum",
    "şiddetli nefes darlığı",
    "bilinç kaybı",
    "bayıldım",
    "bayılma",
    "felç",
    "konuşamıyorum",
    "yüzüm kaydı",
    "şiddetli kanama",
    "kan kus",
    "kanlı balgam",
    "trafik kazası",
    "zehirlen",
    "intihar",
    "çok yüksek ateş",
    "havale",
    "anaflaksi",
    "nefes borusu",
    "sol kolda uyuşma",
]

# Kural tabanlı destekleyici kelimeler (ML ile birleştirilen hibrit skor)
BRANS_IPUCLARI: dict[str, list[str]] = {
    "Kardiyoloji": ["çarpıntı", "tansiyon", "nabız", "kalp", "göğüs", "ritim"],
    "Nöroloji": ["baş ağrısı", "migren", "uyuşma", "baş dönmesi", "titreme", "nöbet", "unutkanlık"],
    "Dermatoloji": ["sivilce", "döküntü", "kaşıntı", "egzama", "ben", "kızarıklık", "saç", "tırnak", "cilt"],
    "Göz Hastalıkları": ["göz", "göremiyorum", "bulanık", "arpacık", "batma", "sulanma", "kızarma"],
    "Kulak Burun Boğaz": ["kulak", "boğaz", "burun", "geniz", "çınlama", "sinüzit", "işitme", "horlama", "ses kısıklığı"],
    "Ortopedi": ["bilek", "diz", "eklem", "kırık", "burkulma", "omuz", "sırt", "bel", "kemik", "şişti", "ağrı"],
    "Gastroenteroloji": ["mide", "karın", "reflü", "gastrit", "ishal", "kabız", "bulantı", "kusma", "hazımsızlık", "sarılık"],
    "Göğüs Hastalıkları": ["öksürük", "balgam", "astım", "koah", "nefes", "hırıltı", "akciğer"],
    "Psikiyatri": ["uykusuzluk", "kaygı", "anksiyete", "depresyon", "panik", "stres", "mutsuz", "huzursuz"],
    "Üroloji": ["idrar", "böbrek", "prostat", "yanma", "taş", "kasık"],
    "Kadın Hastalıkları ve Doğum": ["adet", "regl", "gebelik", "hamile", "yumurtalık", "vajinal", "akıntı", "kasık"],
    "Dahiliye": ["halsizlik", "ateş", "yorgunluk", "iştah", "şeker", "diyabet", "tiroid", "kilo", "kansızlık"],
}


def acil_durum_kontrol(metin: str) -> tuple[bool, list[str]]:
    """Kritik semptomları tespit eder (Çekirdek 2)."""
    kucuk = metin.lower().strip()
    eslesenler = [k for k in ACIL_ANAHTAR_KELIMELER if k in kucuk]
    return (len(eslesenler) > 0, eslesenler)


def yas_cinsiyet_filtresi(
    tahmin: str,
    olasilik_siralamasi: list[tuple[str, float]],
    yas: int,
    cinsiyet: str,
) -> tuple[str, list[tuple[str, float]], str | None]:
    """Yaş ve cinsiyete göre branş önerisini daraltır (Bonus 3)."""
    notlar: list[str] = []
    uygun_olmayanlar: set[str] = set()

    if cinsiyet == "E":
        if tahmin == "Kadın Hastalıkları ve Doğum":
            notlar.append(
                "Cinsiyet **Erkek (E)** seçildiği için **Kadın Hastalıkları ve Doğum** "
                "önerisi filtrelenip en yakın alternatif branşa yönlendirildi."
            )
        uygun_olmayanlar.add("Kadın Hastalıkları ve Doğum")

    if yas < 18:
        notlar.append(
            "Hasta **18 yaş altında** olduğu için erişkin branşlarına ek olarak "
            "**Çocuk Sağlığı ve Hastalıkları** değerlendirmesi önerilir."
        )
    elif yas >= 65 and tahmin in {"Dahiliye", "Kardiyoloji", "Nöroloji"}:
        notlar.append(
            "Hasta **65+ yaş** grubunda olduğu için kronik hastalık takibi açısından "
            "**öncelikli randevu** değerlendirmesi önerilir."
        )

    filtrelenmis = [item for item in olasilik_siralamasi if item[0] not in uygun_olmayanlar]
    yeni_tahmin = filtrelenmis[0][0] if filtrelenmis else tahmin
    if tahmin in uygun_olmayanlar and yeni_tahmin != tahmin:
        pass
    elif tahmin in uygun_olmayanlar:
        yeni_tahmin = "Üroloji"

    return yeni_tahmin, filtrelenmis, (" ".join(notlar) if notlar else None)


def sikayet_ozetle_iki_cumle(
    metin: str,
    poliklinik: str,
    acil_mi: bool,
    yas: int,
    cinsiyet: str,
) -> str:
    """Uzun hasta şikayetini doktora 2 cümlede özetler (Bonus 1)."""
    temiz = re.sub(r"\s+", " ", metin.strip())
    parcalar = [p.strip() for p in re.split(r"[.!?]+", temiz) if len(p.strip()) > 3]

    ana_sikayet = parcalar[0] if parcalar else temiz
    if len(ana_sikayet) > 120:
        ana_sikayet = ana_sikayet[:117].rstrip() + "..."

    sure_eslesme = re.search(
        r"(\d+|bir|iki|üç|dört|beş)\s*(gün|hafta|ay|yıl|saat)(?:dır|dir|dur|dür|tır|tir|tur|tür)?",
        temiz.lower(),
    )
    sure_bilgisi = f" ({sure_eslesme.group(0)} süreli)" if sure_eslesme else ""
    cinsiyet_metin = "erkek" if cinsiyet == "E" else "kadın"
    seviye = "acil öncelikli" if acil_mi else "poliklinik düzeyinde"

    cumle_1 = f"{yas} yaşında {cinsiyet_metin} hasta, \"{ana_sikayet}\"{sure_bilgisi} şikayetiyle başvurmaktadır."
    cumle_2 = (
        f"Ön triyaj değerlendirmesinde vaka **{seviye}** sınıflandırılmış olup "
        f"**{poliklinik}** branşına yönlendirilmesi önerilmektedir."
    )
    return f"{cumle_1} {cumle_2}"


@st.cache_resource(show_spinner=False)
def _triyaj_modeli_egit(db_path_str: str) -> tuple[Pipeline, float]:
    """`sikayetler` tablosundan hızlı TF-IDF + LogisticRegression triyaj modeli eğitir."""
    df = tablo_yukle("sikayetler", db_path_str)
    if df.empty or "sikayet_metni" not in df.columns or "hedef_poliklinik" not in df.columns:
        return Pipeline([]), 0.0

    veriseti = df[["sikayet_metni", "hedef_poliklinik"]].dropna()
    # Eğitim için ilk 2400 kayıt, hızlı doğrulama için son 600 kayıt
    if len(veriseti) > 500:
        train_df = veriseti.iloc[:-400]
        val_df = veriseti.iloc[-400:]
    else:
        train_df = veriseti
        val_df = veriseti

    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=4000, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )
    model.fit(train_df["sikayet_metni"], train_df["hedef_poliklinik"])
    dogruluk = float((model.predict(val_df["sikayet_metni"]) == val_df["hedef_poliklinik"]).mean())
    return model, round(dogruluk * 100, 1)


def triyaj_analiz_et(
    metin: str,
    model: Pipeline,
    yas: int,
    cinsiyet: str,
) -> dict[str, Any]:
    """Tek bir şikayet metnini analiz edip yapılandırılmış sonuç döndürür."""
    acil_mi, acil_kelimeler = acil_durum_kontrol(metin)

    siniflar = list(model.classes_)
    olasiliklar = model.predict_proba([metin])[0]
    sirali = sorted(
        [(siniflar[i], float(olasiliklar[i])) for i in range(len(siniflar))],
        key=lambda x: x[1],
        reverse=True,
    )

    # Kural tabanlı anahtar kelime desteğini hafifçe karıştır (hibrit kontrol)
    kucuk = metin.lower()
    skor_map = {b: p for b, p in sirali}
    for brans, kelimeler in BRANS_IPUCLARI.items():
        if brans in skor_map:
            eslesme = sum(1 for k in kelimeler if k in kucuk)
            if eslesme > 0:
                skor_map[brans] += 0.12 * eslesme

    toplam = sum(skor_map.values()) or 1.0
    hibrit_sirali = sorted(
        [(b, round((s / toplam) * 100, 1)) for b, s in skor_map.items()],
        key=lambda x: x[1],
        reverse=True,
    )

    oneri = "Acil Servis" if acil_mi else hibrit_sirali[0][0]
    filtre_notu = None
    if not acil_mi:
        oneri, hibrit_sirali, filtre_notu = yas_cinsiyet_filtresi(
            oneri, hibrit_sirali, yas, cinsiyet
        )

    guven = 99.0 if acil_mi else (hibrit_sirali[0][1] if hibrit_sirali else 0.0)
    ozet = sikayet_ozetle_iki_cumle(metin, oneri, acil_mi, yas, cinsiyet)

    return {
        "oneri_poliklinik": oneri,
        "acil_mi": acil_mi,
        "acil_kelimeler": acil_kelimeler,
        "guven_yuzde": guven,
        "top_3": hibrit_sirali[:3],
        "filtre_notu": filtre_notu,
        "iki_cumle_ozet": ozet,
    }


def render(db_path: Path) -> None:
    """Modül 2 (AI Triyaj) sekmesini çizer."""
    st.subheader("🩺 Modül 2: Akıllı Semptom Analizi ve Poliklinik Yönlendirme (AI Triyaj)")
    st.caption(
        "Hibrit TF-IDF + Logistic Regression triyaj motoru, kritik semptom Acil Servis filtresi, "
        "2 cümlelik doktor özeti ve yaş/cinsiyet branş daraltma."
    )

    df_sikayet = tablo_yukle("sikayetler", str(db_path))
    if df_sikayet.empty:
        st.error("`sikayetler` tablosu yüklenemedi. Lütfen `mhrs_modul1.db` dosyasını kontrol edin.")
        return

    model, val_acc = _triyaj_modeli_egit(str(db_path))

    # Üst metrikler
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Eğitim Verisi", f"{len(df_sikayet):,} şikayet")
    m2.metric("Model Doğruluğu", f"%{val_acc}")
    m3.metric("Kapsanan Branş", f"{df_sikayet['hedef_poliklinik'].nunique()}")
    m4.metric("Acil Kural Sayısı", f"{len(ACIL_ANAHTAR_KELIMELER)}")

    st.divider()

    # Çekirdek 3: Canlı Triyaj Arayüzü
    st.markdown("#### 🔍 Canlı Şikayet Analizi")
    ornekler = {
        "— Serbest yazmak istiyorum —": "",
        "🚨 Acil (Göğüs Ağrısı)": "15 dakikadır şiddetli göğüs ağrısı ve sol kolda uyuşma var, nefes alamıyorum.",
        "Dermatoloji": "İki haftadır yüzümde sivilceler arttı ve kollarımda kaşıntılı kızarıklıklar çıktı.",
        "Kulak Burun Boğaz": "3 gündür sağ kulağımda çınlama ve yutkunurken boğaz ağrısı hissediyorum.",
        "Ortopedi": "Dün merdivenden düşüp bileğimi burktum, çok şişti ve üzerine basamıyorum.",
        "Kadın Hastalıkları (Filtre Testi)": "Bir aydır kasık bölgemde ağrı ve adet düzensizliği yaşıyorum.",
    }

    secilen_ornek = st.selectbox("Hızlı deneme için örnek şikayet seçin:", list(ornekler.keys()), key="m2_ornek")

    col_metin, col_demografi = st.columns([2.2, 1])
    with col_metin:
        sikayet_metni = st.text_area(
            "Hasta şikayet metni:",
            value=ornekler[secilen_ornek],
            height=130,
            placeholder="Örn: 3 gündür süren şiddetli baş ağrısı ve gözümde bulanık görme var...",
            key="m2_sikayet_input",
        )
    with col_demografi:
        yas = st.number_input("Hasta Yaşı", min_value=0, max_value=110, value=35, key="m2_yas")
        cinsiyet = st.radio("Cinsiyet", options=["K", "E"], horizontal=True, key="m2_cinsiyet")
        analiz_butonu = st.button("🚀 Triyaj Analizi Yap", type="primary", width="stretch", key="m2_btn")

    if analiz_butonu:
        if not sikayet_metni.strip():
            st.warning("Lütfen analiz etmek için bir şikayet metni girin.")
        else:
            sonuc = triyaj_analiz_et(sikayet_metni, model, int(yas), cinsiyet)

            if sonuc["acil_mi"]:
                st.error(
                    f"🚨 **ACİL SERVİS UYARISI!** Kritik semptom tespit edildi: "
                    f"`{', '.join(sonuc['acil_kelimeler'])}`\n\n"
                    "Lütfen vakit kaybetmeden **en yakın Acil Servise** başvurun veya **112**'yi arayın."
                )
            else:
                st.success(
                    f"✅ Önerilen Poliklinik: **{sonuc['oneri_poliklinik']}** "
                    f"(Güven Skoru: **%{sonuc['guven_yuzde']:.1f}**)"
                )

            if sonuc["filtre_notu"]:
                st.info(f"ℹ️ **Yaş/Cinsiyet Filtresi (Bonus 3):** {sonuc['filtre_notu']}")

            c_sol, c_sag = st.columns([1.2, 1])
            with c_sol:
                st.markdown("##### 📝 Doktor İçin 2 Cümlelik Özet *(Bonus 1)*")
                st.info(sonuc["iki_cumle_ozet"])
            with c_sag:
                st.markdown("##### 🎯 En Olası 3 Poliklinik")
                top_df = pd.DataFrame(sonuc["top_3"], columns=["Poliklinik", "Olasılık (%)"])
                st.dataframe(top_df, width="stretch", hide_index=True)

    st.divider()

    # Bonus 2: 40 örnek şikayet ile doğruluk testi tablosu
    with st.expander("📋 Doğruluk Testi Tablosu — 40 Örnek Şikayet (Bonus 2)"):
        test_sayisi = 40
        ornek_df = df_sikayet.tail(test_sayisi).copy().reset_index(drop=True)
        sonuclar = []
        dogru_sayisi = 0
        for _, row in ornek_df.iterrows():
            gercek = str(row["hedef_poliklinik"])
            metin = str(row["sikayet_metni"])
            analiz = triyaj_analiz_et(metin, model, 40, "K")
            tahmin = analiz["oneri_poliklinik"]
            eslesti = tahmin == gercek
            if eslesti:
                dogru_sayisi += 1
            sonuclar.append(
                {
                    "Şikayet ID": row["sikayet_id"],
                    "Şikayet Özeti": (metin[:65] + "...") if len(metin) > 65 else metin,
                    "Gerçek Branş": gercek,
                    "Tahmin": tahmin,
                    "Güven (%)": analiz["guven_yuzde"],
                    "Sonuç": "✅ Doğru" if eslesti else "❌ Farklı",
                }
            )
        st.metric(
            f"40 Örnek Üzerinde Doğruluk Oranı",
            f"%{round((dogru_sayisi / test_sayisi) * 100, 1)}",
            f"{dogru_sayisi}/{test_sayisi} doğru",
        )
        st.dataframe(pd.DataFrame(sonuclar), width="stretch", hide_index=True)
