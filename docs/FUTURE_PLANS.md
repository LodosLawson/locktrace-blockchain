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

## 6. Opsiyonel Gizli Node (Stealth Mode — `--stealth`) & Lokasyonsuz P2P Mimarisi
- **Tasarım Kararı (Opt-In / Varsayılan Değil):**
  - Gizli mod **varsayılan olmayacaktır**; standart nodelar yüksek hız için normal internet (Clearnet) üzerinden çalışmaya devam eder.
  - İsteyen operatörler ve gizlilik odaklı topluluk grupları `node_runner.py --stealth` (veya arayüzden seçilebilir mod) ile düğümlerini **opsiyonel olarak** gizli modda çalıştırarak hem kendi fiziksel lokasyonlarını hem de kendilerine bağlanan kullanıcıları koruyabilecektir.
- **Seçilen En Güvenli Mimari:** **Tor v3 Onion Services (`.onion`) + `1,000 BCT` Stake Kimliği + Hibrit Köprü Nodelar**
  - Her gizli node otomatik bir Tor v3 servisi (`...onion:5000`) açar; gerçek IP ve fiziksel lokasyon ağa asla duyurulmaz, port açma gerekmez, uçtan uca şifrelidir (MITM bağışıklığı).
  - Hem Clearnet hem `.onion` bağlı gönüllü hibrit nodelar gizli ve açık nodelar arasında köprü kurar (ağ bölünmesi oluşmaz).
  - *(İleride 2. fazda Tor engelli bölgeler için yedek olarak I2P `.b32.i2p` eklenebilir.)*
- **Güvenlik Açığı Oluşturmamak İçin Zorunlu 4 Uygulama Kuralı:**
  1. **Sybil / Eclipse Koruması:** `.onion` adresleri ücretsiz üretilebildiği için Quorum ödülleri yalnızca zincir üstü **`1,000 BCT` kilitli Validator Stake + SECP256k1 imzası** ile sınırlandırılır; peer listesinde `.onion` / clearnet dengesi zorunlu tutulur.
  2. **SSRF & DNS Sızıntısı Engeli:** Mevcut SSRF kalkanı (`127.0.0.1`, `10.x`, `192.168.x` engeli) korunur; `.onion` trafiği yalnızca yerel Tor SOCKS5 (`socks5h://`, uzaktan DNS çözümlemeli) üzerinden çıkar.
  3. **Sıfır IP Sızıntısı İzolasyonu:** `--stealth` modundaki bir node asla doğrudan açık IP'sinden HTTP isteği atmaz ve kendi açık IP'sini `peers` listesine yazmaz.
  4. **Slowloris / Tor DoS Koruması:** Gizli peer bağlantılarında sıkı zaman aşımı (`8 sn`), eşzamanlı bağlantı tavanı ve **Compact Block Relay (~7.5 KB)** limiti zorunlu tutulur.
