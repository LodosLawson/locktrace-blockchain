# BlocTag / LockTrace — Gelecekteki Planlar (Future Plans)

> **Durum:** Taslak / Vizyon Notu (Draft Roadmap Idea)  
> **Tarih:** 2026-11-28  
> **Odak:** İfade Özgürlüğü, Sansürsüzlük ve Kullanıcı IP Gizliliği (Privacy & Censorship Resistance)

---

## Vizyon: Özgür Düşünce ve Sıfır İz (Zero-Trace) Mimarisi

BlocTag / LockTrace'in temel amacı, insanların düşüncelerini sansürsüz ve özgürce paylaşabilmesidir. Blokzincir verisi (`blockchain.db` ve bloklar) halihazırda kullanıcı IP adreslerini **asla kaydetmez**; ancak gelecekteki sürümlerde kötü niyetli aktörlerin veya devletlerin sahte düğüm (node) / RPC açarak ya da sunucu loglarını inceleyerek `IP ↔ BCT adresi` eşleştirmesi yapmasını teknik olarak imkânsız hale getirmek için aşağıdaki mimari geliştirmeler planlanmaktadır:

---

## 1. Zero-Log (Sıfır IP Logu) Sunucu & RPC Politikası
- **Hedef:** Sunucu diskleri ele geçirilse dahi geçmişte hangi IP'nin hangi gönderiyi veya işlemi yaptığına dair hiçbir iz bulunmaması.
- **Uygulama Fikri:**
  - Nginx erişim loglarında kaynak IP'leri maskelemek (`0.0.0.0`) veya yazma endpoint'leri için disk loglamasını kapatmak.
  - Rate-limit, anti-bot ve anti-abuse sayaçlarını yalnızca **RAM (bellek)** içinde kısa süreli (TTL) tutmak ve asla diske yazmamak.
  - Uygulama loglarında (`server.py`) kullanıcı cüzdan adresi ile gerçek IP'nin aynı satırda loglanmasını kaldırmak.

## 2. Dandelion++ Tarzı P2P İşlem Yayılımı (Stem → Fluff)
- **Hedef:** P2P ağı dinleyen dış gözlemci düğümlerin bir işlemin ilk hangi düğümden/IP'den çıktığını istatistiksel olarak tespit edememesi.
- **Uygulama Fikri:**
  - Yeni bir işlem geldiğinde tüm eşlere (peers) anında yayınlamak yerine önce rastgele seçilmiş 1–2 komşu düğüm üzerinden sessizce aktarmak (*stem* aşaması), ardından ağın geneline yaymak (*fluff* aşaması).
  - Küçük rastgele yayılım gecikmeleri ile zamanlama (timing correlation) analizlerini zorlaştırmak.

## 3. Ücretli Paylaşımlar İçin Tor / VPN Dostu Yayın Modeli
- **Hedef:** Yüksek riskli bölgelerdeki kullanıcıların Tor veya VPN üzerinden güvenle ve sansürsüz paylaşım yapabilmesi.
- **Uygulama Fikri:**
  - Ücretsiz Hazine hoş geldin bonusu (`1.00 BCT`) Tor çıkış düğümleri için kapalı kalmaya devam eder (spam/Sybil koruması).
  - Ücretli zincir üstü eylemler (`space_post` `0.10 BCT`, `room_topic` `0.25 BCT` vb.) ekonomik maliyetle zaten spam'e karşı korunduğu için, ileride Tor/onion RPC geçidi üzerinden güvenle desteklenebilir.

## 4. Çoklu Topluluk RPC & Doğrulanmış İstemci (Anti-Eclipse)
- **Hedef:** Tek bir RPC düğümüne bağımlılığı kaldırmak ve kötü niyetli/sahte RPC'lerin kullanıcı trafiğini tek noktada toplamasını önlemek.
- **Uygulama Fikri:**
  - İstemcinin okuma ve yazma isteklerini farklı bağımsız topluluk RPC'leri arasında rastgele döndürebilmesi.
  - Mevcut ECDSA + SHA-256 **On-Chain Frontend Integrity Shield** ile birleştirilerek, kullanıcıların her zaman orijinal ve müdahale edilmemiş arayüzle etkileşim kurmasının garanti edilmesi.

## 5. İleri Araştırma (v3.0+ Hedefleri)
- Opsiyonel **zk-SNARK** korumalı transferler.
- SECP256k1 üzerinden uçtan uca şifreli (**E2EE ECDH**) merkeziyetsiz direkt mesajlaşma.
- Geçici köprü (`15–50 BCT`) ve Layer-1 transfer (`Min 3 BCT`) güvenlik limitlerinin ağ olgunlaştıkça kademeli olarak kaldırılması.
