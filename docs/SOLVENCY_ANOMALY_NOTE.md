# LockTrace Mainnet — Solvency Anomaly & VPS Security Note

**Tarih:** 2026-12-13  
**Kapsam:** `/api/v1/health` → `"solvency_ok": false` kök neden analizi ve VPS güvenlik optimizasyonu kaydı.

---

## 1. `solvency_ok: false` Kök Nedeni (Kritik Not — Unutulmamalı)

### Belirti
- Canlı mainnet `/api/v1/health` yanıtında `"solvency_ok": false` dönüyor.
- `core/blockchain.py` → `check_solvency_quick()` içinde negatif bakiye veren tek adres:
  - **Adres:** `BCTa3cf1fe94acd83ea39b247665ccb8fcee080cb44`
  - **Görünür Bakiye (`_confirmed_units_map`):** `-98,996,800,000` atomic unit (`-989.96800000 BCT`)

### Tam Kök Neden (Blok #476 → Blok #1098 Tarihsel Muhasebe İzi)
- **Blok #476** içinde eski (legacy) formatta kaydedilmiş bir `bns_accept_offer` işlemi bulunuyor (`test.bct`, `offer_id: bno_279961679d2b`):
  - `sender` (teklif veren / bidder): `BCT3fec00e39c728050c1f1cef4cbe78fcc85881572`
  - `receiver` (satıcı / seller): `BCTa3cf1fe94acd83ea39b247665ccb8fcee080cb44`
  - `amount`: `1000.0 BCT`, `fee`: `10.0 BCT`, `net_amount`: `990.0 BCT`
- `core/blockchain.py` satır `779–798` (`_apply_tx_to_ledger_maps`) fail-closed güvenlik kuralı nedeniyle yalnızca yeni (canonical) formatı (`sender == extra["seller"]`) işleyip legacy formatta erken `return` ediyor.
- **Kritik Bulgu (Blok #1098):** Bu fail-closed kural devredeyken `BCT3fec00e39...` adresi Blok #476'da `1000 BCT` düşülmeden kalan tüm bakiyesini (yaklaşık 63.88M BCT) transfer edip **Blok #1098'de `wallet_burn` ile cüzdanı kalıcı olarak kapatmış (`0.00000000 BCT`)**.
- Dolayısıyla:
  - Mevcut kural korunduğunda: `BCTa3cf1fe94...` adresi `-989.968 BCT` görünür (`BCT3fec00e39...` = `0 BCT`).
  - Blok #476 geriye dönük uygulandığında: `BCTa3cf1fe94...` `+0.032 BCT` olur, ancak bu kez Blok #1098'de yakılmış olan `BCT3fec00e39...` adresi `-1000.0 BCT` görünür.
- **Sonuç:** Değiştirilemez (immutable) erken mainnet geçmişinde (Blok `#476` → `#1098`) kalmış tek seferlik **1.000 BCT'lik tarihsel muhasebe artefaktıdır**; günümüzdeki `bns_accept_offer` (v2.32+ escrow + canonical format) ve mevcut konsensüs kuralları tamamen güvenlidir. Mainnet determinizmini bozmamak için tarihsel replay kuralına dokunulmamıştır.

### Gelecekte `solvency_ok: true` Yapılmak İstenirse
- `check_solvency_quick()` yalnızca **yeni/beklenmeyen** negatif bakiyeleri alarm verecek şekilde, bu bilinen tek tarihsel erken-blok artefaktını (`BCTa3cf1fe94...` için `-98996800000` atomic unit eşiği) açıkça belgelendirilmiş bir `HISTORICAL_LEGACY_DEFICIT_ALLOWLIST` ile ayırabilir — böylece yeni bir gerçek solvency ihlali anında `false` dönerken, bilinen eski test bloğu yanlış pozitif üretmez.

---

## 2. 2026-12-13 VPS Güvenlik Optimizasyonu Özeti

### Tamamlananlar
- `salong-saman` Nginx yapılandırması (`/etc/nginx/sites-enabled/salong-saman` ve `sites-available`) kaldırıldı.
- `deploy/nginx_ssl.conf` ve canlı `/etc/nginx/sites-available/blockchaint` güncellendi:
  - Port `443` için doğrudan IP / bilinmeyen Host isteklerini düşüren `default_server` (`return 444;`) eklendi.
  - Flask ile çakışan tekrarlı güvenlik başlıkları `proxy_hide_header` ile gizlendi; tek ve tutarlı Nginx güvenlik başlık katmanı (CSP `frame-src` dahil) aktif edildi.
- `/opt/blockchaint/.env` içindeki tekrarlı `BCT_CORS_ORIGINS` satırı kaldırıldı (tek yetkili kaynak: `/etc/locktrace-app/app.env`).
- `core/blockchain.py` içindeki Genesis node `endpoint` alanı `http://129.151.205.219:5000` yerine `https://locktrace.space` olarak güncellendi ve canlıya alındı.
- Fail2ban üzerine `nginx-limit-req` ve `nginx-botsearch` jail'leri (`/etc/fail2ban/jail.d/nginx-locktrace.conf`) eklendi (toplam 3 aktif jail: `sshd`, `nginx-limit-req`, `nginx-botsearch`).

### Sonraya Bırakılan / Takipteki Maddeler
- **Ubuntu 20.04.6 LTS (EOL):** İleride Ubuntu 22.04/24.04 LTS yükseltmesi/taşıması planlanacak.
- **Otomatik Günlük Yedekleme:** Blok üretimi arttığında SQLite `.backup` tabanlı günlük/off-site yedekleme cron'u eklenmesi önerilir.
- **Bridge Relayer:** Gas bakiyesi (`0.000223 ETH`) ve saatlik 409 veren `brg_4104053423d5fff94666595f` kaydı kullanıcı kontrolünde.
