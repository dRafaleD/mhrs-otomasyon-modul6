# MHRS Projesi – Modül 1: Veri Yönetimi ve Sentetik Veri Ekibi

Bu proje, MHRS otomasyon sistemi için **KVKK uyumlu** sentetik hasta, doktor, poliklinik, çalışma saati, randevu, şikayet ve geçmiş no-show verilerini üretir. Yalnızca Python standart kütüphanesi kullanır; ek paket kurulumu gerektirmez (Python 3.8+).

## KVKK Uyumluluğu

- Gerçek kişi verisi kullanılmaz.
- Ad-soyad, telefon ve T.C. Kimlik No gibi doğrudan tanımlayıcı alanlar tutulmaz.
- Hastalar yalnızca anonim kimliklerle (`H00001`, `H00002`, ...) temsil edilir.

## Dosya Yapısı

### Çekirdek Görevler
- `modul1_sabitler.py` — Ortak 81 il (nüfus ağırlıklı), 12 poliklinik, 24 normalize doktor (`D001`–`D024`) ve çalışma saat dilimleri.
- `modul1_cekirdek1.py` — **Çekirdek 1:** Anonim hasta (`hastalar.csv`), doktor (`doktorlar.csv`) ve hafta içi çakışmasız randevu (`randevular.csv`, `mhrs_modul1.db`) tablolarını üretir.
- `modul1_cekirdek2.py` — **Çekirdek 2:** Şikayet metinleri (`sikayetler.csv`) ve hasta bazlı geçmiş no-show verilerini (`hasta_noshow_gecmisi.csv`) üretir. Tek başına veya `--hastalar` / `--randevular` / `--db` ile Çekirdek 1'e bağlı çalışabilir...
- `modul1_cekirdek3.py` — **Çekirdek 3:** Poliklinik (`poliklinikler.csv`) ve doktor çalışma saatleri (`doktor_calisma_saatleri.csv`) tablolarını `doktor_id` ilişkisiyle üretir (`WHERE aktif_mi = 1` ile aktif hafta içi slotlar filtrelenir).

### Tamamlayıcı (Bonus) Görevler & Çalıştırıcı
- `modul1_bonus1_qa.py` *(ve `modul1_qa.py`)* — **Bonus 1 (Veri Temizleme QA):** Eksik/tekrarlayan PK, boşluk temizleme (`--temizle`), Foreign Key, KVKK, slot çakışması, Çekirdek 3 ve Bonus 2 tutarlılık kontrollerini çalıştırır.
- `modul1_bonus2_kronik.py` — **Bonus 2:** Hastalara yaşa duyarlı `kronik_hastalik`, `kronik_hastalik_sayisi`, `aciliyet_katsayisi` ve şikayetlere `etkin_aciliyet_skoru` sütunlarını idempotent biçimde ekler.
- `modul1_bonus3_rapor.py` — **Bonus 3:** Veritabanı özet istatistiklerini hesaplar; `modul1_ozet_raporu.md` ve `modul1_ozet_istatistikler.json` çıktıları üretir.
- `modul1_calistir.py` — Çekirdek 1–3 ve Bonus 1–3 adımlarını sırayla çalıştırıp 7 tabloyu `mhrs_modul1.db` içinde birleştirir.

## Çalıştırma

### 1. Birleşik Çalıştırma (Önerilen)

```bash
python modul1_calistir.py --referans-tarih 2026-12-08 --seed 42
```

Yalnızca Çekirdek 1–3 ve QA çalıştırmak (Bonus 2–3 olmadan) için `--bonus-atla` kullanılabilir:

```bash
python modul1_calistir.py --referans-tarih 2026-12-08 --bonus-atla
```

### 2. Bağımsız Çalıştırma (Bağımsızlık İlkesi)

```bash
python modul1_cekirdek1.py --referans-tarih 2026-12-08
python modul1_cekirdek2.py --hastalar hastalar.csv --randevular randevular.csv --db mhrs_modul1.db --referans-tarih 2026-12-08
python modul1_cekirdek3.py
python modul1_bonus2_kronik.py
python modul1_bonus1_qa.py --temizle --referans-tarih 2026-12-08
python modul1_bonus3_rapor.py
```

## Üretilen Tablolar ve Çıktılar

| Dosya / SQLite Tablosu | Açıklama |
|---|---|
| `hastalar.csv` / `hastalar` | Anonim hasta profili + Bonus 2 kronik hastalık ve `aciliyet_katsayisi` sütunları |
| `doktorlar.csv` / `doktorlar` | 12 poliklinik için 24 normalize doktor (`doktor_id`: `D001`–`D024`) |
| `poliklinikler.csv` / `poliklinikler` | 12 poliklinik için blok/kat ve mesai düzeni (`P001`–`P012`) |
| `doktor_calisma_saatleri.csv` / `doktor_calisma_saatleri` | 24 doktor × 7 gün × 8 saat (`doktor_id` ilişkili; 960 aktif hafta içi, 384 pasif hafta sonu) |
| `randevular.csv` / `randevular` | Hafta içi çakışmasız randevular (`Tamamlandı` / `Gelmedi` / `İptal Edildi` / `Onaylandı` / `Beklemede`) |
| `sikayetler.csv` / `sikayetler` | AI Triyaj için şikayet metinleri, aciliyet etiketleri ve `etkin_aciliyet_skoru` |
| `hasta_noshow_gecmisi.csv` / `hasta_noshow_gecmisi` | 24 aylık randevu, iptal ve gelmeme özetleri (`randevular` gözlemleriyle tutarlı) |
| `modul1_ozet_raporu.md` / `modul1_ozet_istatistikler.json` | Bonus 3 özet istatistik raporu |

## Veritabanı İlişki Diyagramı (ER)

```mermaid
erDiagram
    hastalar ||--o{ randevular : "hasta_id"
    hastalar ||--|| hasta_noshow_gecmisi : "hasta_id"
    hastalar ||--o{ sikayetler : "hasta_id"
    hasta_noshow_gecmisi ||--o{ sikayetler : "hasta_id"
    doktorlar ||--o{ randevular : "doktor_id"
    doktorlar ||--o{ doktor_calisma_saatleri : "doktor_id"
    poliklinikler ||--o{ doktor_calisma_saatleri : "poliklinik_id"
```

## Diğer Modüller İçin Örnek SQL Sorguları

**Modül 2 (AI Triyaj + Kronik Önceliklendirme):**
```sql
SELECT s.sikayet_id, s.sikayet_metni, s.hedef_poliklinik,
       s.aciliyet_seviyesi, h.kronik_hastalik, s.etkin_aciliyet_skoru
FROM sikayetler s
JOIN hastalar h ON h.hasta_id = s.hasta_id
ORDER BY s.etkin_aciliyet_skoru DESC
LIMIT 10;
```

**Modül 3 (No-Show Tahmini + Aktif Çalışma Saati Eşleştirmesi):**
```sql
SELECT r.randevu_id, r.randevu_tarihi, r.saat, r.doktor,
       ns.no_show_orani, ns.no_show_risk_sinifi, cs.vardiya_turu
FROM randevular r
JOIN hasta_noshow_gecmisi ns ON ns.hasta_id = r.hasta_id
JOIN doktor_calisma_saatleri cs
  ON cs.doktor_id = r.doktor_id
 AND cs.gun_no = CAST(strftime('%w', r.randevu_tarihi) AS INTEGER)
 AND cs.saat = r.saat
WHERE r.durum IN ('Onaylandı', 'Beklemede')
  AND cs.aktif_mi = 1
LIMIT 10;
```
