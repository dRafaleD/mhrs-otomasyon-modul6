# Modül 6: Sistem Mimarisi, Entegrasyon ve Yönetim Paneli Rehberi

Bu rehber, **Modül 6** ekibinin tüm modülleri çakışma (merge conflict) yaşamadan `app.py` çatısı altında birleştirmesi için hazırlanmıştır.

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py
```

Tarayıcıda otomatik olarak `http://localhost:8501` adresi açılır.

## Mimari Yapı

```text
otomasyon-sistemleri/
├── app.py                        # Ana Streamlit çatısı (Eren Erdoğan - Çekirdek 1)
├── requirements.txt              # Python bağımlılıkları (streamlit, pandas)
├── mhrs_modul1.db                # Modül 1 ortak SQLite veritabanı
└── modules/
    ├── __init__.py
    ├── db_utils.py               # Ortak veritabanı okuma fonksiyonları (cache'li)
    ├── modul1_tab.py             # Modül 1 sekmesi (Aktif - Sedef Elmas)
    ├── modul2_tab.py             # Modül 2 sekmesi (Entegrasyon noktası - Sedef Elmas)
    ├── modul3_tab.py             # Modül 3 sekmesi (Entegrasyon noktası - Sedef Elmas)
    ├── modul4_tab.py             # Modül 4 sekmesi (Entegrasyon noktası - Kadir Can Yıldırım)
    ├── modul5_tab.py             # Modül 5 sekmesi (Entegrasyon noktası - Kadir Can Yıldırım)
    └── modul6_tab.py             # Modül 6 Yönetici Paneli (Eren Erdoğan & Mustafa Hilal)
```

## Ekip Görev Dağılımı ve Nasıl Entegre Edilir?

- **Eren Erdoğan (Çekirdek 1):** `app.py` ana çatısı, sekmeli yapı (`st.tabs`), hata izolasyonu (`try/except` — Bağımsızlık İlkesi) ve ortak veritabanı katmanı (`modules/db_utils.py`).
- **Sedef Elmas (Çekirdek 2):** Modül 1, 2 ve 3 kodlarını `modules/modul1_tab.py`, `modules/modul2_tab.py`, `modules/modul3_tab.py` dosyalarının `render(db_path)` fonksiyonlarına bağlar.
- **Kadir Can Yıldırım (Çekirdek 3):** Modül 4 ve 5 kodlarını `modules/modul4_tab.py` ve `modules/modul5_tab.py` dosyalarının `render(db_path)` fonksiyonlarına bağlar.
- **Mustafa Hilal (Bonus 1):** Yönetici Dashboard'u grafiklerini `modules/modul6_tab.py` içine ekler.

> **Önemli Kural:** Hiçbir modül entegrasyonu için `app.py` dosyasını değiştirmeye gerek yoktur! Her modül kendi `modules/modulX_tab.py` dosyası içinde `render(db_path)` fonksiyonunu günceller ve `MODUL_DURUMU = "Aktif"` yapar. Bir modülde hata çıksa bile `app.py` diğer tüm sekmeleri sorunsuz çalıştırmaya devam eder.
