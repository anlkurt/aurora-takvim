# Aurora CS2 Takvimi

Aurora Gaming'in Counter-Strike maçlarını Apple Takvim'e abone olunabilir bir takvim
olarak ekler. Yeni maçlar, saat değişiklikleri ve belli olan rakipler takvime kendiliğinden
gelir. Her maçtan **1 saat** ve **5 dakika** önce hatırlatma gelir.

**Takvim adresi:** `https://anlkurt.github.io/aurora-takvim/aurora.ics`

## Apple Takvim'e ekleme

1. Mac'te Takvim → **Dosya → Yeni Takvim Aboneliği…** → adresi yapıştırın → Abone Ol.
2. Açılan pencerede:
   - **Konum:** iCloud (iPhone ve iPad'de de görünmesi için)
   - **Sil: Uyarıları** ve **Uyarıları yok say** kutuları **işaretsiz** olmalı (yoksa hatırlatmalar gelmez)
   - **Otomatik yenile:** Her saat

## Nasıl çalışır?

- `aurora_takvim.py` maçları [Liquipedia](https://liquipedia.net/counterstrike/Liquipedia:Matches)'nın
  yaklaşan maçlar sayfasından çeker (HLTV otomatik erişimi engellediği için Liquipedia kullanılıyor).
- Liquipedia yalnızca yaklaşan ve son günlerin maçlarını gösterdiği için biten maçlar
  `docs/aurora.json` dosyasında saklanır; geçmiş maçlar skorlarıyla takvimde kalır.
- Liquipedia GitHub sunucularının IP'sini engellediği için güncelleme Mac'te yapılır:
  `mac_guncelle.sh` launchd ile her saat çalışır, değişiklik varsa dosyaları GitHub'a gönderir;
  GitHub Pages takvimi yukarıdaki adresten yayınlar. Mac kapalı veya uykudayken takvim
  güncellenmez, açılınca kaldığı yerden devam eder.
- Etkinlik süresi seri uzunluğuna göredir (Bo1: 1 saat, Bo3: 3 saat, Bo5: 5 saat).

Maç verisi Liquipedia'dan alınmıştır ve [CC-BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) lisanslıdır.
