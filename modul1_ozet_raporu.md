# MHRS Modül 1 – Veri Seti Özet İstatistik Raporu

## 1. Tablo Satır Sayıları

| Tablo | Kayıt Sayısı |
| --- | --- |
| doktor_calisma_saatleri | 1344 |
| doktorlar | 24 |
| hasta_noshow_gecmisi | 1000 |
| hastalar | 1000 |
| poliklinikler | 12 |
| randevular | 2000 |
| sikayetler | 3000 |

## 2. Hasta Demografisi

- **Toplam Hasta:** 1000 | **Cinsiyet:** {'E': 515, 'K': 485} | **Tercih:** {'Sabah': 316, 'Farketmez': 355, 'Öğleden Sonra': 329}
- **Yaş:** min=18, ort=47.08, medyan=47.0, maks=90

| Yaş Grubu | Hasta Sayısı |
| --- | --- |
| 18-29 | 156 |
| 30-44 | 296 |
| 45-64 | 390 |
| 65+ | 158 |

### En Yoğun 10 İl

| İl | Hasta Sayısı |
| --- | --- |
| İstanbul | 192 |
| Ankara | 84 |
| İzmir | 46 |
| Konya | 36 |
| Bursa | 30 |
| Diyarbakır | 30 |
| Gaziantep | 28 |
| Antalya | 27 |
| Kocaeli | 24 |
| Şanlıurfa | 23 |

## 3. Kronik Hastalık & Aciliyet Katsayısı (Bonus 2)

- **Kronik Hastalığı Olan Hasta:** 449 (%44.9)

| Kronik Hastalık | Hasta Sayısı |
| --- | --- |
| Hipertansiyon | 121 |
| Tip 2 Diyabet | 105 |
| Koroner Arter Hastalığı | 85 |
| Astım | 66 |
| Kronik Böbrek Hastalığı | 58 |
| Migren | 55 |
| Hipotiroidi | 48 |
| KOAH | 46 |


| Yaş Grubu | Ort. Aciliyet Katsayısı |
| --- | --- |
| 18-29 | 1.04 |
| 30-44 | 1.13 |
| 45-64 | 1.31 |
| 65+ | 1.84 |

## 4. Randevu Özeti

- **Toplam Randevu:** 2000 | **İptal Oranı:** %23.2 | **Doktor Başına Ortalama:** 83.3
- **Zaman Dilimi:** {'Sabah': 954, 'Öğleden Sonra': 1046}

| Durum | Adet |
| --- | --- |
| Tamamlandı | 641 |
| Gelmedi | 158 |
| İptal Edildi | 464 |
| Onaylandı | 455 |
| Beklemede | 282 |

### Poliklinik Bazlı Randevular

| Poliklinik | Randevu Sayısı |
| --- | --- |
| Kardiyoloji | 190 |
| Nöroloji | 190 |
| Üroloji | 187 |
| Dahiliye | 180 |
| Göğüs Hastalıkları | 180 |
| Gastroenteroloji | 176 |
| Göz Hastalıkları | 173 |
| Dermatoloji | 169 |
| Ortopedi | 161 |
| Psikiyatri | 160 |
| Kulak Burun Boğaz | 159 |
| Kadın Hastalıkları ve Doğum | 75 |

## 5. Şikayet & Triyaj Özeti

- **Toplam Şikayet:** 3000 | **Ort. Etkin Aciliyet Skoru:** 1.68
- **Aciliyet Dağılımı:** {'Normal': 2236, 'Öncelikli': 628, 'Acil': 136}

| Kanal | Şikayet Sayısı |
| --- | --- |
| ALO 182 Telefon | 783 |
| Mobil Uygulama | 744 |
| Chatbot | 738 |
| Web | 735 |

## 6. No-Show Analizi

- **Genel 24 Aylık No-Show Oranı:** %19.1
- **Risk Sınıfı Dağılımı:** {'Orta': 182, 'Düşük': 515, 'Yüksek': 285, 'Veri Yok': 18}

| Yaş Grubu | 24 Aylık No-Show Oranı (%) |
| --- | --- |
| 18-29 | 26.9 |
| 30-44 | 19.0 |
| 45-64 | 20.6 |
| 65+ | 13.4 |


| Risk Sınıfı | Randevulardaki Gerçek 'Gelmedi' Oranı (%) |
| --- | --- |
| Düşük | 0.0 |
| Orta | 7.8 |
| Yüksek | 53.7 |

## 7. Poliklinik & Çalışma Saati Kapasitesi (Çekirdek 3)

- **Poliklinik Sayısı:** 12 | **Aktif Hafta İçi Slot:** 960 | **Pasif Hafta Sonu Slot:** 384

