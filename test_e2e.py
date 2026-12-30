"""Uçtan Uca (E2E) Doğrulama Testi — Modül 6 Bonus 3.

PDF dokümanındaki tüm somut örnekleri ve Modül 1 → 2 → 3 → 4 → 5 → 6
bağlı otomasyon akışının hatasız çalıştığını doğrular.

Çalıştırma:
    python test_e2e.py
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from modules.modul2_tab import (
    acil_durum_kontrol,
    triyaj_analiz_et,
    triyaj_modeli_getir,
    yas_cinsiyet_filtresi,
)
from modules.modul4_tab import bolum_ve_saat_ayikla, niyet_analiz_et


def test_pdf_somut_ornekleri() -> None:
    model, _ = triyaj_modeli_getir("mhrs_modul1.db")

    # PDF Modül 2 Örnek 1: Kardiyoloji
    r1 = triyaj_analiz_et(
        "Gözlerimde kararma var, merdiven çıkarken göğsüm sıkışıyor", model, 45, "E"
    )
    assert not r1["acil_mi"], "PDF Örnek 1 acil olmamalı, Kardiyoloji olmalı!"
    assert r1["oneri_poliklinik"] == "Kardiyoloji", f"Beklenen Kardiyoloji, gelen: {r1['oneri_poliklinik']}"

    # PDF Modül 2 Örnek 2: Acil Servis (ek almış Türkçe kelimeler dahil)
    r2 = triyaj_analiz_et(
        "Sol kolum uyuştu, şiddetli göğüs ağrım var", model, 50, "E"
    )
    assert r2["acil_mi"], "PDF Örnek 2 kesinlikle Acil Servis uyarısı tetiklemeli!"
    assert r2["oneri_poliklinik"] == "Acil Servis"

    # Normal şikayet acil tetiklememeli
    acil_degil, _ = acil_durum_kontrol("İki gündür kulağımda hafif çınlama var")
    assert not acil_degil, "Normal şikayet acil olarak işaretlenmemeli!"

    # Cinsiyet filtresi (Bonus 3)
    yeni_brans, _, not_metni = yas_cinsiyet_filtresi(
        "Kadın Hastalıkları ve Doğum",
        [("Kadın Hastalıkları ve Doğum", 60.0), ("Dahiliye", 40.0)],
        yas=30,
        cinsiyet="E",
    )
    assert yeni_brans == "Dahiliye" and not_metni is not None, "Cinsiyet filtresi çalışmalı!"

    # Modül 4 PDF niyet & ayrıştırma testleri
    assert niyet_analiz_et("Gelemeyeceğim") == "teyit_hayir"
    assert niyet_analiz_et("Evet") == "teyit_evet"
    assert niyet_analiz_et("Kardiyoloji için 10:30 randevu al") == "randevu_al"
    bolum, saat = bolum_ve_saat_ayikla("KBB bölümüne saat 14:30 için randevu istiyorum")
    assert bolum == "Kulak Burun Boğaz" and saat == "14:30", f"Beklenmeyen ayrıştırma: {bolum}, {saat}"
    print("[OK] PDF somut örnekleri ve birim testler geçti.")


def test_streamlit_e2e_bagli_akis() -> None:
    at = AppTest.from_file("app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"Uygulama açılışta hata verdi: {at.exception}"
    assert len(at.tabs) >= 7, f"En az 7 ana sekme bekleniyordu, bulunan: {len(at.tabs)}"

    # 1) Akıllı Randevu (1->2->3): PDF Örnek 1 analiz et ve gerçek randevu oluştur
    at.button(key="akilli_analiz_btn").click()
    at.run()
    assert not at.exception, f"Akıllı randevu analizinde hata: {at.exception}"

    at.button(key="akilli_onayla_btn").click()
    at.run()
    assert not at.exception, f"Randevu onaylamada hata: {at.exception}"
    olusan_id = at.session_state["son_olusturulan_randevu_id"]
    assert olusan_id is not None, "Yeni randevu ID oluşmalı!"

    # 2) Modül 4 Chatbot: 24s teyit gönder -> Gelemeyeceğim de -> Modül 5 teklifi oluşsun!
    at.button(key="m4_teyit_btn").click()
    at.run()
    assert not at.exception, f"Modül 4 teyit göndermede hata: {at.exception}"

    at.button(key="m4_quick_2").click()  # Gelemeyeceğim -> İptal -> Modül 5 tetiklenir
    at.run()
    assert not at.exception, f"Modül 4 iptal akışında hata: {at.exception}"
    teklifler = at.session_state["aktif_teklifler"]
    assert len(teklifler) >= 1, "Modül 4 iptali Modül 5'te otomatik teklif oluşturmalı!"

    # 3) Modül 5: Bekleyen teklifi onayla -> Modül 6 kurtarılan sayacı artsın!
    teklif_id = teklifler[0]["teklif_id"]
    at.button(key=f"m5_onay_{teklif_id}").click()
    at.run()
    assert not at.exception, f"Modül 5 teklif onayında hata: {at.exception}"
    assert at.session_state["canli_kurtarilan_yedek"] >= 1, "Kurtarılan randevu sayacı artmalı!"

    # 4) Akıllı Randevu: PDF Örnek 2 (Acil Servis) kırmızı engel testi
    at.button(key="akilli_preset_1").click()
    at.run()
    assert not at.exception, f"Acil servis önayar testinde hata: {at.exception}"
    assert at.session_state["akilli_triyaj_sonuc"]["acil_mi"] is True

    print(
        f"[OK] Uçtan uca bağlı akış (1→2→3→4→5→6) geçti! "
        f"(Oluşan: {olusan_id}, Kurtarılan yedek: {at.session_state['canli_kurtarilan_yedek']}, "
        f"Log: {len(at.session_state['atama_loglari'])}, Olay: {len(at.session_state['canli_olaylar'])})"
    )


if __name__ == "__main__":
    test_pdf_somut_ornekleri()
    test_streamlit_e2e_bagli_akis()
    print("[BAŞARILI] Tüm uçtan uca entegrasyon testleri hatasız tamamlandı.")
