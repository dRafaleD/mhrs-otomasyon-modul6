"""Uçtan Uca (E2E) Doğrulama Testi — Modül 6 Bonus 3.

Tüm 6 modülün (`app.py` ve `modules/modul*_tab.py`) hatasız yüklendiğini,
temel AI/ML ve otomasyon fonksiyonlarının doğru sonuç ürettiğini doğrular.

Çalıştırma:
    python test_e2e.py
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from modules.modul2_tab import acil_durum_kontrol, yas_cinsiyet_filtresi
from modules.modul4_tab import bolum_ve_saat_ayikla, niyet_analiz_et


def test_birim_fonksiyonlar() -> None:
    # Modül 2 testleri
    acil, kelimeler = acil_durum_kontrol("Şiddetli göğüs ağrısı var, nefes alamıyorum")
    assert acil and len(kelimeler) >= 1, "Acil servis filtresi tetiklenmeli!"

    acil_degil, _ = acil_durum_kontrol("İki gündür kulağımda hafif çınlama var")
    assert not acil_degil, "Normal şikayet acil olarak işaretlenmemeli!"

    yeni_brans, _, not_metni = yas_cinsiyet_filtresi(
        "Kadın Hastalıkları ve Doğum",
        [("Kadın Hastalıkları ve Doğum", 60.0), ("Dahiliye", 40.0)],
        yas=30,
        cinsiyet="E",
    )
    assert yeni_brans == "Dahiliye" and not_metni is not None, "Cinsiyet filtresi çalışmalı!"

    # Modül 4 testleri
    assert niyet_analiz_et("Kardiyoloji için 10:00 randevu al") == "randevu_al"
    assert niyet_analiz_et("Dahiliye randevumu iptal et") == "iptal_et"
    bolum, saat = bolum_ve_saat_ayikla("KBB bölümüne saat 14:30 için randevu istiyorum")
    assert bolum == "Kulak Burun Boğaz" and saat == "14:30", f"Beklenmeyen ayrıştırma: {bolum}, {saat}"
    print("[OK] Birim testler geçti (Modül 2 & Modül 4).")


def test_streamlit_e2e() -> None:
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Uygulama açılışta hata verdi: {at.exception}"
    assert len(at.tabs) >= 6, f"En az 6 ana sekme bekleniyordu, bulunan: {len(at.tabs)}"

    # Modül 2 buton testi
    at.text_area(key="m2_sikayet_input").set_value("Şiddetli göğüs ağrısı ve nefes alamıyorum")
    at.button(key="m2_btn").click()
    at.run()
    assert not at.exception, f"Modül 2 triyaj testinde hata: {at.exception}"

    # Modül 4 hızlı komut testi
    at.button(key="m4_quick_0").click()
    at.run()
    assert not at.exception, f"Modül 4 chatbot testinde hata: {at.exception}"

    # Modül 5 iptal & yedek liste atama testi
    at.button(key="m5_iptal_btn").click()
    at.run()
    assert not at.exception, f"Modül 5 iptal/atama testinde hata: {at.exception}"

    print(
        f"[OK] E2E Streamlit testi geçti! "
        f"(Tabs: {len(at.tabs)}, Metrics: {len(at.metric)}, Dataframes: {len(at.dataframe)})"
    )


if __name__ == "__main__":
    test_birim_fonksiyonlar()
    test_streamlit_e2e()
    print("[BAŞARILI] Tüm uçtan uca testler hatasız tamamlandı.")
