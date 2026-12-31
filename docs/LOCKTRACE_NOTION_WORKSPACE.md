# 🛡️ LockTrace (BCT) — Master Proje Çalışma Alanı, Teknik Dokümantasyon & Pazarlama Referans Rehberi

> 💡 **Bu Dokümanın Amacı:**  
> Bu çalışma alanı; **LockTrace Layer-1 Blokzincir Ekosisteminin** bugüne kadar tamamlanan tüm teknik altyapısını, mimari haritasını, güncel ilerleme durumunu, gelecekte yapılması gereken geliştirmeleri (Roadmap) ve **reklam/pazarlama çalışmalarında doğrudan kaynak olarak kullanılacak** içerik stratejilerini tek bir merkezde toplamak için hazırlanmıştır.
>
> **Notion'a Tek Tıkla Aktarım:** Notion sol menüsünden **`Import` -> `Text & Markdown`** seçeneğine tıklayıp bu dosyayı (`docs/LOCKTRACE_NOTION_WORKSPACE.md`) seçerek tüm tabloları, görev listelerini ve başlıkları doğrudan Notion sayfanıza aktarabilirsiniz.

---

## 📌 1. Proje Kimliği & Resmi Kanallar (Quick Links)

| Kategori | Detay / Bağlantı | Durum |
| :--- | :--- | :--- |
| **Proje Adı** | **BlocTag: Decentralized Layer-1 Blockchain (Developed by LockTrace)** | 🟢 Aktif |
| **Geliştirici / R&D** | **Developed by LockTrace** | 🟢 Aktif |
| **Yerel Coin Sembolü** | **BCT** (BlockChain Trace / BlocTag) | 🟢 Mainnet |
| **Maksimum Arz** | **1,000,000,000,000.00 BCT** (1 Trilyon - Genesis'te Sabitlenmiş, Sıfır Enflasyon) | 🔒 Kilitli |
| **Canlı Web3 Portalı & DApp** | [https://locktrace.space](https://locktrace.space) | 🟢 Online (Stockholm VPS) |
| **Base L2 (EVM) Kontratı (wBCT)** | [`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`](https://basescan.org/token/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28) | 🟢 Doğrulanmış (BaseScan) |
| **Resmi X (Twitter)** | [@bloctag](https://x.com/bloctag) | 🟢 Aktif |
| **Resmi Telegram Duyuru Kanalı** | [@LOCKTRACESPACE](https://t.me/LOCKTRACESPACE) | 🟢 Aktif |
| **Resmi Telegram Topluluk Grubu** | [https://t.me/+boFrw-gPj0g5ODEy](https://t.me/+boFrw-gPj0g5ODEy) | 🟢 Aktif |
| **Resmi Instagram** | [@bloctag](https://www.instagram.com/bloctag) | 🟢 Aktif |
| **Resmi YouTube** | [@bloctag](https://youtube.com/@bloctag) | 🟢 Aktif |
| **Resmi TikTok** | [@bloctag](https://www.tiktok.com/@bloctag) | 🟢 Aktif |
| **GitHub Kaynak Kodu** | [LodosLawson/locktrace-blockchain](https://github.com/LodosLawson/locktrace-blockchain) | 🟢 Açık Kaynak |
| **Resmi İletişim E-Posta** | `locktracetoken@gmail.com` / `locktracetoken+space@gmail.com` | 🟢 Aktif |

---

## 📊 2. Neredeyiz? Neleri Tamamladık? (Tamamlanan Geliştirmeler Raporu)

Aşağıdaki modüllerin tamamı sıfırdan geliştirilmiş, güvenlik testlerinden geçirilmiş ve canlı ana ağda (**Mainnet**) aktif olarak çalışmaktadır:

### ✅ A. Layer-1 Blokzincir Çekirdeği & Ekonomik Kurallar
- [x] **1 Trilyon Sabit Arz:** Genesis Blok (`Blok #0`) ile üretildi. Sonradan coin basımı (minting) matematiksel olarak imkansızdır.
- [x] **Üç Kademeli Hibrit Konsensüs (%50 PoW + %40 BFT Quorum + %10 Gözlemci Staking):** Hem SHA-256 Proof-of-Work madenciliği hem de doğrulayıcı düğümlerin (Validator Nodes) ECDSA imzalı oylaması ile bloklar mühürlenir.
- [x] **Otomatik İşlem Ücreti & Arz Daraltma (%1 Fee):**
  - Her transferdeki %1 kesintinin **%50'si Hazine Kasasına (`BCT_HAZINE_...`) geri dönerek** dolaşımdaki arzı daraltır.
  - Kalan **%50'si ise %50 Blok Madencisine (%25 net), %40 Aktif Doğrulayıcı Quorum'a (%20 net) ve %10 Gözlemci Staking Havuzuna (%5 net)** ödül olarak dağıtılır.
- [x] **Hoş Geldin Hibe Sistemi (1.00 BCT):** Yeni oluşturulan her cüzdana ağ kullanımını başlatabilmesi için Hazine'den otomatik 1 BCT tanımlanır (Sybil ve bot korumalı).
- [x] **SQLite WAL & SPV Merkle Kanıtı:** Yüksek hızlı `sqlite-wal` depolama motoru ve her işlemin blok içinde kriptografik olarak doğrulanmasını sağlayan Merkle Tree (SPV Proof) yapısı.

### ✅ B. Non-Custodial Cüzdan & Kriptografi
- [x] **BIP-39 12 Kelime Kurtarma İfadesi (Mnemonic):** Standart 12 kelimelik tohum cümlesi ile deterministik özel anahtar üretimi.
- [x] **SECP256k1 ECDSA İmzalar:** Hiçbir özel anahtar (private key) sunucuya gönderilmez. Tüm transfer, beğeni, yorum, alan adı alımı ve teklif işlemleri **kullanıcının tarayıcısında (client-side)** imzalanır.

### ✅ C. BlocTag (Sansürsüz On-Chain Sosyal Medya & İçerik Ekonomisi)
- [x] **Zincir Üstü Gönderi Paylaşımı (`space_post` - 0.10 BCT):** Düşünceler doğrudan blokzincir bloklarına yazılır, silinemez ve sansürlenemez.
- [x] **Doğrudan İçerik Üretici Telifi (Creator Royalties):**
  - **Beğeni (`space_like` - 0.01 BCT):** Beğeni ücretinin **+0.008 BCT'si (%80) anında içerik sahibinin cüzdanına** yatar. Fotoğraflarda beğeni 0,05 BCT'dir.
  - **Yorum (`space_comment` - 0.02 BCT):** Yorum ücretinin **+0.016 BCT'si (%80) doğrudan içerik sahibine** ödenir. Fotoğraflarda yorum 0,07 BCT'dir.
  - **Takip (`space_follow` - 1.00 BCT):** Takip ücretinin **+0.50 BCT'si (%50) doğrudan içerik sahibine** ödenir (%20 Hazine, %30 Madenci/Validator).
  - **Bahşiş (`space_tip`):** %0 komisyonla içerik üreticisine doğrudan BCT gönderimi.
- [x] **Hibrit Batching Sequencer (Zaman + Kota):** Beğeniler 20 saniye veya 15 adet kotasıyla, yorumlar 50 saniye veya 10 adet kotasıyla tek blokta birleştirilerek zincir şişmesi (bloat) önlenir.
- [x] **Akıllı `#` Etiketleme & Bahsetme (Mention) Sistemi:** Gönderi veya yorumlarda `#BCT...` cüzdan adresi ya da `#isim.bct` alan adı etiketlendiğinde, ilgili cüzdan veya alan adı sahibine anında bildirim gönderilir.
- [x] **Gelişmiş Kullanıcı Profili Modalı:** Kullanıcının `@handle.bct` kimliği, rol rozeti (Validator / Community Member), cüzdan bakiyesi, kazandığı telif gelirleri, gönderileri, sahip olduğu `.bct` alan adları ve zincir üstü işlem geçmişi tek ekranda sunulur.
- [x] **On-Chain Soulbound Profil Avatarları (Bonding Curve):** Devredilemez/satılamaz zincir üstü avatar varyantları (`0.10 BCT` başlangıç + her mint'te `%25` artış; donatma/çıkarma `0.20 BCT`, değiştirme `0.40 BCT`; gelir dağılımı `%30 Hazine / %70 Blok Ödül Havuzu`).
- [x] **Konsensüs & Depolama Sertleştirmesi:** Kümülatif LWMA zorluk ayarlaması, SQLite'a kalıcı yazılan Post-Block `2/3` BFT Finality checkpoint'i (`finalized_height`), çoklu worker uyumlu artımlı mempool birleştirmesi ve Base L2 köprü `blockHash` kanonik doğrulaması.

### ✅ D. BNS (`.bct` Blokzincir Alan Adı Sistemi & İkincil Pazar Yeri)
- [x] **Kademeli Alan Adı Fiyatlandırması:** 3 karakter (100 BCT), 4 karakter (50 BCT), 5+ karakter (10 BCT).
- [x] **%80 Hazine Havuzu Dönüşü & %20 Madenci Ödülü:** Yeni alınan her `.bct` alan adı ücretinin **%80'i Hazine Kasasına (`Treasury Vault`) geri dönerek dolaşımdaki arzı azaltır**, **%20'si ise aktif PoW madencilerine ve doğrulayıcı düğümlere** dağıtılır.
- [x] **İkincil Pazar Yeri (Sabit Fiyatlı Satış):** Alan adı sahipleri `.bct` isimlerini istedikleri fiyattan satışa çıkarabilir; alıcı tek işlemle ödemeyi yapar ve mülkiyet atomik olarak devredilir.
- [x] **Non-Custodial Teklif Verme (Make Offer / Escrow) Sistemi:**
  - Satışta olmayan veya fiyatı yüksek bulunan herhangi bir `xxx.bct` alan adına kullanıcılar BCT teklifi (`bns_offer`) verebilir.
  - Teklif tutarı zincir üstü güvenli emanet (Escrow) hesabında kilitlenir.
  - İsim sahibi teklifi kabul ederse (`bns_accept_offer`) para satıcıya (%1 protokol kesintisiyle), isim alıcıya anında geçer. İptal edilirse (`bns_cancel_offer`) kilitli BCT anında teklif sahibine iade edilir.
- [x] **Tam Satış Geçmişi & Analitik (Sales History Tape):** Bir alan adı kaç kez el değiştirirse değiştirsin (ister doğrudan pazar yeri satışı, ister kabul edilen teklif olsun) tüm geçmiş satışları, hacmi ve fiyat grafiği kaydedilir.

### ✅ E. Base L2 Köprüsü (`wBCT` Cross-Chain Bridge)
- [x] **1:1 Teminatlı Köprü:** LockTrace L1 üzerindeki BCT'ler `BCT_BRIDGE_VAULT` kasasında kilitlenerek Base Mainnet (EVM) üzerinde 1:1 oranında **Wrapped BCT (`wBCT`)** olarak basılır veya ters yönde yakılarak L1'e geri çekilir.
- [x] **Otomatik Relayer Servisi (`blockchaint-relayer.service`):** Zincirler arası transferleri 7/24 dinleyen ve doğrulayan otonom köprü servisi.

### ✅ F. Gerçek Zamanlı Bildirim & PWA Altyapısı
- [x] **VAPID Web Push Bildirimleri:** Kullanıcı sitede veya uygulamada olmasa bile (iOS Safari PWA, Android Chrome, Masaüstü) cüzdanına BCT geldiğinde, gönderisine beğeni/yorum/bahşiş geldiğinde, `#` ile etiketlendiğinde veya alan adına teklif geldiğinde telefonuna/bilgisayarına anında bildirim düşer.
- [x] **Uygulama İçi Bildirim Kutusu (Notification Bell):** Hem uygulama açıkken hem arka planda gelen tüm bildirimler senkronize olarak bildirim kutusunda saklanır ve okundu olarak işaretlenebilir.

### ✅ G. Kriptografik Arayüz Güvenliği & Denetim (Security Hardening)
- [x] **Comprehensive Audit Hardening & On-Chain Integrity (`v2.8.4`):** LT-01..07, LT-WEB-01..02, LT-SOL-01..02, LT-NGX-01, LT-RST-01, LT-OPS-01, LT-TWB-01, LT-POW-01, LT-MRK-01..02, LT-CRY-01, LT-GPU-01, BUG-01..05, LT-SRV-01, NEW-01..07 kapatmaları: Systemd gizli anahtar güvenliği, URL regex placeholder izolasyonu, Coinbase CSP ve Nginx miras koruması, sahte verified alıntı engeli, WrappedBCT un-indexed event logu, atomik indeks referans takası ve .env inline yorum desteği.
- [x] **On-Chain Frontend Sealing (`v2.8.4`):** `index.html` ve `sw.js` dosyalarının SHA-256 özetleri ve IPFS CIDv1 adresleri resmi otorite anahtarıyla imzalanıp doğrudan blokzincir bloğuna mühürlenir. Kullanıcı tarayıcısı arayüzün değiştirilmediğini (`verified: true`) kriptografik olarak doğrular.
- [x] **P2P Compact Block Relay & State Snapshot Fast Sync (`v2.7.0`):** BIP-152 %90+ bant genişliği tasarrufu, deterministik durum özeti (state root) ile saniyeler içinde düğüm kurulumu ve OpenCL GPU donanım madencilik motoru.
- [x] **Derinlemesine Güvenlik Taraması:** Sybil saldırı engelleri, kendi kendine sahte hacim (wash-trading) engeli, SQLite WAL kilit koruması, XSS temizliği ve hız sınırlandırma (Rate Limiting) tamamlandı.

---

## 🗺️ 3. Sistem Mimarisi: Neyin Nerede Olduğu (Kod ve Sunucu Haritası)

Projenin teknik yapısını hızlıca anlamak ve referans almak için dosya haritası:

```
BlockChainT/
├── core/
│   ├── blockchain.py        # L1 Blokzincir kalbi: Blok üretimi, PoW, BFT Quorum, BNS (.bct), Space, Compact Block, State Snapshot
│   ├── storage.py           # SQLite-WAL veritabanı motoru: Blokları, işlemleri ve durum (state) verilerini kalıcı saklar
│   ├── wallet.py            # SECP256k1 ECDSA anahtar çifti üretimi, adres türetimi (BCT...) ve imza doğrulama
│   ├── mnemonic.py          # BIP-39 12 kelimelik kurtarma cümlesi (Seed Phrase) motoru
│   ├── gpu_miner.py         # OpenCL C kernel ile GPU donanım hızlandırmalı PoW madencilik motoru (v2.7.0)
│   ├── native_bridge.py     # Rust (crates/locktrace_core) ve OpenSSL çift motorlu köprü (Dual-Engine)
│   ├── bridge.py            # Base L2 <-> LockTrace L1 köprü doğrulama ve kilit mantığı
│   ├── bridge_relayer.py    # Base Mainnet kontratını dinleyen ve transferleri tamamlayan arka plan servisi
│   └── push_service.py      # VAPID tabanlı Web Push (iOS/Android/Web) bildirim gönderim motoru
├── crates/
│   └── locktrace_core/      # Rust native performans modülleri (crypto, merkle, pow, compact)
├── frontend/
│   ├── index.html           # Tüm Web3 Cüzdan, Explorer, Space Sosyal Ağ, BNS Pazar Yeri ve Dokümantasyon arayüzü (Tek Sayfa PWA)
│   ├── sw.js                # PWA Çevrimdışı Önbellek (Service Worker v34) ve Arka Plan Push Bildirim Dinleyicisi
│   ├── manifest.json        # Mobil uygulama kurulum (Add to Home Screen) tanım dosyası
│   └── integrity.json       # Arayüzün SHA-256 ve ECDSA kriptografik imza mühürü
├── scripts/
│   ├── sign_frontend.py     # Frontend dosyalarını imzalayıp integrity.json üreten güvenlik aracı
│   └── deploy_bns.py        # Canlı Oracle VPS sunucusuna otomatik yükleme, imzalama ve on-chain mühürleme scripti
├── server.py                # Ana Flask REST API Sunucusu, P2P Senkronizasyon ve Hybrid Batching Sequencer
└── node_runner.py           # Bağımsız Madenci (Miner) ve Doğrulayıcı (Validator) Node çalıştırma programı
```

### 🖥️ Sunucu ve Düğüm (Node) Topolojisi
1. **Ana Üretim Sunucusu (Mainnet Genesis & Seed Node):**
   - **Konum:** Oracle Cloud Stockholm (`129.151.205.219` / `https://locktrace.space`)
   - **Servisler:** `nginx` (SSL + Statik hızlandırma), `blockchaint.service` (Gunicorn/Flask L1 Node), `blockchaint-relayer.service` (Base L2 Köprü Relayer).
2. **Harici Doğrulayıcı & Madenci Düğümler (Validator Nodes):**
   - Yerel veya bulut tabanlı `node_runner.py` çalıştıran düğümler (Örn: `LockTrace-Ngrok-Validator` port `5050`). Ana ağa P2P bağlanır, blokları doğrular ve %40 Aktif Doğrulayıcı Quorum ödülü + %20 BNS ödül havuzundan pay kazanır.

---

## 🚀 4. Gelecek Yol Haritası (Roadmap): Neler Yapmalıyız?

Elimizdeki mevcut altyapı tam fonksiyonel bir Layer-1 seviyesindedir. Bundan sonraki büyüme ve geliştirme adımları:

### 📌 Faz 1: Kısa Vadeli Hedefler (Topluluk & Likidite Büyümesi)
- [ ] **Base L2 (Uniswap / Aerodrome) Likidite Havuzu (DEX Pool):**
  - Base ağındaki `wBCT` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) için USDC veya ETH paritesinde ilk merkeziyetsiz borsa (DEX) likidite havuzunun açılması ve canlı piyasa fiyatının oluşması.
- [ ] **Telegram & X Topluluk Botu Entegrasyonu:**
  - Yeni bir `.bct` alan adı alındığında, büyük bir BCT transferi yapıldığında veya yeni bir blok kazıldığında resmi Telegram kanalına (`https://t.me/+zsaG1qkAHZllZGIy`) otomatik bildirim atan **LockTrace Whale & BNS Bot** kurulması.
- [ ] **BlocTag Görsel & Medya Desteği (IPFS):**
  - Gönderilerde sadece metin değil, IPFS/Arweave üzerinden merkeziyetsiz görsel ve NFT paylaşımı.
- [ ] **Çoklu Dil Desteği (TR / EN Dil Seçici):**
  - Arayüzde tek tıkla İngilizce / Türkçe dil geçiş anahtarı.

### 📌 Faz 2: Orta Vadeli Hedefler (Ekosistem Genişlemesi)
- [ ] **Tarayıcı Eklentisi Cüzdanı (Chrome / Brave Extension):**
  - MetaMask benzeri, `window.locktrace` API'si sunan bağımsız tarayıcı eklentisi.
- [ ] **BNS `.bct` Alt Alan Adları (Subdomains) & Web3 Profil Sayfaları:**
  - Örneğin `kullanici.bct` sahibinin `pay.kullanici.bct` adresini oluşturabilmesi ve `locktrace.space/@kullanici.bct` şeklinde doğrudan paylaşılabilir kişisel Web3 kartvizit URL'leri.
- [ ] **Staking & Delegasyon Paneli:**
  - Kendi bilgisayarında node kuramayan kullanıcıların BCT'lerini aktif Validator düğümlerine delege ederek pasif gelir (ödül payı) kazanması.

### 📌 Faz 3: Uzun Vadeli Hedefler (Kurumsal & Küresel Ölçek)
- [ ] **CoinGecko & CoinMarketCap Başvuruları:**
  - Base DEX havuzu ve Explorer API uç noktaları (`/api/v1/stats`, `/api/v1/supply`) kullanılarak resmi listeleme başvurularının yapılması.
- [ ] **Akıllı Kontrat Sanal Makinesi (Light-VM / Token Factory):**
  - Kullanıcıların LockTrace L1 üzerinde kendi alt tokenlarını (BCT-20 standardı) tek tıkla üretebilmesi.
- [ ] **Mobil App Store & Google Play Yayını (TWA / Capacitor):**
  - Mevcut PWA yapısının imzalı APK/AAB ve iOS paketi olarak uygulama mağazalarına yüklenmesi.

---

## 📢 5. Reklam, Pazarlama ve Tanıtım Rehberi (Marketing Playbook)

Reklam çalışmalarında, sosyal medya gönderilerinde, influencer işbirliklerinde ve tanıtım videolarında referans alınacak **핵심 (Core) Değer Önerileri ve Hazır Metinler**:

### 🔥 Bizi Rakiplerden Ayıran 7 Güçlü Fark (Unique Selling Points - USP)
1. **Sadece Token Değil, Kendi Bağımsız Layer-1 Blokzinciri:** LockTrace başka bir ağın üzerinde sıradan bir token değildir; kendi PoW+BFT konsensüsü, kendi gezgini (Explorer), kendi cüzdanı ve kendi sosyal ağı olan bağımsız bir Layer-1 protokolüdür.
2. **İçerik Üreticisine Anında Kripto Kazandıran Sosyal Ağ (BlocTag):** Klasik sosyal medyada beğeni ve yorumlardan platformlar para kazanır. BlocTag'te gönderinize gelen **her beğeni ve yorumda anında cüzdanınıza BCT telifi (royalty) yatar.**
3. **Gerçek Deflasyonist Mekanizma (Arz Azaltma):**
  - Her transfer ücretinin **%50'si** Hazine Kasasına kilitlenir.
  - Her `.bct` alan adı kaydının **%80'i** Hazine Kasasına geri döner.
  - Ağ kullanıldıkça dolaşımdaki BCT miktarı sürekli daralır.
4. **Web3 Kimliği ve `.bct` Alan Adı Borsası (BNS):** Uzun ve karmaşık `BCT3fec...` adresleri yerine `@isim.bct` kullanıcı adınızla para alın, gönderin, etiketlenin ve alan adlarını açık artırma / teklif usulüyle alıp satın.
5. **Yeni Başlayanlara 1 BCT Anında Hediye (Zero-Friction Onboarding):** Kripto dünyasına yeni giren bir kullanıcı 10 saniyede cüzdanını oluşturur ve **anında 1.00 BCT hoş geldin hibesi** alarak hemen gönderi paylaşmaya veya transfer yapmaya başlayabilir.
6. **Hem Kendi L1 Ağı Hem Base L2 (EVM) Köprüsü:** İsteyen ultra düşük ücretli LockTrace L1 ağında işlem yapar, isteyen 1:1 köprü ile Base Mainnet (`wBCT`) ekosistemine geçer.
7. **Askeri Düzeyde Non-Custodial Güvenlik:** Özel anahtarlarınız asla sunucuya gitmez. Arayüz kodu bile her güncellemede blokzincire kriptografik olarak mühürlenir (`On-Chain Integrity Sealed`).

---

### 📱 Reklam Kampanyaları İçin Hazır Metin Şablonları (Copywriting)

#### 🎯 Kampanya 1: "Paylaştıkça Kazan" (Sosyal Medya / Viral Odaklı)
> **Başlık:** Beğenileriniz Sadece Kalp Değil, Kripto Kazandırsın! ⚡  
> **Metin:**  
> Klasik sosyal medyada saatlerinizi harcıyorsunuz ama tüm geliri platformlar alıyor.  
> **BlocTag** ile tanışın: Kendi Layer-1 blokzinciri üzerinde çalışan sansürsüz sosyal ağ!  
> ✅ Cüzdanını 10 saniyede aç, **1.00 BCT hoş geldin hediyeni** anında al.  
> ✅ Düşüncelerini paylaş, aldığın her beğeni ve yorumdan **anında cüzdanına BCT telifi** yatsın!  
> ✅ Kendi `.bct` Web3 alan adını tescille, teklif al, ticaret yap.  
> 🌐 Hemen Dene: https://locktrace.space  
> 💬 Telegram: https://t.me/+zsaG1qkAHZllZGIy

#### 🎯 Kampanya 2: `.bct` Alan Adı & Yatırımcı Odaklı (BNS Domain Rush)
> **Başlık:** Web3 Kimliğini Erken Kap: `.bct` Alan Adları ve Teklif Pazarı Canlıda! 🌐🔥  
> **Metin:**  
> `.eth` ve `.sol` alan adlarını ilk alanlar dijital kimliğin öncüleri oldu. Şimdi **LockTrace Name Service (`.bct`)** zamanı!  
> 🔹 Kısa ve değerli `.bct` isimlerini tescille.  
> 🔹 Ödenen BCT'nin **%80'i Hazine Havuzuna geri dönerek** dolaşımdaki arzı daraltır, **%20'si madencilere** dağıtılır!  
> 🔹 İster sabit fiyatla satışa koy, ister başkalarının alan adlarına **Non-Custodial Escrow** ile teklif ver.  
> 🔗 Cüzdanını Oluştur & İsmini Kap: https://locktrace.space

#### 🎯 Kampanya 3: Madenci & Doğrulayıcı (Validator Node) Odaklı
> **Başlık:** Kendi Bilgisayarını Bir Blokzincir Düğümüne (Node) Dönüştür! 🖥️⛏️  
> **Metin:**  
> Pahalı ASIC cihazlara gerek yok! LockTrace'in **Hibrit %50 PoW + %40 BFT Quorum + %10 Gözlemci Staking** mimarisiyle kendi doğrulayıcı düğümünü çalıştır:  
> ⚡ Blok üretim ödüllerinden **%40 Aktif Doğrulayıcı Quorum payı** kazan.  
> ⚡ Satılan her `.bct` alan adından **%20 madenci/doğrulayıcı havuzu payı** al.  
> ⚡ Ağın merkeziyetsizliğine güç kat, gerçek zamanlı Explorer'da kendi düğümünü izle!  
> 📖 Dokümantasyon & Kurulum: https://locktrace.space

---

### 🎬 Kısa Video / Reels / TikTok / Shorts Senaryo Akışı (30 Saniye)
1. **0-5 sn (Kanca / Hook):** *"Telefonunuzdan 10 saniyede kendi kripto cüzdanınızı açıp, ilk 1 BCT coininizi ücretsiz alabileceğinizi biliyor muydunuz?"* (Ekranda `locktrace.space` cüzdan oluşturma ve +1.00 BCT bildirim sesi gösterilir).
2. **5-15 sn (Özellik 1 - Sosyal Ekonomi):** *"Üstelik BlocTag'de yazdığınız her gönderiye gelen beğeni ve yorumlar size anında kripto telif geliri kazandırıyor."* (Ekranda bir gönderiye beğeni atılması ve telif sayacının artması gösterilir).
3. **15-23 sn (Özellik 2 - .bct Alan Adları):** *"Uzun cüzdan adresleriyle uğraşmayın; kendi `@isminiz.bct` alan adınızı alın, teklif verin ve alım-satım yapın."* (BNS Marketplace ve profil ekranı gösterilir).
4. **23-30 sn (Harekete Geçirici Mesaj / CTA):** *"Bağımsız Layer-1 blokzinciri LockTrace şu an canlıda! Profildeki linkten `locktrace.space`'e girin ve Telegram topluluğumuza katılın!"*

---

## 📋 6. Teknik Referans Özeti (Hızlı Bakış Tablosu)

| Parametre | Değer | Açıklama |
| :--- | :--- | :--- |
| **Network version** | `v2.40.0` | Standalone node observer/attestation hardening, on-chain photos, 80% creator royalties, V4 attestation rewards (#2000), `/uiv2/` tamper lock, O(N) core/bridge optimization & UI v2 desktop wallet (`v84`, Classic `v155`) |
| **Konsensüs** | `pow-v2-merkle-quorum` | %50 SHA-256 PoW + %40 ECDSA Validator Quorum + %10 Gözlemci (Observer) Staking |
| **Validator Teminatı** | `1.000,0 BCT` (Min 100 BCT Gözlemci) | %40 Quorum (1.000+ BCT + Düğüm) ve %10 Gözlemci Staking Havuzu (24 saat unbonding) |
| **Transfer Ücreti** | `%1.0` | %50 Hazine Havuzu Kilidi, %25 Madenci, %20 Aktif Doğrulayıcılar, %5 Gözlemciler |
| **BNS Kayıt Dağılımı** | `%80 / %20` | %80 Hazine Havuzuna Dönüş (Arz Azaltma), %20 Madenci & Validator |
| **BNS Pazar Yeri Komisyonu** | `%1.0` | İkincil satışlarda ve kabul edilen tekliflerde %1 protokol ücreti (`0.05 BCT` teklif ücreti) |
| **Gönderi / Beğeni / Yorum** | `0.10` / `0.01` / `0.02 BCT` | Beğeni ve yorumun %80'i yaratıcıya telif (fotoğrafta beğeni 0.05, yorum 0.07 BCT) |
| **Hazine Adresi** | `BCT_HAZINE_0000000000000000000000000000000000000000` | Rezerv, Hibe ve Arz Daraltma Havuzu |
| **Staking Kasası** | `BCT_STAKE_VAULT_00000000000000000000000000000000` | PoS Doğrulayıcı Teminat Kasası |
| **Köprü Kasası Adresi** | `BCT_BRIDGE_VAULT_000000000000000000000000000000000` | Base L2 `wBCT` 1:1 Karşılık Kasası |

---

## 🛡️ 7. LockTrace v2.5.0: Yüksek Verimlilik, Donma/Kilitlenme Koruması ve Dayanıklılık Mimarisi (Resilience Engine)

Yapılan stres testleri ve geleceğe yönelik çökme/darboğaz simülasyonları doğrultusunda geliştirilen v2.5.0 dayanıklılık paketi:

1. **Acil Durum LWMA Zorluk Gevşetme (Emergency Stall Recovery - Anti-Freeze):**
   - **Sorun:** Ağdaki madencilerin %90'ı aniden koptuğunda, 20 blokluk LWMA zorluk ayarı penceresi nedeniyle ağ yaklaşık 66 dakika boyunca blok üretememekte ve fiilen donmaktaydı.
   - **Çözüm:** Bloklar arası süre 120 saniyeyi (hedefin 6 katını) aştığında, geçen her 60 saniye için PoW zorluğu otomatik olarak 1 kademe gevşetilir. Ağdaki CPU madencileri hemen blok üretir ve zincir asla kilitlenmez. Yeni blok çıktığında standart LWMA mekanizması sorunsuz devralır.

2. **Dinamik Ücret Önceliklendirmesi & Spam Tahliyesi (Replace-By-Fee / Mempool Eviction):**
   - **Sorun:** Mempool 5,000 işleme ulaştığında yeni işlemlerin reddedilmesi, bir saldırganın minimum ücretli işlemlerle ağı kilitlemesine yol açabiliyordu.
   - **Çözüm:** Mempool dolduğunda gelen yeni işlem, havuzdaki en düşük ücretli işlemi tahliye eder (evict). Böylece gerçek transferler hiçbir zaman spam saldırılarıyla engellenemez.

3. **Sabit-Zamanlı Kriptografi Motoru (Constant-Time SECP256k1 & Minerva Koruması):**
   - **Sorun:** Eski `python-ecdsa` kütüphanesindeki Minerva zamanlama analizi zafiyeti (CVE-2024-23342), yan kanal ataklarına karşı risk oluşturmaktaydı.
   - **Çözüm:** Endüstri standardı OpenSSL C-çekirdekli `cryptography` motoruna geçildi. İmzalama ve doğrulama işlemleri sabit zamanlı (constant-time) ve ~2,200 TPS hızında çalışır hale getirildi.

4. **Ters İmleç (Reverse-Cursor) O(1) İşlem İndeksleme & Bellek Optimizasyonu:**
   - **Sorun:** Blok sayısı 100,000'i aştığında tüm zincirin RAM'de tutulması ve her sayfa isteğinde blokların baştan sona taranması OOM çökmesine (Out-Of-Memory) yol açıyordu.
   - **Çözüm:** Gezgin ve bakiye sorgularında O(1) sayaçlar ve SQLite `tx_lookup` indeksleri devreye alındı. Blok sorgulama performansı CPU yükü getirmeden 10 kat hızlandırıldı.

5. **Yerel Düğüm (`node_runner.py`) Senkronizasyonu:**
   - Yerel düğüm çalıştırıcısı v2.5.0 çekirdeği ile eşitlendi; dinamik zorluk geçişleri, P2P yedek tohum bağlantı dayanıklılığı ve bağlantı kopmalarında üstel geri çekilme (exponential backoff) eklendi.

---

## ⚡ 8. LockTrace v2.7.0: P2P Compact Block Relay, State Snapshot Fast Sync & GPU Hızlandırma Mimarisi

Merkeziyetsizlikten ve güvenlikten asla ödün vermeden hayata geçirilen üç dev yenilik:

1. **P2P Compact Block Relay (v2.6.0 - %90+ Bant Genişliği Tasarrufu):**
   - **Çalışma Mantığı:** Madenciler ve doğrulayıcı düğümler blok yayarken işlemlerin tamamını tekrar tekrar göndermez. Blok başlığı, prefilled coinbase işlemi ve mempool eşleştirmesi için 16 karakterlik kısa işlem kimlikleri (`short_ids`) iletilir.
   - **Merkeziyetsiz Güvenlik Koruması:** Düğüm, mempoolundaki işlemlerle bloğu yeniden birleştirir ve anında **Merkle Kökü (`merkle_root`)** kontrolü yapar. Eğer bir tek bayt bile uyuşmazsa veya eksik işlem varsa blok derhal reddedilir. Böylece ağdaki blok yayılma gecikmesi sıfıra yaklaşırken sıfır-güven (zero-trust) güvenliği %100 korunur.

2. **Merkeziyetsiz State Snapshot Warp Sync (v2.7.0 - Hızlı Kurulum):**
   - **Çalışma Mantığı:** Yeni bir doğrulayıcı düğüm kurulurken Genesis #0'dan itibaren yüz binlerce bloğu tek tek indirip saatlerce beklemek yerine, ağın anlık durum özeti (bakiye, nonce ve BNS kayıtları) indirilir.
   - **Merkeziyetsiz Güvenlik Koruması:** Snapshot körü körüne kabul edilmez! Snapshot'ın kanonik SHA-256 durum kökü (`state_root`) düğüm tarafından bağımsızca hesaplanır ve doğrulanır. Ardından düğüm son **1.000 bloğu (rolling window)** indirerek her bir işlemin imzasını, bakiyesini ve Quorum tasdiklerini eksiksiz doğrular. Sahte bakiye veya manipüle edilmiş snapshot enjekte edilmesi matematiksel olarak imkansızdır.

3. **GPU Madencilik Desteği (OpenCL Accelerated - NVIDIA / AMD / Intel):**
   - **Çalışma Mantığı:** `node_runner.py` içine standart Python `ctypes` kütüphanesi üzerinden çalışan sıfır bağımlılıklı yerel OpenCL C-bağlantısı eklendi.
   - **Donanım Uyumluluğu:** Bilgisayarda bulunan NVIDIA (Örn: GeForce RTX 3050), AMD Radeon veya Intel Arc GPU'ları otomatik algılanır. GPU mevcutsa paralel nonce taraması GPU üzerinden yüz binlerce H/s ile koşturulur; GPU bulunmayan cihazlarda ise çok çekirdekli CPU madenciliği kesintisiz devam eder.
   - **Kullanım Seçenekleri:** `--miner-engine {auto,gpu,cpu}` ve `--sync-mode {snapshot,full}` parametreleriyle tam kullanıcı denetimi sunulur.

---

## 🦀 9. LockTrace v2.8.0: Rust Core Hızlandırma, Çok Katmanlı Köprü & Tam Güvenlik Denetim Paketi

LockTrace v2.8.0 sürümü ile birlikte hayata geçirilen kritik performans ve güvenlik geliştirmeleri:

1. **Rust Native Hızlandırma Motoru (`crates/locktrace_core`):**
   - **Kriptografik Doğrulama:** SECP256k1 imza doğrulaması ve Merkle kök hesaplamalarında yüksek hızlı Rust çekirdeği.
   - **Lazy Chunking PoW:** Rayon iş parçacıklarında sıfır bellek ayırma (zero-heap allocation) ve `AtomicU64` ile hassas kümülatif hashrate telemetrisi.
   - **Çift Motorlu Mimari (Dual-Engine):** Rust modülü yüklü ise doğrudan native `.pyd` / `.so` çalışır; derleme olmayan ortamlarda Python OpenSSL motoru kesintisiz çalışır.

2. **Çok Katmanlı Köprü Güvenliği (LT-SOL-01):**
   - **Solidity Seviyesi (`contracts/WrappedBCT.sol`):** `burnToBridge` fonksiyonunda 43 karakterlik hedef BCT adresinin karakter karakter `[0-9a-fA-F]` hex kontrolü ve `BCT0000...` sıfır yakım adresine transfer engeli.
   - **Web3 Arayüz Koruması:** Kullanıcı Base'den L1'e çekim yaparken arayüz regex doğrulamasıyla hatalı veya sıfır adres girişini cüzdan onayına göndermeden engeller.
   - **Relayer Failsafe (`core/bridge_relayer.py`):** Doğrulanamayan veya hatalı adresli yakımlar `FAILED_INVALID_RECIPIENT` durumuna alınarak admin incelemesi için güvenceye alınır.

3. **Kriptografik Sosyal Gönderi İmzası (LT-WEB-01):**
   - Hızlı gönderi (`submitQuickComposePost`) fonksiyonuna `buildSignedAuthPayload` ve kanonik ECDSA imza doğrulaması eklendi; yetkisiz kimlik taklidi riski tamamen kapatıldı.

4. **DOM XSS Sanitizasyonu (LT-WEB-02):**
   - Sosyal akıştaki mention (`@`), hashtag (`#`) ve cashtag (`$`) girdileri `sanitizeJsAttr` ve `escapeHtml` ile katı sanitizasyondan geçirilerek XSS açıkları kapatıldı.

5. **Nginx HTTPS Zorunluluğu & Sıkılaştırılmış CSP (LT-NGX-01):**
   - Port 80 HTTP üzerinden `/api/` proxy kaldırıldı ve tüm trafik koşulsuz olarak 301 ile HTTPS'e yönlendirildi. CSP'den `unsafe-eval` temizlendi ve RPC çıkışları sınırlandırıldı.

6. **Thirdweb Engine EVM Adres & BigInt Güvenliği (LT-TWB-01):**
   - Pozitif tamsayı ve EVM adres format kontrolleri ile motor sağlamlaştırıldı.

---

## 🛡️ 10. LockTrace v2.8.1: Kapsamlı Güvenlik Açığı Denetimi, Testnet & 100k Bot Dayanıklılık Paketi

LockTrace v2.8.1 sürümü ile birlikte hayata geçirilen 6 kritik güvenlik açığı kapatması ve testnet doğrulamaları:

1. **Kriptografik Nöbetçi Nonce Ayrıştırması (LT-POW-01):**
   - `core/gpu_miner.py` ve `core/native_bridge.py` içindeki statik split değerleri yerine 128-bit kriptografik rastgele nöbetçi (`secrets.token_hex(16)`) ve kesin bayt ofset dilimlemesi kullanılarak işlem içeriğiyle madencilik durdurma (split DoS) saldırıları %100 engellendi.

2. **Katı SPV Merkle Kanıtı Doğrulaması (LT-MRK-01):**
   - Hedef hash ve Merkle root üzerinde 64 karakterli onaltılık (hex) doğrulaması getirildi, boş kanıt listeleri engellendi ve kardeş yönleri (`"left"` / `"right"`) hem Python hem Rust modülünde zorunlu kılındı.

3. **SECP256k1 Eğri Doğrulaması ve Sıkıştırılmış Anahtar Uyumu (LT-CRY-01):**
   - Rust (`crates/locktrace_core/src/crypto.rs`) tarafında SEC1 eğri noktası doğrulaması (`VerifyingKey::from_sec1_bytes`) eklenerek eğri dışı ($y^2 \ne x^3 + 7$) geçersiz anahtarlar reddedildi. Python cüzdanına 33-bayt sıkıştırılmış anahtar desteği eklenerek Rust ile %100 tam adres türetme eşitliği sağlandı.

4. **Merkle Tek Sayılı Yaprak Çakışma Savunması (LT-MRK-02 / CVE-2012-2459):**
   - Blok içindeki yinelenen sahte işlemler tespit edildiğinde zehirli sıfır kökü (`"0"*64`) döndürülerek blok zincirden geçersiz kılınır.

5. **EVM/L1 Köprü Adres Büyük/Küçük Harf Kanonikleştirmesi (LT-SOL-02):**
   - EVM yakım olaylarından gelen büyük harfli hex adresler L1 tarafında (`bridge.py`, `server.py`, `bridge_relayer.py`) otomatik küçük harfe dönüştürülerek fon kilitlenmesi önlendi.

6. **Çok İş Parçacıklı Madencilik Motoru & Doğru Telemetri (LT-GPU-01):**
   - `core/gpu_miner.py` içine `ThreadPoolExecutor` paralel işçi havuzu ve Rust Rayon öncelikli delegasyon entegre edildi, dürüst motor telemetrisi sağlandı.

7. **100.000 Aktif Kullanıcı Bot Ordusu & Sybil Testnet Benchmark:**
   - 100k bot cüzdanı, 5.000 işlem/blok mühürleme, Sybil musluk sömürüsü, çift harcama yarış koşulu ve doğrulayıcı stake kesintisi (slashing) testlerinin tamamından %100 başarıyla geçti.

---

## 🛡️ 11. LockTrace v2.8.2: Kritik Kriptografik & SPV Mantık Sertleştirmesi

LockTrace v2.8.2 sürümü ile hayata geçirilen 3 kritik mantık düzeltmesi:

1. **Sıfır-Baypas Açık Anahtar Adres Türetimi (`core/native_bridge.py`):**
   - Rust motorundan `None` dönen veya Python OpenSSL eğri doğrulamasına uymayan geçersiz/eğri dışı ($y^2 \ne x^3 + 7$) açık anahtarlar için ham SHA-256 fallback'i tamamen kaldırıldı. Geçersiz anahtarlarda anında `None` dönülerek sahte `BCT...` adresi üretimi engellendi.

2. **İstisna Tabanlı Merkle Kopya İşlem Engeli (CVE-2012-2459):**
   - Kopya veya yinelenen işlem içeren bloklarda `"0"*64` zehirli kök döndürme mantığı yerine açık `ValueError("CVE-2012-2459: Duplicate transaction hashes in block")` fırlatılması sağlandı. Kötü niyetli madencilerin blok başlığına `"0"*64` yazarak kopya işlemleri geçerli kılması riski tamamen ortadan kaldırıldı.

3. **Tek İşlemli Bloklar İçin SPV Kök Eşitlik Doğrulaması (`core/native_bridge.py`, `crates/locktrace_core/src/merkle.rs`):**
   - Tek işlemli bloklarda (yaprak == kök) Merkle kardeş adımları olmadığı için `proof_steps = []` boş gelir. Boş liste geldiğinde hedef işlem özeti ile Merkle kökü eşitse (`target_hash == merkle_root`) SPV doğrulaması `True` dönecek şekilde düzeltildi; tek işlemli blokların reddedilmesi hatası çözüldü.

---

## 🛡️ 12. LockTrace v2.8.3: Takipçi Telif Geçmişi, WrappedBCT Çift Basım Koruması & Madencilik Sertleştirmesi

LockTrace v2.8.3 sürümü ile hayata geçirilen 5 kritik düzeltme:

1. **Yaratıcı Takipçi Telifi İşlem Geçmişi (0.50 BCT Telif İndekslemesi):**
   - Bir kullanıcı bir yaratıcıyı takip ettiğinde ödenen 1.00 BCT'nin 0.50 BCT'si doğrudan takip edilen yaratıcıya aktarılır. İşlemin alıcısı teknik olarak `BCT_TREASURY_SYSTEM_REWARD_POOL` olduğu için arama sorgularında ve işlem geçmişinde yaratıcı adresi gözükmüyordu. `core/storage.py` içindeki `get_transactions_for_address` sorgusuna `extra_json LIKE '%"target": "..."%'` eklendi, `core/blockchain.py` ve arayüzde (frontend) `is_creator_follow_reward` bayrağı ile yaratıcının işlem geçmişinde yeşil `+ 0.5000 BCT` telif kazancı olarak listelenmesi sağlandı.

2. **WrappedBCT Kanonik Hash Çift Basım Koruması (BUG-02):**
   - `contracts/WrappedBCT.sol` içinde `mintFromBridge` fonksiyonuna `mapping(bytes32 => bool) public processedL1TxHashes;` haritası ve `_canonicalizeTxHash` dahili dönüştürücüsü eklendi. `locktraceTxHash` parametresinin büyük/küçük harf veya `0x` önekiyle değiştirilerek aynı L1 işleminin iki kez basılması (double-mint) riski matematiksel olarak engellendi.

3. **Madenci Tek Geçiş Döngüsü & İş Parçacığı Senkronizasyonu (BUG-01 & BUG-05):**
   - `core/native_bridge.py` ve `core/gpu_miner.py` içinde çözüm bulunamadığında (`ok == False`) aynı nonce aralığının 3 kez üst üste hesaplanması engellendi; Rust Rayon motorundan dönen sonuç doğrudan kabul edildi. Çoklu iş parçacıklı CPU madenciliğinde `f.result()` ardışık bloklama döngüsü yerine olay tabanlı bekleme (`found_flag.wait`) uygulandı ve geçersiz/negatif zorluklar sınırlandırıldı.

4. **Blok Gezgini Arama DoS Engeli (BUG-03):**
   - `server.py` `/api/v1/explorer/search` uç noktasında hazine veya madenci gibi on binlerce işlemi olan adresler arandığında tüm geçmişin tek seferde döndürülmesi sunucuyu ve tarayıcıyı kilitliyordu (`DoS`). Arama sonucu `history[:50]` ile 50 işlemle sınırlandırıldı; toplam işlem sayısı `transaction_count` olarak korundu.

5. **Hızlı Gönderi Ücret Eşitlemesi & JSON Hata Düzeltmesi (BUG-04):**
   - `frontend/index.html` işlem listesinde `onclick="openTxDetail(${JSON.stringify(tx)...})"` kullanımının tırnak ve satır sonlarında kırılması engellenerek `window._profileTxStore` nesnesi üzerinden güvenli çağrı sağlandı. Hızlı gönderi (`submitQuickComposePost`) için 0.10 BCT bakiye kontrolü ve `node_runner.py` doğrulaması tam mutabakata bağlandı.

---

## 🛡️ 13. LockTrace v2.8.4: Systemd Güvenliği, Çoklu İş Parçacığı & EVM Event Sertleştirmesi

LockTrace v2.8.4 sürümü ile hayata geçirilen 8 kritik düzeltme:

1. **Systemd Ortam Değişkeni İzolasyonu & Otomatik Gizli Anahtar Üretimi (LT-SRV-01):**
   - `deploy/blockchain.service` içindeki sabit `CHANGE_ME_IN_PRODUCTION` tanımları kaldırıldı ve `EnvironmentFile=-/opt/blockchaint/.env` direktifine geçildi. `deploy/setup.sh` içine otomatik 256-bit kriptografik anahtar üretimi eklendi (`chmod 600`). `config.py` içinde güvensiz varsayılan metinler (`CHANGE_ME_IN_PRODUCTION` vb.) algılandığında bellekte anında rastgele anahtarla ezilmesi sağlandı.

2. **DOM Bütünlüğü & URL Regex İzolasyonu (NEW-01):**
   - `formatSpaceBodyHtml` içinde URL'lerin sonradan gelen `@`, `#` ve `$` etiketleri tarafından HTML `href` özniteliklerinin ezilmesi (DOM kırılması) önlendi. URL'ler özel Unicode sentinel belirteçleriyle (`\uE000BCT_URL_x\uE000`) geçici olarak ayrıştırıldı ve etiketlemeler tamamlandıktan sonra güvenli biçimde geri yerleştirildi.

3. **Coinbase Canlı Fiyat CSP İzni & Nginx Güvenlik Başlıkları Mirası (NEW-02 & NEW-03):**
   - `deploy/nginx_ssl.conf` `connect-src` direktifine `https://api.coinbase.com` eklendi. Nginx `add_header` kuralı gereği `/sw.js`, `.json` ve görsel dosyalarında düşen `Strict-Transport-Security`, `X-Content-Type-Options: nosniff` ve `X-Frame-Options` başlıkları ilgili konumlarda korunarak güçlendirildi.

4. **Metin Alıntısı Sahte "Doğrulanmış Hesap" Rozeti Engeli (NEW-04):**
   - `formatSpaceBodyHtml` içindeki düz metin alıntılarında koşulsuz olarak basılan "Doğrulanmış Hesap (verified)" rozeti kaldırıldı; yanıltıcı onay işareti yerine standart `format_quote` ikonu yerleştirildi.

5. **WrappedBCT Un-Indexed Event Log Okunabilirliği (NEW-05):**
   - `contracts/WrappedBCT.sol` içinde `MintedFromBridge` olayında `string indexed locktraceTxHash` yerine `string locktraceTxHash` tanımına geçildi. Böylece L1 işlem özeti 32-baytlık Keccak-256 özetine dönüşmeden açık metin olarak EVM log verisinde saklanır; BaseScan ve relayer tarafından doğrudan okunabilir.

6. **Atomik Referans Değişimi ile Çoklu İş Parçacığı (8-Thread) Yarış Koruması (NEW-06):**
   - `_load_in_memory_bns_index` ve `_load_in_memory_space_index` fonksiyonlarındaki yerinde sözlük temizliği (`self.bns_records = {}`) kaldırıldı. Veriler yerel kapsamda (`new_bns_records`) inşa edilip tamamlandığında atomik referans ataması (`STORE_ATTR`) ile tek adımda takas edilir; eşzamanlı isteklerde boş/yarım veri veya `RuntimeError` riski sıfırlandı.

7. **Yorum Yanıtında Tire (-) Karakter Desteği & .env Satır İçi Yorum Desteği (NEW-07):**
   - `cancelCommentReply` içindeki regex `^@[a-zA-Z0-9_\-\.]+` olarak genişletildi. Python ve Node.js `.env` ayrıştırıcılarında `KEY=value # comment` şeklindeki satır içi yorumlar temizlenerek yapılandırma kirliliği giderildi.

---

## 🛡️ 14. LockTrace v2.8.5: Derinlemesine Denetim & Tam Mutabakat Güvenliği (REV11)

LockTrace v2.8.5 sürümü ile tespit edilen 6 kritik bulgunun tamamı çözüme kavuşturuldu:

1. **Nginx /health Proxy Güvenliği & IP Maskeleme Engeli (REV11-01):**
   - `deploy/nginx_ssl.conf` `/health` konumuna `limit_req zone=api burst=20 nodelay;` ve `proxy_set_header X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto` başlıkları eklendi. Rate-limit atlatma ve istemci IP adresini gizleme açığı kapatıldı.

2. **WrappedBCT processedL1Transactions Eşitlemesi (REV11-02):**
   - `contracts/WrappedBCT.sol` kontratında `mintFromBridge` çağrısında `processedL1TxHashes` ile birlikte `processedL1Transactions[locktraceTxHash] = true;` haritası da güncellendi. Dış sorgularda dönen `false` hatası giderildi.

3. **Thirdweb CLI Hassas Veri Maskeleme & Girdi Doğrulaması (REV11-03):**
   - `core/thirdweb_service.py` içinde hata loglarına yazılmadan önce `_mask_text` ile gizli anahtarlar, API anahtarları ve token'lar disk loglarından maskelendi. `claim_erc1155` fonksiyonunda adres, token_id, quantity ve chain parametrelerine katı doğrulama kuralları eklendi.

4. **SPV Kanıt Derinlik Sınırı (MAX_SPV_DEPTH) & Tekil Yaprak Yön Kontrolü (REV11-04):**
   - `core/native_bridge.py` ve `crates/locktrace_core/src/merkle.rs` modüllerinde SPV kanıt adımı sınırı `MAX_SPV_DEPTH = 32` olarak belirlendi. Tekil yaprakların kendisiyle eşleştiği durumlarda yönün zorunlu olarak `"right"` olması kuralı getirilerek DoS açığı engellendi.

5. **WrappedBCT İki Adımlı Mülkiyet Devri (Ownable2Step) (REV11-05):**
   - `contracts/WrappedBCT.sol` kontratı `Ownable2Step` mimarisine yükseltildi (`pendingOwner()`, `transferOwnership`, `acceptOwnership()`). Yanlış veya sıfır adrese tek adımda geri dönülemez yetki devri riski ortadan kaldırıldı.

6. **OpenCL Donanım Dizi Sınır Güvenliği & URL Zaman Aşımı Koruması (REV11-06):**
   - `core/gpu_miner.py` içinde OpenCL aygıt sayısı dinamik olarak sorgulanıp tahsis edildi, indeks sınırlandırıldı (`IndexError` engeli). `scripts/*.py` altındaki tüm `urllib.request.urlopen` çağrılarına açık `timeout` parametresi eklendi.

---

## 🛡️ 15. LockTrace v2.8.6: Konsensüs Optimizasyonu, Kriptografik Normalizasyon & Kaynak Sertleştirmesi (AUD12)

LockTrace v2.8.6 sürümü ile çözülen 8 kritik optimizasyon ve güvenlik bulgusu:

1. **PoW Sıfır Tahsisli İç Döngü & İptal Sinyali Entegrasyonu (AUD12-01):**
   - `crates/locktrace_core/src/pow.rs` içinde her nonce döngüsündeki `hex::encode` heap tahsisi kaldırıldı; doğrudan `[u8; 32]` bayt seviyesinde sıfır maliyetli kontrol sağlandı. Başlık öneki mid-state olarak önceden hash'lenip klonlandı. `core/gpu_miner.py` içinde `stop_event` sinyali dilimlenmiş batch döngüsüyle Rust motoruna bağlandı.

2. **Thirdweb Sunucu Özel Anahtarı Maskelemesi (AUD12-02):**
   - `core/thirdweb_service.py` içinde `THIRDWEB_SERVER_PRIVATE_KEY` ve ham 64-hex özel anahtar desenleri maskeleme listesine alındı; genel `client_id` değeri maskelemeden çıkarılarak arayüz şeffaflığı korundu.

3. **WrappedBCT SSTORE Gaz Optimizasyonu & Kanonik Getter (AUD12-03):**
   - `contracts/WrappedBCT.sol` kontratında fazladan ~22.100 gaz tüketen dinamik string `processedL1Transactions` state haritası kaldırıldı; yerine `processedL1TxHashes` haritasını okuyan ve 0x/büyük-küçük harfe duyarsız kanonik bir getter fonksiyonu tanımlandı.

4. **Web Push DoS Uzunluk Sınırları & Bounded Thread Pool (AUD12-04):**
   - `core/push_service.py` içinde `endpoint` (512 karakter), `p256dh` (128 karakter) ve `auth` (64 karakter) uzunluk sınırları getirildi. Sınırsız iş parçacığı (`threading.Thread`) açılması yerine 4 işçili `ThreadPoolExecutor` motoruna geçildi.

5. **Mnemonic Doğrulaması & BIP-39 NFKD Normalizasyonu (AUD12-05):**
   - `core/mnemonic.py` modülünde boş veya geçersiz kurtarma kelimeleri verildiğinde sabit anahtar üretilmesi engellendi (`ValueError`); BIP-39 standardına uygun UTF-8 NFKD normalizasyonu zorunlu kılındı.

6. **Kompakt Blok Değişmezleri & Zorluk Kontrolü (AUD12-06):**
   - `crates/locktrace_core/src/compact.rs` içinde `difficulty` (1..64) aralığı denetlendi; `prefilled.len() + short_ids.len() == total_transactions` eşitliği ve `prefilled.index` sınır ve tekillik kontrolleri eklendi.

7. **Paylaşımlı Madenci Motoru Tekili (Singleton) (AUD12-07):**
   - `core/native_bridge.py` içinde her PoW yedek çağrısında OpenCL Ctypes sürücüsünün sıfırdan yüklenmesi engellendi; iş parçacığı güvenli `get_shared_miner_engine()` tekil nesnesi kuruldu.

8. **Nginx HTTP Fallback CSP & Dağıtım Sertleştirmesi (AUD12-08):**
   - `deploy/nginx.conf` dosyasına tam özellikli Web3 Content-Security-Policy başlıkları, API proxy ve rate limiting eklendi; eski `X-XSS-Protection` başlığı kaldırıldı.

---

## 🛡️ 16. LockTrace v2.8.7: Üretim Motoru, Çalışma Zamanı Ayrıştırma & Web3 İstemci Güvenliği (AUD14)

LockTrace v2.8.7 sürümü ile çözülen 7 yeni güvenlik açığı, mantık hatası ve optimizasyon:

1. **Thirdweb CLI Temiz Süreç Sonlandırması (AUD14-01):**
   - `thirdweb_engine.mjs` içinde tüm başarılı komut dönüşlerinde açık kalan RPC/WebSocket soketlerinin Node.js sürecini 45 saniye boyunca askıda bırakmasını önlemek amacıyla `process.exit(0)` çağrısı eklendi.

2. **SECP256k1 Eğri Noktası Tekil Ayrıştırma Optimizasyonu (AUD14-02):**
   - `crates/locktrace_core/src/crypto.rs` modülünde `parse_verifying_key` fonksiyonu kurularak her imza doğrulamasında `VerifyingKey::from_sec1_bytes` çağrısının iki kez yapılması engellendi, kriptografik CPU yükü yarıya indirildi.

3. **PoW Nonce Ofseti & SHA-256 Durum Klonlama (AUD14-03):**
   - `core/gpu_miner.py` ve `core/native_bridge.py` içinde `start_nonce` parametresi desteği getirilerek aynı saniyede yinelenen 0..2M taramaları ortadan kaldırıldı; Python fallback'te blok başlığı öneki `hashlib.sha256.copy()` ile klonlanarak her nonce için sıfırdan özetleme engellendi.

4. **Frontend DOM XSS Savunması & Piyasa Verisi Kaçışı (AUD14-04):**
   - `frontend/index.html` ve `scripts/replace_embed.py` içinde `onclick` özniteliklerine aktarılan gönderi kimlikleri (`pid`) `sanitizeJsAttr` ile arındırıldı; canlı piyasa kartlarında `m.change` verisi `escapeHtml` ile sarmalanarak DOM XSS açığı kapatıldı.

5. **Otomatik Rust Derlemesi & Systemd Dosya Sınırları (AUD14-05):**
   - `deploy/setup.sh` içine `cargo rustc` ve `maturin develop --release` adımları eklenerek VPS sunucusunun saf Python'a düşmesi önlendi; `deploy/blockchain.service` içine `LimitNOFILE=65535` ve `LimitNPROC=65535` direktifleri yerleştirildi.

6. **Nginx Cüzdan Uç Noktası Gövde Sınırı & Zaman Aşımı (AUD14-06):**
   - `deploy/nginx.conf` ve `deploy/nginx_ssl.conf` içindeki `/api/v1/wallet/create` bloğuna `client_max_body_size 1m;` ve proxy zaman aşımı sınırları (`proxy_connect_timeout 10s; proxy_read_timeout 30s; proxy_send_timeout 30s;`) eklendi.

7. **SSH Günlük Denetleyicisi Zaman Aşımı & Gizli Veri Maskelemesi (AUD14-07):**
   - `scripts/test_base_logs.py` içine 30 saniye zaman aşımı denetimi (`TimeoutExpired`), özel anahtar ve gizli belirteç maskeleme fonksiyonu (`mask_output`) entegre edildi.

8. **Mnemonic Küçük Harf Normalizasyonu (AUD13-01):**
   - `core/mnemonic.py` içindeki `mnemonic_to_private_key` fonksiyonunda BIP-39 standartlarına uygun olarak NFKD normalizasyonu öncesi `cleaned_mnemonic = " ".join(mnemonic.strip().lower().split())` uygulanarak büyük/küçük harf duyarsızlığı güvenceye alındı.

---

## 🛡️ 17. LockTrace v2.8.8: Tamsayı Taşması Savunması, Nginx CSP Kalıtımı & Engine Seçenek Koruması (AUD15)

LockTrace v2.8.8 sürümü ile çözülen 8 kritik bulgu ve optimizasyon:

1. **Frontend Canlı Piyasa Dilimleme Hatası Onarımı (AUD15-01):**
   - `scripts/replace_embed.py` içinde `f_idx2` başlangıcı doğrudan referans alınarak `window.liveMarketPrices =` tanımının silinmesi önlendi; frontend JS sözdizimi kırılması engellendi.

2. **Gizli Anahtar Maskeleme Geri Başvuru Hatası & Çoklu DB Yolu (AUD15-02):**
   - `scripts/test_base_logs.py` içinde `r'\1'` yerine grup eşleşmesi fonksiyonu (`_mask_match`) kullanılarak 64-hex anahtarların ekrana iki kez basılması engellendi; hem `/opt/blockchaint/blockchain.db` hem de `/opt/blockchaint/data/blockchain.db` yollarını otomatik tespit eden yapı kuruldu.

3. **Rust Çekirdeği u64 Tamsayı Taşması (Integer Overflow) Koruması (AUD15-03):**
   - `crates/locktrace_core/src/pow.rs` içinde yüksek `start_nonce` ve `max_nonces` değerlerinde panik veya taşma yaşanmaması için `checked_mul`, `checked_add` ve `saturating_add` güvenli aritmetik kontrolleri uygulandı.

4. **Nginx Alt Konum CSP Kalıtımı & /integrity.json Eşitlemesi (AUD15-04):**
   - Nginx'in `add_header` direktifini alt konumlara devretmeme kuralı nedeniyle `/sw.js`, `/integrity.json`, `/node_runner.py` gibi tüm alt bloklara Content-Security-Policy ve güvenlik başlıkları açıkça eklendi; `deploy/nginx.conf` içine eksik `/integrity.json` bloğu yerleştirildi.

5. **BIP-39 Doğrulama Öncesi Tam Unicode NFKD Normalizasyonu (AUD15-05):**
   - `core/mnemonic.py` içinde hem `validate_mnemonic` hem de `mnemonic_to_private_key` fonksiyonlarında kelime listesi doğrulanmadan önce `unicodedata.normalize("NFKD", ...)` çalıştırılması zorunlu kılındı.

6. **P2P Kompakt Blok Sürüm, Ham JSON ve Kısa Kimlik Denetimi (AUD15-06):**
   - `crates/locktrace_core/src/compact.rs` içinde `compact_version == 1` kontrolü, 64 KB prefilled `raw_json` bellek sınırı ve 16-hex kısa kimlik (short_id) format doğrulaması uygulandı.

7. **Thirdweb 0x Önek Normalizasyonu & CLI Komut Enjeksiyon Savunması (AUD15-07):**
   - `thirdweb_engine.mjs` içinde sunucu özel anahtarına otomatik `0x` öneki eklendi; `core/thirdweb_service.py` ve `thirdweb_engine.mjs` içinde işlem kimliği ve zincir adı regex'lerinin tire (`-`) ile başlaması engellenerek CLI parametre enjeksiyonu kapatıldı.

8. **Güvenlik Paketi Gizlilik Filtreleri & Dinamik Protokol SSOT (AUD15-08):**
   - `scripts/create_audit_bundle.py` içindeki zip paketleyicisine `.env*`, `*key*`, `*rsa*` ve sertifikaları dışlayan katı gizlilik filtreleri eklendi; protokol sürümü doğrudan `Config.PROTOCOL_VERSION` değişkenine bağlandı.

---

## 🛡️ 18. LockTrace v2.8.9: Rayon Sınırlandırması, DOM Sanitizasyonu & Protokol SSOT Senkronizasyonu (AUD16)

LockTrace v2.8.9 sürümü ile çözülen 8 kritik bulgu ve optimizasyon:

1. **Yüksek Start-Nonce Rayon Sonsuz Döngü Koruması (AUD16-01):**
   - `crates/locktrace_core/src/pow.rs` içinde `max_nonces`, `u64::MAX - start_nonce` aralığına sınırlandırılarak Rayon'un boş chunk'lar üretmesi ve CPU'nun %100'e kilitlenmesi engellendi.

2. **Öncelikli ve Boyut Kontrollü Veritabanı Tespiti (AUD16-02):**
   - `scripts/test_base_logs.py` içinde `/opt/blockchaint/data/blockchain.db` ilk sıraya alındı ve `os.path.getsize(p) > 0` şartı eklenerek 0-byte boş dosyaların seçilmesi önlendi.

3. **DOM XSS inline Olay Sanitizasyonu (AUD16-03):**
   - `scripts/replace_embed.py`, `frontend/index.html` ve `templates/index.html` içindeki `onclick` özniteliklerinde `escapeHtml` yerine HTML entity çözümleme bypass'ını engelleyen `sanitizeJsAttr` kullanıldı.

4. **Kompakt Blok Başlık ve Tekil Kısa Kimlik Denetimi (AUD16-04):**
   - `crates/locktrace_core/src/compact.rs` içinde `hash`, `previous_hash`, `merkle_root`, `miner` alanlarına `!is_empty()` denetimi ve `short_ids` listesine `HashSet` ile mükerrer kimlik engellemesi getirildi.

5. **Thirdweb 64-Hex Format Doğrulaması & Çift Önek Maskeleme (AUD16-05):**
   - `thirdweb_engine.mjs` içinde büyük harf `0X` önekleri temizlenip küçük harf `0x` formatına zorlandı; Python `_mask_text` fonksiyonunda hem yalın 64-hex hem de `0x`/`0X` önekli anahtarlar maskelendi.

6. **BIP-39 Bölme Öncesi NFKD Normalizasyonu (AUD16-06):**
   - `core/mnemonic.py` içinde Unicode boşluk ve birleştirici karakterlerin ayrıştırma hatasına yol açmaması için `unicodedata.normalize("NFKD", ...)` işlemi `.split()` çağrısından önceye alındı.

7. **Güvenlik Denetim Paketi Filtre ve Dinamik XML Güncellemesi (AUD16-07):**
   - `scripts/create_audit_bundle.py` hariç tutma kurallarına `"wallet"` ve `".bak"` filtreleri eklendi; çıktı XML adı `repomix-output_16.xml` olarak güncellendi.

8. **Evrensel Protokol SSOT Sürüm Uyumlaştırması (AUD16-08):**
   - `scripts/sign_frontend.py`, `scripts/build_whitepaper_pdf.py`, `scripts/fast_deploy.py`, `scripts/run_node.*` ve tüm dokümantasyon v2.8.9 olarak senkronize edildi.



---

## 🛡️ 19. LockTrace v2.9.0: P2P Amplifikasyon Koruması, Snapshot Önbelleği & SSRF Yönlendirme Savunması (AUD17)

1. **P2P getblocktxn Hız Sınırı & İndeks Amplifikasyon Savunması (AUD17-01):** `indices` listesi 200 elemanla sınırlandırıldı, mükerrer indeksler tekilleştirildi ve tip dönüşümü güvenli hale getirildi.
2. **State Snapshot Önbellekleme & Hız Sınırı (AUD17-02):** `/api/v1/snapshot/latest` uç noktasına hız sınırı ve `get_state_snapshot()` içine 15 saniyelik blok yüksekliği bazlı önbellek eklendi.
3. **P2P HTTP Yönlendirme (Redirect) SSRF Koruması (AUD17-03):** `_broadcast_block_to_peers` içinde HTTP 301/302 yönlendirmelerini engelleyen `_NoRedirectHandler` devreye alındı.
4. **Kompakt Blok Madenci İmza İletimi (AUD17-04):** `/p2p/gossip/compact_block` içinde `public_key` ve `signature` alanları konsensüs motoruna aktarıldı.
5. **Nginx /p2p/ Proxy Yönlendirmesi (AUD17-05):** `nginx_ssl.conf` ve `nginx.conf` dosyalarına `location /p2p/` bloğu eklendi.
6. **Validator Stake/Unstake Hız Sınırı (AUD17-06):** `/api/v1/validator/stake` ve `/api/v1/validator/unstake` uç noktalarına IP bazlı hız sınırı eklendi.
7. **Yetkilendirilmiş Web Push İptali (AUD17-07):** `/api/v1/notifications/unsubscribe` için ECDSA cüzdan imzası veya cihaz `auth` sırrı doğrulaması zorunlu kılındı.

---

## 🛡️ 20. LockTrace v2.9.1: Köprü Gas Drenajı Savunması, Rust Tamsayı Bölme Koruması & SECP256k1 Mertebe Denetimi (AUD17B)

1. **Köprü Gas Drenajı Savunması & Kontrat Mükerrerlik Denetimi (AUD17B-01):** `_mint_on_base` içinde `processedL1Transactions` kontrolü ve dinamik `estimate_gas` eklendi; revert eden işlemlerin Base ETH bakiyesini tüketmesi engellendi.
2. **Rust PoW u64 Taşmasız Yukarı Yuvarlama Bölmesi (AUD17B-02):** `crates/locktrace_core/src/pow.rs` içinde `(effective_max + chunk_size - 1)` taşma riski taşmasız bölme formülüyle giderildi.
3. **Cüzdan 64-Hex & SECP256k1 Eğri Mertebesi Sınır Denetimi (AUD17B-03):** `core/wallet.py` içinde 64-hex format ve `1 <= k < SECP256K1_ORDER` sınır kontrolü uygulandı.
4. **Köprü Kuyruk Blokajı HTTP 400/422 Drenaj Savunması (AUD17B-04):** `process_pending_burns` içinde `urllib.error.HTTPError` yakalanarak hatalı emirlerin `FAILED` işaretlenmesi ve kuyruğu tıkamaması sağlandı.
5. **Relayer NoneType & Veritabanı Bağlantı Sızıntısı Koruması (AUD17B-05):** `get_status()` içinde `NoneType` kontrolleri eklendi; `check_conn` bağlantısı `finally` bloğu ile kapatıldı.
6. **Öncelikli Veritabanı Yolu & Doğrudan Decimal Dönüşümü (AUD17B-06):** `core/bridge_relayer.py` varsayılan DB yolu `data/blockchain.db` olarak güncellendi ve ara `float()` dönüşümü kaldırıldı.
7. **Netlify /p2p/* Yönlendirme Kuralı (AUD17B-07):** `frontend/netlify.toml` içine `/p2p/*` yönlendirme kuralı eklendi.

---

## 🛡️ 21. LockTrace v2.9.2: Web3 v6 Uyumluluğu, Köprü Onay Ertelemesi & Kapsayıcı PoW Aralığı (AUD18)

1. **Web3 v6+ Uyumluluğu & POA Middleware Temizliği (AUD18-01):** `core/bridge_relayer.py` içindeki kullanılmayan ve `web3` v6+ sürümlerinde bulunmayan `ExtraDataToPOAMiddleware` içe aktarımı kaldırılarak relayer çalışma hatası giderildi.
2. **Köprü Onay Derinliği Ertelemesi (AUD18-02):** `process_pending_burns` içinde 12 EVM onayını bekleyen işlemlerin HTTP 400 ile erken `FAILED` işaretlenmesi engellendi; işlem onaylar tamamlanana kadar ertelendi.
3. **Rust PoW Kapsayıcı Aralık & u64::MAX Sınır Desteği (AUD18-03):** `crates/locktrace_core/src/pow.rs` içinde chunk yinelemesi `chunk_start..=chunk_end_inclusive` biçimine dönüştürülerek `u64::MAX` sınırının taranması güvenceye alındı.
4. **Köprü Relayer 0x Kanonik Önek & Gas Hijyeni (AUD18-04):** Base üzerinde yayınlanan işlemlere `0x` öneki zorunlu kılındı, pozitif `amount_wei` denetimi yapıldı, ölü kod kaldırıldı ve `LOCKTRACE_API_URL` yapılandırılabilir kılındı.
5. **BIP-39 NFKD Unicode Normalizasyonu & Eğri Mertebesi Birleştirmesi (AUD18-05):** `core/wallet.py` içinde `self.mnemonic` için `unicodedata.normalize("NFKD", ...)` uygulandı ve `SECP256K1_ORDER` tekilleştirildi.
6. **Nginx Permissions-Policy Alt Konum Mirası (AUD18-06):** `nginx.conf` ve `nginx_ssl.conf` içerisindeki tüm alt `location` bloklarına `Permissions-Policy` başlığı eklenerek tarayıcı güvenlik başlığı korundu.
7. **Denetim Paketi & SSOT Protokol Senkronizasyonu (AUD18-07):** Protokol `v2.9.2` sürümüne yükseltildi, `repomix-output_19.xml` ve `test_aud18_fixes.py` güvenlik paketine dahil edildi.

---

## 🛡️ 22. LockTrace v2.9.4: Köprü Kuyruk Kilit Çözümü, Toz Yakım Sınırı & Repomix Varlık Filtresi (AUD19)

1. **Köprü Kuyruk Blokajı ve Kilit Çözümü (AUD19-01):** `process_pending_locks` içinde geçersiz 64-hex hash formatı, sıfır/negatif tutarlar ve 2 saat boyunca blokta onaylanmayan kilit işlemleri `FAILED` işaretlenerek `LIMIT 10` baş-sıra tıkanması giderildi.
2. **Köprü Çekim Decimal Hassasiyeti & 1 wBCT Minimum Yakım (AUD19-02):** `process_pending_burns` içinde `float()` kaldırılarak hassas `Decimal` hesaplamaya geçildi; `WrappedBCT.sol` kontratına `MIN_BURN_AMOUNT = 1 wBCT` anti-toz yakım koruması eklendi.
3. **Nginx Tekil Content-Type Yapılandırması (AUD19-03):** `deploy/nginx.conf` ve `deploy/nginx_ssl.conf` içindeki `/node_runner.py` bloğunda `add_header Content-Type` yerine `default_type text/x-python;` kullanılarak çift başlık sorunu giderildi.
4. **Whitepaper PDF Üreteci Genel Başlık Filtresi (AUD19-04):** `scripts/build_whitepaper_pdf.py` markdown filtre satırı `*Version ` olarak genişletilerek PDF kapağında mükerrer sürüm yazımı engellendi.
5. **Yerel Test Düğüm Senkronizasyon Listesi Genişletmesi (AUD19-05):** `scripts/sync_local_node.py` dosyasına `config.py`, `core/wallet.py`, `core/mnemonic.py` ve `core/bridge_relayer.py` eklendi.
6. **Çift SHA-256 ve Kontrat Parametre Dokümantasyon Uyumu (AUD19-06):** Cüzdan adres türetiminin Double SHA-256 olduğu dokümanlarda netleştirildi ve `docs/LIQUIDITY_AND_BRIDGE_GUIDE.md` içindeki kurucu parametresi `initialRelayer` ile eşitlendi.
7. **Repomix Base64 Varlık Filtresi & Paket Hafifletmesi (AUD19-07):** `.repomixignore` ve `repomix.config.json` ile ağır SVG/görsel dosyaları XML denetim çıktısından hariç tutuldu; repomix token tüketimi ~84.200 token hafifletildi.

---

## 🛡️ 23. LockTrace v2.9.4: Cüzdan Kasası, Kalıcı Slashing, Sybil-Güvenli Quorum & Köprü Korumaları (F-01 – F-10, N-01)

1. **F-01 Cüzdan Kasası:** `sha256Bytes` dışa aktarıldı; sıfır anahtar akışı (düz metin) yerine fail-closed şifreleme; eski kayıtlar otomatik göç eder.
2. **F-03 Kalıcı Slashing:** Çifte imza defteri ve slashed validator listesi SQLite'ta saklanır; restart'ta sıfırlanmaz.
3. **F-04 Sybil Quorum:** Attestation sayımı `node_id` yerine validator cüzdanına göre yapılır.
4. **F-05 Tam Tutar Eşleşmesi:** 0.0001 BCT toleransı kaldırıldı (8 hane / wei).
5. **F-06 Mint Limitleri:** Relayer işlem/24 saat limitleri ve kontratta `maxMintPerTx`, `dailyMintLimit`, 2 gün timelock.
6. **F-07 CSP:** `script-src`'ten `unsafe-inline` ve CDN'ler kaldırıldı; inline scriptler SHA-256 ile sabitlendi; kütüphaneler self-host (SRI).
7. **F-08 Geçici Durumlar:** pending/mempool/RPC/rezerv hataları artık FAILED yapmaz.
8. **F-10 İmzalı Emir:** Köprü emri oluşturma cüzdan imzası gerektirir; başkasının emri iade edilmez.
9. **N-01 Otomatik Devam:** 2 saatte bloğa girmeyen kilitler `STALLED` olur ve onaylanınca otomatik mint edilir.

---

## 🛡️ 24. BlocTag / LockTrace v2.9.5: Konsensüs, Nonce, Köprü ve P2P Eşitlik Güncellemesi

1. **Üretim Ön-Yüz Bütünlük Koruması:** `BCT_DEV_MODE` varsayılanı `config.py`, `server.py` ve `deploy/blockchain.service` içinde `false` yapıldı.
2. **Köprü Relayer & Tekilleştirme:** `process_pending_burns()` on-chain brüt tutar (`amount_bct`) ile eşleştirildi; `tx_hash_l1` büyük/küçük harf duyarsız benzersiz indeksle korundu.
3. **Konsensüs, Nonce & Replay Koruması:** Mempool çift düşüm hatası, `EQUIVOCATION_SLASH_PERCENT` uygulama hatası, `bns_accept_offer` ve `validator_unstake` nonce/imza replay açıkları ile `execute_validator_stake` makbuz çift sayımı giderildi.
4. **P2P & Multi-Worker Senkronizasyonu:** `node_runner.py` muhasebe/BNS indeksleri `core/blockchain.py` ile %100 eşitlendi, `PureSecp256k1` Low-S zorunluluğu eklendi, `get_account_nonce()` multi-worker SQLite yenilemesi ve Flask CSP `connect-src` eşitliği sağlandı.

---

## 🛡️ 25. BlocTag / LockTrace v2.9.6: Çok Yönlü Güvenlik Denetimi & İstemci/Konsensüs Sıkılaştırma Paketi

1. **Sıfır-Gözetim (Zero-Custodial) Sunucu Güvenliği:** `/api/v1/wallet/create` ve `/api/v1/wallet/import` uç noktalarındaki gözetimli Path B (sunucu taraflı keygen ve ağ üzerinden private key iletimi) tamamen devre dışı bırakıldı. Sunucu yalnızca istemci cihazda üretilen `address` ve `public_key` kayıtlarını kabul eder.
2. **Konsensüs Zaman Damgası Monotonluğu & Zorluk Manipülasyon Koruması:** `core/blockchain.py:is_chain_valid` ve `node_runner.py:verify_single_block` fonksiyonlarında ardışık blok zaman damgası artışı (`cur_ts > prev_ts`) ve azami 120 saniyelik gelecek sınırı (`cur_ts <= now + 120s`) zorunlu kılındı. Bu sayede yapay zaman damgasıyla PoW zorluk seviyesinin 1'e düşürülmesi (stall-drop bypass) engellendi.
3. **İstemci Kasa Şifreleme İyileştirmesi:** `encryptDeviceSecrets` akış şifreleyicisine her şifreleme için `window.crypto.getRandomValues` ile 16-baytlık tekil rastgele IV eklendi; anahtar akışı tekrarı (keystream reuse) önlendi ve geriye dönük uyumluluk korundu.
4. **Validator Doğrulama & Hayali Stake Koruması (Notion Hata #1 Çözüldü):** Yalnızca cüzdan bakiyesine bakılarak veya geçmişte stake edilmiş fakat kasası boşalmış hesaplara verilen sahte/yanıltıcı `🛡️ Validator` rozeti giderildi. Kasa bakiyesi (`VALIDATOR_STAKE_VAULT`) ile onaylı stake haritası (`_confirmed_stakes_map`) sınırlandırıldı; aktif doğrulayıcı statüsü (`is_active_validator`) için hem kilitli teminat (>= 1.000 BCT) hem de ağda kayıtlı ve doğrulanmış aktif düğüm olma şartı getirildi.
5. **Mobil Üst Menü İkonu Sadeleştirmesi (Notion Hata #2 Çözüldü):** Alt navigasyon çubuğunda halihazırda bulunan Menü butonu nedeniyle üst başlık çubuğunda gereksiz yer kaplayan ve mükerrer işlev gören `widgets` menü ikonu kaldırıldı.
6. **Arayüz Dokümantasyon & Güvenlik Politikası Sürüm Eşitlemesi (v2.9.6):** `frontend/index.html` ve `templates/index.html` üzerinde kalan tüm eski `v2.8.4` etiketleri (`Master Docs`, `Technical Whitepaper`, `Security Policy`, `Integrity Shield`) güncel aktif sürüm `v2.9.6` ile eşitlendi ve SHA-256 CSP özetleri senkronize edildi.
7. **Toz (Dust) İşlem Spamı & Sıfır Ücret Sömürüsü Engellendi:** Minimum transfer tutarı 0.01 BCT, taban işlem ücreti 0.001 BCT olarak sabitlendi. Saldırganın 0.00000001 BCT gibi sıfır masraflı mikro işlemlerle mempool'u tetikleyip blok üretme taktiği kalıcı olarak engellendi.
8. **Kendi Kendine İşlem Atarak Hazine Sübvansiyonu Çekme (Self-Loop Dust Mining) Engellendi & Saldırgan Kalıcı Slashed Edildi:** Yalnızca madencinin kendi adresleri arasında dönen işlemleri içeren bloklarda Hazine blok sübvansiyonu (0.05 BCT) otomatik olarak 0.00 BCT'ye düşürüldü. Ayrıca blok 749'da çift unstake ve sahte toz madenciliği yapan `BCT3a5f3ce88254c92f1daa43caa96c3bb0e2ca163b` ve işbirlikçi adresi kalıcı olarak `slashed_validators` listesine eklendi ve tüm blok üretim / ödül yetkileri iptal edildi.

---

## 🛡️ 26. BlocTag / LockTrace v2.9.7: Balina Transfer Tavanı, Validator Eşzamanlılık Koruması & P2P Eşitlemesi

1. **Anti-Whale Transfer Tavanı (Maksimum %10 Dolaşımdaki Arz):** `MAX_TRANSACTION = 10_000_000` BCT (dolaşımdaki ~14.89M BCT arzın <%10'u) ve `MIN_TRANSACTION = 0.01` BCT limitleri hem `core/blockchain.py:create_transaction` hem de `node_runner.py:handle_decentralized_write` katmanlarında zorunlu kılındı.
2. **Sıfır Ücretli Toz Spam Koruması:** `node_runner.py` transfer işlemcisinde `MIN_TRANSFER_FEE = 0.001` BCT tabanı ve `amount > fee` şartı zorunlu tutularak, mikro transferlerle sıfır ücretli blok üretim sömürüsü tamamen engellendi.
3. **Validator Stake / Unstake Eşzamanlılık Mutex'i:** `execute_validator_unstake` ve `execute_validator_stake` fonksiyonlarında bekleyen işlem kontrolü çift yönlü sıkılaştırıldı; mempool'da bekleyen bir stake veya unstake varken yeni işlem açılması engellendi ve pozitif olmayan (`amt <= 0`) unstake talepleri reddedildi.
4. **P2P Muhasebe & BNS Kabul Paritesi:** `node_runner.py:local_calc_balance_and_nonce` fonksiyonundan `bns_accept_offer` kaldırıldı ve satıcı ekstra verisi doğrulaması `core/blockchain.py` ile %100 birebir eşitlendi.
5. **Tokenomik & Sosyal Ücret Belirtimi Eşitlemesi:** `config.py` içerisindeki eski/hatalı yorum satırları güncellenerek konsensüs kurallarıyla (Beğeni: %20 Yazar, %70 Hazine, %10 Doğrulayıcı; Yorum: %20 Yazar, %70 Hazine, %10 Doğrulayıcı) tam uyumlu hale getirildi.

---

## 🛡️ 27. BlocTag / LockTrace v2.9.8: Cüzdan Negatif Bakiye & Mempool Çift Düşüş Engellemesi

1. **Mempool İmzası Onay Filtresi (Çift Düşüş Önleme):** `core/blockchain.py:_ensure_ledger_index` içerisinde mempool katmanı uygulanırken zincir bloklarında zaten onaylanmış işlemler elenerek (`sig in self._confirmed_used_sigs`) transfer sonrasında bakiyenin iki kere düşmesi ve eksiye kayması engellendi.
2. **Matematiksel Sıfır Tabanı Sınırlayıcısı (Zero-Floor Balance Clamp):** Kullanıcı cüzdan bakiyelerinin hiçbir koşulda negatif olamayacağı (`max(0, ...)`) `verify_and_recalc_units`, `verify_and_recalc_balance`, `get_balance` ve `node_runner.py:local_calc_balance_and_nonce` katmanlarında garantiye alındı.
3. **Cüzdan Finansal Analitiği Düzeltmesi (Giden Akış):** `computeWalletAnalytics` fonksiyonundaki çift ücret toplama hatası (`sentAmt = amt + fee`) düzeltildi (`sentAmt = amt`), böylece giden transferlerin net nakit akışını yapay olarak eksiye düşürmesi engellendi.
4. **Ön Yüz Bakiye Formatlama Güvenliği:** `renderBalanceFigures` fonksiyonunda `Math.max(0, bal)` uygulanarak ve `formatBct` fonksiyonunda `-0.00` gösteriminin önüne geçilerek cüzdan kartında ve işlem listesinde eksi miktar yazma sorunu kalıcı olarak çözüldü.

---

## 🛡️ 28. BlocTag / LockTrace v2.9.9: Space Social Çoklu Takip & Web3 İşlem Yaşam Döngüsü

1. **Profil Takip Butonu Durum Sıfırlaması (`btnProfileFollow.disabled`):** Bir kullanıcı takip edildikten sonra buton `disabled = true` yapılıyordu ve başka bir profile geçildiğinde DOM elementi disabled kalmaya devam ettiği için tıklama olayları fırlatılamıyordu. `openUserProfile` ve `renderUserProfileData` fonksiyonlarında `btnProfileFollow.disabled = false` sıfırlaması getirilerek ardışık takip engeli kaldırıldı.
2. **Web3 Modal Zamanlayıcı ve Çakışma Yönetimi:** `web3ModalTimer` takibi ve `clearTimeout` çağrıları eklenerek modal kapanma animasyonlarının ardışık açılan modalları gizlemesi önlendi; ayrıca eşzamanlı çift imzalama koruması (`isFollowInProgress`) eklendi.
3. **P2P Node Runner Kanonik İmza Doğrulama Paritesi:** `node_runner.py` üzerindeki imza varyantlarına küçük harfli `follow:follower:target` eklenerek Flask API ile P2P düğüm doğrulaması %100 uyumlu hale getirildi.

---

## 🛡️ 29. BlocTag / LockTrace v2.10.0: Bağımsız Para Al (Receive BCT) Widget'ı, Canlı Ödeme Radarı & Profil Gezinme Yığını

1. **Özel Para Kabul Etme (Receive BCT) Widget'ı (`#receive-bct-modal`):**
   - Cüzdan Receive butonuna tıklandığında açılan ve yukarı taşma yapan karmaşık Güvenlik/Kasa penceresi yerine tamamen ayrık, kompakt ve modern bir **Receive BCT** modalı geliştirildi.
   - Hassas özel anahtarlar, tohum kelimeler, PIN şifreleme ve cüzdan kapatma gibi ayarlar bu modalden tamamen temizlenerek bağımsız `#vault-modal`'a taşındı.
   - Widget içerisine yüksek çözünürlüklü QR kod, tek tıkla kopyalama butonu, birincil `.bct` handle rozeti ve `max-h-[92vh]` mobil taşma koruması yerleştirildi.

2. **Mempool & Blok Canlı Ödeme Radarı (Live Payment Radar):**
   - Kullanıcı Receive penceresini açık tuttuğunda arka planda `startReceivePaymentRadar()` periyodik dinleyicisi çalışarak cüzdana gelen transferleri eşzamanlı takip eder.
   - Gelen bir ödeme algılandığında yeşil canlı animasyon kutusu belirerek gelen BCT miktarını gösterir, cüzdan bakiyesini anında günceller ve kullanıcıya bildirim verir.

3. **Profil Gezinme Geçmiş Yığını & Doğrudan Kapatma Butonu:**
   - Bir kullanıcı profilinden başka bir takipçinin/takip edilenin profiline geçildiğinde zincirleme geçişleri hafızada tutan `userProfileHistoryStack` mimarisi kuruldu.
   - Sol üstteki `Back` butonu (`navigateBackUserProfile()`) artık profili tamamen kapatmak yerine kullanıcının gezindiği profiller arasında adım adım geriye dönmesini sağlar.
   - Sağ üst başlık çubuğuna doğrudan tek tıkla profili tamamen kapatan bir kapatma butonu (`closeUserProfileDirectly()`) eklendi. PWA donanım geri tuşları bu yığınla tam uyumlu hale getirildi.

---

## 🛡️ 30. BlocTag / LockTrace v2.10.1: Cüzdan Güvenliği & Kasa (Vault Modal) Mobil Düzen Çakışması Giderimi & Parite

1. **DOM Kapatma Etiketleri ve Hiyerarşi Düzenlemesi:**
   - `#vault-modal` içerisindeki adres kopyalama bloğunda yer alan mükerrer/artık `Copy </button> </div>` etiketleri ayıklandı.
   - Bu artık kapanış etiketinin modal kart konteynerini erken kapatarak altındaki Kasa (PIN Encrypted Vault) ve PWA Geri Tuşu (PWA Back Button) bileşenlerini doğrudan dış flex konteynerine taşıması ve yatay satırda (`flex-row`) yan yana çakışarak ekrandan taşması sorunu kökten giderildi.
2. **Mobil Görünüm ve Dikey Yığın İzolasyonu:**
   - `#vault-modal` dış kapsayıcısına `hidden flex-col items-center justify-center` ve iç kartına mobil uyumlu `p-4 sm:p-6` dolguları uygulanarak, dar mobil ekranlarda dahi tüm kartların tek sütun halinde kusursuz dikey hizalanması sağlandı.
3. **Frontend & Şablon Paritesi:**
   - `frontend/index.html` ve `templates/index.html` dosyaları %100 pariteye getirilerek CSP bütünlük imzaları (`scripts/sync_csp.py`) senkronize edildi.

---

## 🛡️ 31. BlocTag / LockTrace v2.11.0: Base L2 WrappedBlocTag, MetaMask SDK Doğrudan İmza & Tam İngilizce Arayüz Paritesi

1. **Base L2 WrappedBlocTag (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) & Uniswap v4 Entegrasyonu:**
   - Çoklu Relayer Quorum onayı (`requiredApprovals`), sıfır vergi/kara liste/durdurma garantisi ve canlı Uniswap v4 havuz telemetrisi devreye alındı.
2. **MetaMask SDK Doğrudan İmza (In-App Browser Yönlendirmesiz) & EIP-6963 Çoklu Cüzdan:**
   - Kendi sunucumuzdan SRI doğrulamalı olarak sunulan `@metamask/sdk` IIFE paketi (Proxy private-field alıcı bağlamı düzeltmesiyle) entegre edildi; mobilde kullanıcı tarayıcıdan ayrılmadan doğrudan MetaMask imza ekranıyla `burnToBridge` işlemini onaylar.
   - Köprü `MAX` butonu (`setBridgeMaxAmount`) her iki yön (L1 → L2 ve L2 → L1) için aktif edildi.
3. **Tam İngilizce UI & Sürüm (`v2.11.0`) Senkronizasyonu:**
   - Tüm arayüz, köprü, staking ve bildirim mesajları İngilizceye çevrildi; `config.py`, `node_runner.py`, `package.json`, `frontend/index.html`, `README.md` ve `WHITEPAPER.md` `v2.11.0` sürümünde eşitlendi.

## 🛡️ 32. BlocTag / LockTrace v2.12.1: Cross-Chain Köprü Mobil & PWA Optimizasyonu, Anti-Recursion & 1-Dokunuşla DApp Tarayıcı Başlatma

1. **MetaMask SDK Çağrı Yığını Çökmesi (Recursion Bug) Giderildi:**
   - `resetMetaMaskSdkInstance()` fonksiyonundaki rekürsif çağrı kaldırılarak bağlantı kesildiğinde veya hata aldığında oluşan `Maximum call stack size exceeded` çökmesi engellendi.
2. **iOS & Android PWA Derin Bağlantı Kuyruğa Alma (Deferred Intent) Engeli Çözüldü:**
   - Asenkron WebSocket olayları içindeki otomatik programatik link tıklamaları kaldırılarak işletim sisteminin derin linkleri askıya alması/kuyruğa koyması engellendi. Kullanıcı dokunuşuna bağlı doğrudan tetikleme sağlandı.
3. **1-Dokunuşla Dahili DApp Tarayıcı Açma:**
   - Web3 Modal penceresine MetaMask (`metamask.app.link`), Coinbase Wallet ve Trust Wallet için 1-dokunuşla dahili tarayıcıda açma bağlantıları eklendi (Sıfır gecikme ve anında yerleşik Web3 sağlayıcısı).
4. **Çift Yönlü Köprü Yönlendirme & L1 -> EVM İmzasız Kolay Transfer:**
   - Hedef ağ seçim kartı (Base Mainnet, Base Sepolia, Arbitrum One) optimize edildi; Layer-1'den Base'e BCT gönderiminde EVM imzasının gerekmediği açıklanarak panodan 0x adresi yapıştırma akışı kolaylaştırıldı.

## 🛡️ 33. BlocTag / LockTrace v2.12.2: AB-BA Deadlock Çözümü, TOCTOU Nonce Yarışı Koruması, Cooldown DoS Engellemesi, DOM XSS & İki Tıklamalı Dinamik Menü Çekmecesi

1. **AB-BA Deadlock & Eşzamanlılık Kilit Sıralaması Sıkılaştırması:**
   - Mempool, UTXO/bakiye durumu ve blok üretici arasındaki karşılıklı kilit (mutex) edinme sırası hiyerarşik olarak standartlaştırıldı; yüksek işlem hacminde meydana gelebilecek dairesel kilitlenme (circular lock wait) riski sıfırlandı.
2. **TOCTOU Nonce Yarışı ve İşlem Replay Engellemesi:**
   - Mempool kabulü ve blok montajı esnasında gönderici hesap nonce değerleri için atomik Compare-And-Swap (CAS) kontrolleri zorunlu kılındı.
3. **P2P Ağ ve Musluk (Faucet) Cooldown DoS Koruması:**
   - P2P blok/işlem sorguları ve testnet/ana ağ musluk talepleri için IP ve adres bazlı, kayan pencereli (sliding-window) adaptif hız sınırlayıcılar uygulandı.
4. **DOM XSS Sanitizasyonu ve Katı CSP Bütünlüğü:**
   - Profil oluşturma, sosyal akışlar ve harici URL yönlendirmelerinde DOM injection yüzeyleri temizlendi; CSP script hash'leri yerel frontend derlemesiyle tam senkronize kılındı.
5. **İki Tıklamalı Dinamik Menü Çekmecesi & Dokunma Olayı İyileştirmesi:**
   - Mobil gezinme deneyiminde kazara açılmaları önlemek adına alt çekmece iki ardışık tıklama veya çift dokunuşla açılacak şekilde optimize edildi; profil ve blok gezgini arasındaki dokunma olay akışı akıcılaştırıldı.

## 🛡️ 34. BlocTag / LockTrace v2.12.3: Simple Mod Stitch Takipçi / Takip Listesi Ekranları, Çoklu Dil Entegrasyonu & Modern Crypto Wallet Tasarım Senkronizasyonu

1. **Stitch "Modern Crypto Wallet App" Ekran Uyumu:**
   - Simple Mod profil sayfasındaki Takipçi ve Takip metrik sayaçlarına tıklandığında Stitch tasarımındaki özel `Space - Takipçiler` ve `Space - Takip Edilenler` mobil ekranlarına pürüzsüz geçiş sağlandı.
2. **Akışkan Segment Sekmeleri ve Canlı Ağ Göstergesi:**
   - Sayfa yenilemesi olmadan "Takipçiler" ve "Takip Edilen" arasında tek dokunuşla geçiş yapan hap sekme kontrolü, canlı ağ durum göstergesi ve bağlantı sayısı sayaçları uygulandı.
3. **Hızlı Filtreleme ve Anlık Kullanıcı Arama:**
   - Tümü, Karşılıklı Takip ve Doğrulanmış profil filtreleme butonları ile kullanıcı adı, cüzdan adresi ve bio açıklamasını anlık süzen minimalist arama alanı entegre edildi.
4. **Zincir Üstü Takip / Geri Takip Aksiyonları & Profil Yönlendirmesi:**
   - Kullanıcı kartları üzerinden tek dokunuşla zincir üstü `followVoiceOnChain` işlemi, "Geri Takip" ve "Takip Ediliyor" durumları bağlandı; kartlara tıklandığında ilgili kullanıcının profil sayfasına doğrudan yönlendirme aktifleştirildi.
5. **Kapsamlı 8 Dil Desteği & Uluslararası Parite:**
   - İngilizce (varsayılan), Türkçe, Azerbaycan dili, Rusça, Almanca, İspanyolca, Fransızca ve Arapça dillerinde tam yerelleştirme sağlandı.

## 🏛️ 35. BlocTag / LockTrace v2.13.0: Protocol Rooms — Özel ID'li Zincir Üstü Odalar, Kalıcı Avatar & Reddit Tarzı Mevzu Akışı

1. **Özel ID (`RM-XXXXXXXX`) & Kademeli Anti-Squatting Fiyatlandırma:**
   - Herkesin görebileceği zincir üstü odalar için 3–4 karakter `50 BCT`, 5–8 karakter `25 BCT`, 9+ karakter `10 BCT` kademeli fiyatlandırma (%50 Hazine, %50 Miner/Validator) ve Türkçe/homoglyph korumalı benzersiz slug doğrulaması eklendi.
2. **Tek Seferlik ve Asla Değiştirilemeyen Oda Avatarı (`+2.00 BCT`):**
   - Kurucu, oda açılışında veya sonradan yalnızca 1 kez kalıcı avatar mühürleyebilir; konsensüs indeksleyicisi ikinci değişiklik girişimlerini zincir seviyesinde reddeder.
3. **Reddit Tarzı Mevzu (`0.25 BCT`), İç İçe Yanıtlar (`0.05 BCT`) & Kurucu Gelir Paylaşımı:**
   - Açılan mevzulardan %30 oda kurucusu geliri, mevzu altı yanıtlardan %20 mevzu yazarı + %20 oda kurucusu geliri tam atomik birim hassasiyetiyle dağıtılır.

### v2.13.0 Eki: Oda Devri, Kalıcı Cüzdan Yakma ve İmza Bağlama

- **Protocol Room Sahiplik Devri (`room_transfer`, 0.50 BCT: %50 Hazine / %50 Madenci-Doğrulayıcı havuzu):** Odayı yalnızca mevcut sahip, bir `BCT...` adresine veya `.bct` alan adına devredebilir. Gelecekteki tüm kurucu gelirleri (mevzu başına %30, yanıt başına %20) yeni sahibe akar; `original_creator`, `transfer_count` ve `transfer_history` zincirde kalır. Yakılmış, Hazine veya sistem adreslerine devir reddedilir; sahibi olmayan birinin `room_transfer` işlemi konsensüs seviyesinde yok sayılır.
- **Kalıcı Cüzdan Yakma (`wallet_burn`):** Kullanıcının imzaladığı, geri döndürülemez cüzdan kapatma (`WALLET_BURN:<adres>:PERMANENT_IRREVERSIBLE_DESTROY`). Kalan likit BCT Hazine'ye absorbe edilir ve adres konsensüs seviyesinde yakılmış kümesine girer: bir daha imza atamaz; BCT, `.bct` alan adı veya oda alamaz; yeniden kaydolamaz. Sistem ve release-authority adresleri yakılamaz. Simple Mode (Menü) ve Pro Mode (Cüzdan Kasası) içinde bulunur.
- **ECDSA Payload Bağlama:** `ROOM_CREATE` açıklamayı, `ROOM_TOPIC` gövdeyi, `ROOM_REPLY` ise `parent_reply_id` değerini imzalar; imzalı bir istek artık değiştirilmiş içerikle yeniden kullanılamaz.
- **Render Sertleştirmesi:** Protocol Rooms satır içi olay işleyicileri artık kullanıcı metni taşımaz (`onclick` string kaçış enjeksiyon vektörü kapatıldı).
- **Transfer Tavanı:** `MAX_TRANSACTION` artık `10_000_000` BCT. Gönderen-öder transferlerde her iki tarafta tam tutar, ayrı bir ücret satırıyla gösterilir.
- **Tam Sayfa Protocol Rooms:** Odalar artık modal widget değil, ayrı bir sayfadır (Pro Mode `Protocol Rooms` sekmesi, Simple Mode `SCR-ROOMS`).

## 🛡️ 36. BlocTag / LockTrace v2.14.0: Kapalı Cüzdan Telif Yönlendirmesi, Paylaşım Telif Devri (3/Yıl) & Saldırı Kalkanı

1. **Kapatılmış (Yakılmış) Cüzdan Teliflerinin Hazine'ye Yönlendirilmesi:**
   - Yakılmış cüzdanlara gelecek tüm Space (beğeni, yorum, takip) ve Protocol Rooms (mevzu, yanıt, oy) telif gelirleri hem işlem oluşturma hem de konsensüs defter hesaplama katmanında otomatik olarak **Protokol Hazinesi'ne (`TREASURY_ADDRESS`)** aktarılır. Sıfır sapmalı (`0.00000000 BCT` drift) arz korunumu garanti edilir.
2. **Paylaşım Telif Hakkı Devri (`space_royalty_transfer` — `0.50 BCT`):**
   - Bir Space paylaşımının mevcut telif sahibi, gelecek beğeni ve yorum telif haklarını başka bir `BCT...` adresine veya `.bct` alan adına ECDSA imzasıyla devredebilir (`POST /api/v1/space/post/<post_id>/royalty/transfer`).
   - **Güvenlik Kuralları:** Son 365 günde paylaşım başına en fazla **3 devir**, önceki sahibin yetkisinin anında düşmesi, mempool çift-devir kilidi ve yakılmış/sistem adreslerine devrin reddi.
3. **Adaptive Abuse Shield & Simple Mode `SCR-ROOMS` Düzeltmesi:**
   - 60 saniyede 10 kimlik doğrulama hatası veya 8 rate-limit aşımında 15 dakikalık otomatik IP karantinası + Tor çıkış düğümlerine `POST /api/` yazma engeli aktif edildi. Simple Mode'da `SCR-ROOMS` yönlendirici listesi ve SW/SRI önbellek yenilemesi (`locktrace-pwa-v100`) tamamlandı.

## 💎 37. BlocTag / LockTrace v2.15.0: Toplu Paylaşım Telif Devri (`1,000 BCT`) & Pro Mod Alt Menü Optimizasyonu

1. **Tek İşlemde Toplu Paylaşım Telif Devri (`space_royalty_transfer_all` — `1,000 BCT`):**
   - Kullanıcı, mevcut telif sahibi olduğu tüm uygun Space paylaşımlarını tek ECDSA imzalı işlemle (`POST /api/v1/space/royalty/transfer-all`) başka bir `BCT...` adresine veya `.bct` alan adına devredebilir (`500 BCT` Hazine + `500 BCT` Validator/Miner havuzu).
   - **Paylaşım Bazlı 3/Yıl Kuralı:** Yıllık 3 devir limiti cüzdandan bağımsız olarak her paylaşımın kendi 365 günlük geçmişi üzerinden hesaplanır; `3/3` limitine ulaşmış paylaşımlar güvenle atlanır ve uygun paylaşım yoksa ücret kesilmez.
2. **Pro Mod Profil Alt Menü Sabitlemesi:**
   - Alt menüden Profil açıldığında `body { position: fixed }` kaynaklı yukarı kayma ve alt boşluk giderildi; `#mobile-nav` ekranın en altına boşluksuz sabitlendi.

## 🔐 38. BlocTag / LockTrace v2.16.0: Staking & Kilitli Teminat Güvenlik Sertleştirmesi

1. **%10 Gözlemci Ödül Havuzu Çift Dağıtım & Madenci Sıfırlanma Düzeltmesi:** `_build_reward_transactions()` içinde `proposer_u` artık toplu ödeme yerine bloğa ayrılan `reserved_obs_u` payını düşer; böylece hem çift ödeme hem de ödeme bloklarında madencinin `0 BCT` alması tamamen giderildi.
2. **Yakılmış Cüzdan Teminat & Ödül Kilidi:** Stake bakiyesi olan cüzdanın yakılması engellendi (önce unstake zorunlu); yakılmış cüzdanlar tüm ödül havuzlarından (`observer`, `validator`, `miner`) ve staker listelerinden kesin olarak çıkarıldı.
3. **Anti-Flash-Staking 1 Saat Kilit + Cooldown + Kümülatif 100.000 BCT Tavanı:** Yeni kilitlenen teminatlar için 1 saat (`3600 sn`) minimum kilit süresi, cüzdan cooldown koruması, toplam `100.000 BCT` kümülatif tavanı, `100 BCT` altı kısmi çekim toz engeli ve `slashed` teminatların `forfeited_amount` olarak şeffaf ayrımı eklendi.

## 🤝 39. BlocTag / LockTrace v2.17.0: Çift Aşamalı Alıcı Onaylı Varlık Devri

1. **İstenmeyen Varlık Yükleme Koruması (`.bct`, Protocol Rooms, Tekil & Toplu Telif):**
   - Tüm sahiplik ve telif devirleri artık önce 7 gün geçerli, SQLite'da kalıcı ECDSA imzalı bir teklif (`propose_asset_transfer`) oluşturur; alıcı `Your Account · Kontrol Merkezi` üzerinden kendi ECDSA imzasıyla onaylamadan sahiplik değişmez ve **hiçbir ücret kesilmez**.
   - Alıcı istemediği odayı, `.bct` adını veya içerik telifini sıfır maliyetle reddedebilir (`reject`), gönderen ise onaylanmadan önce iptal edebilir (`cancel`).

## 📜 40. BlocTag / LockTrace v2.18.0: Tam Paylaşım Sahiplik Devri & Zincir Üstü Yolculuk (`Detaylar`)

1. **Paylaşımın Kendisinin Devri (`author` + `royalty_owner`):** Alıcı devri onayladığında yalnızca telif geliri değil paylaşımın kendisi de yeni sahibin profiline geçer; ilk oluşturan (`original_author`) bilgisi zincir üzerinde değişmez olarak korunur.
2. **Paylaşım Detayları & Yolculuğu (`Detaylar` İkonu):** Hem Pro Mod hem Simple Mod'da her paylaşım kartına eklenen `history` ("Detaylar") ikonuyla paylaşımın ilk oluşturulduğu bloktan itibaren tüm sahiplik devir zinciri (`Kimden → Kime`, blok, tarih, işlem özeti) tıpkı `.bct` alan adlarında olduğu gibi şeffafça izlenir.

## 🛡️ 41. BlocTag / LockTrace v2.19.0: Derin Güvenlik Sertleştirmesi, Zero-FOUC Açılış, Staking Kasa Şeffaflığı & Oda Geçmişi

1. **Kriptografik Push & API Rate-Limit Koruması:** `/api/v1/notifications/test-push` uç noktası SECP256k1 ECDSA cüzdan sahiplik imzası (`PUSH_TEST:<wallet>:<timestamp>`) ve replay koruması ile sertleştirildi; `/api/v1/` GET sorguları için global `300/dk` rate limit, ağır uç noktalara özel limitler ve `safe_int()` ile HTTP 500 çökme korumaları eklendi.
2. **Performans & Zero-FOUC Açılış Kalkanı:** `/api/v1/stats` için 3 saniyelik revizyon-anahtarlı TTL önbelleği eklendi; `ethers.umd.min.js` `defer` edildi; `Material Symbols Outlined` fontu `display=block` + `.icons-ready` kalkanı ve saf CSS `#bloctag-boot-splash` ile ilk açılıştaki büyük yazı/dönen ikon metni sorunu giderildi.
3. **Staking Kasa Şeffaflığı & Oda Yolculuğu (`Geçmiş`):** Staking sayfasına `Slashed` ve `Vault Total` rozetleri eklenerek System sayfasındaki `VALIDATOR_STAKE_VAULT` bakiyesiyle 1:1 eşitlik sağlandı; Protocol Rooms için hem liste hem oda içi `history` ikonu ve `#room-journey-modal` eklendi.

## 🔒 42. BlocTag / LockTrace v2.20.0: 5 Turlu Çekirdek Güvenlik Denetimi, Sıfır Bedava Spam Ücretlendirmesi & Konsensüs Sertleştirmesi

1. **Tüm Bedava Zincir İçi BNS İşlemlerine SSOT Anti-Spam Ücretleri (`config.py`):**
   - `bns_set_primary` (`0.05 BCT`), `bns_set_price` (`0.05 BCT`), `bns_offer` (`0.05 BCT`) ve `bns_cancel_offer` (`0.01 BCT`) işlemleri %50 Hazine / %50 Miner-Validator dağılımı ve cüzdan cooldown'ları ile ücretlendirildi; zincirde kullanıcının bedava spam üretebileceği **0 adet** işlem bırakıldı.
2. **Konsensüs Solvency, O(1) Replay & Tam Zincir Denetimi (`core/blockchain.py`):**
   - `submit_mined_block()` içinde `sender_pays` transfer ücretlerinin (`amount + fee`) bakiye yeterliliğine dahil edilmesi ve tüm blok/işlem sayısal alanlarının `bool`/`NaN`/bozuk tip koruması tamamlandı.
   - Her mempool güncellemesinde tüm geçmiş imza setinin kopyalanması kaldırılarak sıfır-kopyalı O(1) iki katmanlı `_is_signature_used()` aramasına geçildi ve derin bütünlük denetimi için `verify_full_chain_integrity()` eklendi.
3. **RBF Mempool Koruması, Sybil Teklif Tavanları & Yakılmış Cüzdan Tam Koruması:**
   - Kritik 0-ücretli protokol işlemleri (`wallet_burn`, `validator_stake`, `validator_unstake`, `bridge_unlock`, `frontend_release`, ödüller) RBF mempool tahliyesinden muaf tutuldu.
   - 2 aşamalı devir tekliflerine alıcı başına `50`, global `2.000` tavanı ve `burn_wallet()` sırasında açık tekliflerin otomatik iptali eklendi; `bns_buy`, `bns_accept_offer`, `bns_make_offer` ve `attest_block()` tam yakılmış cüzdan korumasına alındı.
4. **Bridge Devre Kesici, Nginx Kanonik Yönlendirme & 23/23 Otomatik Güvenlik Testi:**
   - `core/bridge_relayer.py` varsayılan mint tavanları `100.000 BCT/işlem` ve `500.000 BCT/gün` olarak sıkılaştırıldı, `deploy/nginx_ssl.conf` Port 80 yönlendirmesi sabit `https://www.locktrace.space` adresine kilitlendi ve `tests/test_core_consensus_and_crypto.py` ile toplam **`23/23`** birim testi doğrulandı.

## 🛡️ 43. BlocTag / LockTrace v2.21.0: Çatal-Güvenli PoW Zorluk Sertleştirmesi & BaseScan Token Doğrulama Uyumu

1. **Blok Yüksekliğine Bağlı PoW Zorluk Tabanı (`POW_HARDENING_HEIGHT = 1304`):**
   - `config.py` ve `core/blockchain.py` (`compute_lwma_difficulty` & `is_chain_valid`) içinde `#1304` bloğundan itibaren geçerli olacak şekilde taban zorluk **`5`** (~1.05M hash/blok), acil durum (stall recovery) dahil asla düşülmeyecek minimum taban **`4`** (~65.5K hash/blok) ve LWMA tavanı **`8`** olarak sertleştirildi.
   - Ağ uzun süre işlem almadan boşta kalsa bile zorluğun `1`'e düşmesi engellendi; `#0–#1303` geçmiş blokların doğrulaması %100 korundu.
2. **BaseScan wBCT Profil & Kurumsal E-posta Uyumu:**
   - `frontend/icons/icon-32.svg` saf vektör, şeffaf arka planlı 32×32 SVG olarak yenilendi; `contact@bloctag.space` (MX/SPF/DKIM/DMARC doğrulanmış) tüm resmi iletişim kanallarına işlendi.

## 🌐 44. BlocTag / LockTrace v2.22.0: Base L2 Relayer & AMM v2.0 Canlı Bakiye Telemetrisi + Çoklu Sepet Motoru

1. **Köprü (Bridge) & Explorer Canlı Base L2 Telemetrisi (`server.py` & `frontend/index.html`):**
   - Tek toplu (batch) Base Mainnet JSON-RPC sorgusu ve 25 sn önbellek ile Bridge Relayer (`0x66eD...4ED3`) ve 3 AMM Likidite Botu (`Alpha`, `Beta`, `Gamma`) için gerçek zamanlı ETH (+ USD), USDC ve wBCT bakiyeleri hem Köprü hem Explorer sayfalarına temiz, kalabalıksız kartlarla eklendi; tüm statik/örnek bakiye metinleri kaldırıldı.
2. **AMM Market Maker v2.0 (`scripts/wbct_market_maker.py`):**
   - Kümülatif **BTC + ETH + XRP Sepet Endeksi** (`2.5x` kontrollü beta, sıfır drift), dinamik 1–3 cüzdan parça bölme, gerçek `DRY_RUN` koruması, `MAX_GAS_GWEI = 0.5` gas tavanı, tek işlem / günlük devre kesici ve bağımlılıksız `--balances` bakiye sorgulama modu eklendi.

## 🛡️ 45. BlocTag / LockTrace v2.23.0: Tek Tip Misafir Paylaşım Standardı, Anti-Scam Güvenlik Widget'ı & Pro Reels Optimizasyonu

1. **Moddan Bağımsız Paylaşım Linkleri & Katı Misafir İzolasyonu:**
   - `/post/<id>`, `/profile/<id>`, `/room/<id>` ve `/topic/<id>` kanonik rotaları tüm modlarda (`Pro`, `Simple`, `Desktop`) standartlaştırıldı. Misafir kullanıcılar yalnızca paylaşılan içeriği görüntüler; alttaki sabit **Katıl** çubuğu Web'de Ana Sayfa'ya (`/`), Mobilde zorunlu PWA İndirme ekranına yönlendirir. Misafirlere bildirim izni popup'ı kapatıldı.
2. **İngilizce Varsayılan Güvenlik & Doğrulama Bildirimi Widget'ı:**
   - Web Ana Sayfası ve Mobil Zorunlu PWA İndirme ekranına **pump.fun sahte token uyarısı**, tek resmi doğrulanmış **Base Mainnet wBCT** kontratı (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) ve canlı Yeşil/Kırmızı resmi site doğrulama rehberi eklendi.
3. **Mobil Logo & Pro Reels Viewport Düzeltmesi:**
   - Mobil giriş ekranlarına dairesel beyaz arka planlı gerçek BlocTag logosu (`/icons/icon-192.png`) eklendi; Pro Mod Reels akışında çakışma ve alt menü arkasında kesilme `fitProReelsStreamHeight` ile giderildi.
4. **Geçici Köprü (15–50 BCT) & L1 Transfer (Min 3 BCT) Limitleri, API Anti-Bot Kalkanı & Cloudflare R2 Canlı Yedekleme:**
   - Çift yönlü köprü limiti (`15–50 BCT`, `%0.20` ücret) ve L1 minimum transfer (`3.00 BCT`) tüm backend + arayüz katmanlarında senkronize edildi. `/api/v1/auth/human-challenge` uyarlanabilir tek kullanımlık API PoW + IP başına 24 saatte 1 hoş geldin bonusu + Turnstile kancası, **Cloudflare R2 + Litestream** canlı SQLite WAL replikasyonu ve **AMM v2.2 (2–10 dk 3 cüzdan BTC/ETH/XRP senkron)** devreye alındı.

## 🛡️ 46. BlocTag / LockTrace v2.24.0: Tam Katman Güvenlik Denetimi, Rust/Node Sertleştirmesi & wBCT 2/3 Safe Multisig Yönetişimi

1. **Base Mainnet wBCT 2/3 Safe Multisig Yönetişim Devri (`Ownable2Step`):**
   - `WrappedBlocTag` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) kontrat sahipliği `transferOwnership` → `acceptOwnership` ile **2/3 Safe Multisig** (`0x59699Ae96C27164dd4f5c048c84d41662FcE8620`) adresine devredilerek tek-anahtarlı yönetim riski kalıcı olarak kaldırıldı.
2. **Köprü, Relayer & AMM Bot Güvenlik Sertleştirmesi:**
   - `/api/v1/bridge/claim_burn` DB yazımından önce Base on-chain doğrulama yapacak şekilde sertleştirildi (front-running DB zehirleme koruması); `_verify_l1_bridge_lock_tx` onaylı blok şartı ve `BridgeRelayer` çoklu-blok kesinlik (`depth >= 3`) kontrolü eklendi; `wbct_market_maker.py` içine `%3` `MAX_SLIPPAGE_BPS` (`amountOutMinimum`), `120s` deadline ve EIP-1559 gas eklendi.
3. **Konsensüs, Defter, SQLite & Push/API Düzeltmeleri:**
   - Slashed validator bekleyen unstake işlemleri mempool'dan anında atılıyor; `sender_pays` mempool ödeme gücü ve 3 BNS işleminde arz korunumu (`fee_bearing_types`) düzeltildi; `SQLiteStorage.load_full_state()` atomik `BEGIN DEFERRED` snapshot'a alındı; `/api/v1/notifications/test-push` 500 hatası, Push endpoint devralma koruması, Thirdweb Admin API koruması ve CORS/PNA sertleştirmesi uygulandı.
4. **`node_runner.py`, Rust (`locktrace_rs` v2.24.0) & Frontend/PWA:**
   - `node_runner.py` SSRF 3xx yönlendirme engeli, v2.21+ PoW zorluk eşitliği, çok çekirdekli/Rust madenci ve ayrı `--wallet` ödeme imzası eklendi; Rust FFI DoS sınırları (`50K` batch/merkle, `50M` PoW, 64-hex + JSON `compact.rs`) eklendi; Frontend DOM özel anahtar temizliği, CSPRNG zorunluluğu, SW MIME önbellek koruması, masaüstü Simple Mode fix'i ve **23/23 yerel güvenlik testi** doğrulandı.

## 🛡️ 47. BlocTag / LockTrace v2.25.0: Derinlemesine Güvenlik Sertleştirmesi & Stitch Gece/Gündüz Tema Paketi

1. **Çekirdek Konsensüs, Kriptografi & Rust (`locktrace_rs` v2.25.0):**
   - Hex büyük/küçük harf ve `0x` öneki ile imza tekrarı (replay) açığı kanonik `_canonical_sig()` normalleştirmesiyle kapatıldı.
   - `apply_verified_state_snapshot()` için kriptografik Release Authority ECDSA imzası, sonlu negatif-olmayan bakiye ve `TOTAL_SUPPLY` korunumu zorunlu kılındı.
   - `Block.calculate_hash()` eski tam-gövde / `_raw_tx_dicts` geri dönüşü yalnızca tarihi bloklarla (`index <= 884`) sınırlandı; `submit_mined_block()` LWMA zorluğu deterministik `submitted_ts` ile hizalandı; `verify_full_chain_integrity()` toplam arz korunumu (`net_units == 0`), `verify_merkle_proof()` boş-kök/derinlik koruması, `reconstruct_compact_block()` `5,000` tx üst sınırı ve `SQLiteStorage.load_delta_state()` atomik `BEGIN DEFERRED` transaction'ı eklendi.
2. **API Sunucusu, P2P Node, Köprü & Servisler (`server.py`, `node_runner.py`, `core/bridge*.py`, `core/push_service.py`, `core/thirdweb_service.py`):**
   - `node_runner.py` `verify_single_block()` Low-S, zorunlu `public_key`, eski `faucet`/`fiat_buy`/`treasury_buy` reddi ve `reward` üst sınırı ile sertleştirildi; frontend bootstrap ve P2P isteklerine no-redirect + boyut üst sınırı eklendi.
   - `get_client_ip()` en sağdaki ters-vekil `X-Forwarded-For` IP'sini okuyacak şekilde düzeltildi; `is_local_or_lan_request()` vekil başlıklarını reddediyor; Push tercihleri için tek kullanımlık replay önbelleği, `BridgeRelayer` için koşulsuz L1 onay derinliği + sıfır adres reddi, `ThirdwebService` için daraltılmış `env` + fail-closed JSON kontrolü eklendi.
3. **Stitch Gece/Gündüz (Day/Night) Tema Paketi & Frontend XSS Koruması:**
   - **Web, Pro Mobil ve Simple Mode** genelinde eksiksiz Stitch Gece/Gündüz teması (masaüstü üst çubuk anahtarı, Pro Mod Tercihler/PWA tema seçici, Simple Mode çerçeve/header/alt-nav kontrast düzeltmeleri, toast bildirimleri, bildirim çekmecesi ve modallar için tam Gündüz/Gece uyumu) eklendi.
   - `onclick` içi `esc()`/`escapeHtml()` noktaları `sanitizeJsAttr()` ile değiştirildi; BaseScan URL, `/avatars/` ve `#RRGGBB` renk doğrulamaları eklendi; `nginx_ssl.conf` `server_tokens off` + HSTS `preload` ile sertleştirildi; **58/58 yerel güvenlik ve konsensüs testi** başarıyla geçti.

## 🛡️ 48. BlocTag / LockTrace v2.30.0: Detaylı Güvenlik, Bug, Regresyon & İş Mantığı Çözüm Paketi

1. **Çekirdek Konsensüs, Slashing & Depolama (`core/blockchain.py`, `core/storage.py`):**
   - `submit_mined_block()` LWMA çağrısı (`self.compute_lwma_difficulty`), `reconstruct_compact_block()` `Transaction` imzası, `apply_verified_state_snapshot()` yetkili anahtar sabiti (`RELEASE_AUTHORITY_PUBKEY`) ve `bns_accept_offer` `_canonical_sig()` düzeltildi.
   - Equivocation slashing atlaması kapatıldı (silinen `validator_unstake` hash'leri kalıcı siliniyor, `submit_mined_block` slashed unstake'i reddediyor, `slashed_validators` çoklu işçide senkronize ediliyor).
   - Zombi mempool kayıtları ve boş blok `0.05 BCT` Hazine sübvansiyon sızıntısı giderildi; `BRIDGE_VAULT_ADDRESS` bakiye/çift-açım kontrolü, BNS `0.10 BCT` taban fiyatı, `bns_buy` fiyat TOCTOU kilidi, `0.50 BCT` BNS teklif ücreti + satışta eski teklif iptali, `NaN` stake/unstake ve yakılmış cüzdan köprü açım reddi ile `tx_lookup` göç doldurma ve güvenli `ROLLBACK` eklendi.
2. **Köprü, Relayer, Uniswap V4 Market Maker & Thirdweb (`core/bridge*.py`, `scripts/wbct_market_maker.py`, `thirdweb_engine.mjs`):**
   - `/api/v1/bridge/order` mempool L1 kilit işlemlerini (`allow_mempool=True`) kabul edip fonların sahipsiz kalmasını önlüyor; `verify_evm_burn_receipt()` `<12` onayda dahi `BurnedToBridge` logunu doğrulayarak front-running DB zehirlenmesini engelliyor; `BridgeRelayer` M-of-N quorum (`ATTESTED_AWAITING_QUORUM`) ve `HTTP 403` kuyruk korumasıyla güncellendi.
   - `wbct_market_maker.py` Uniswap V4 `Actions.TAKE (0x0e)` `OPEN_DELTA (0)` düzeltmesiyle `CurrencyNotSettled` revert'ü giderildi ve `estimate_gas` ön-simülasyonu eklendi.
   - `thirdweb_engine.mjs` `.env` izolasyonu (`THIRDWEB_*`) ve `waitForTransactionHash` string dönüşüyle `THIRDWEB_SECRET_KEY` sızıntısı kapatıldı.
3. **P2P Node, Web Push, Frontend XSS & Stitch Gündüz/Gece Teması (`node_runner.py`, `server.py`, `core/push_service.py`, `frontend/`, `templates/`):**
   - `node_runner.py` v2 başlık-bazlı PoW madenciliği, `>= 1304` blok kabulü, `self.server_mode`, `_persist_lock` ve `full` varsayılan senkronizasyonu düzeltildi.
   - Frontend `sanitizeJsAttr` regresyonları (Rooms renkleri, RPC seçici/silme, Space `#`/`$`/Türkçe etiketler), Web Push test/tercih imzalama (`derivePublicKeyHex`/`signEcdsaSha256`/`currentAccount`) ve backend push kategorileri/replay/VAPID mutasyonu düzeltildi.
   - İstemci bütünlük doğrulamasında `sigValid` zorunluluğu, Stitch Gündüz Modu kontrast düzeltmeleri (`web3TxConfirmCard`, `dark` sınıfı, dil uyumlu tema etiketleri), Simple Mode "All" `%1` ücret rezervi ve `sign_frontend.py` eksik `sw.js` koruması uygulandı. **68/68 yerel test** başarıyla geçti (`docs/HATA_COZUM_RAPORU_v2.30.0.md`).

## 🛡️ 49. BlocTag / LockTrace v2.31.0: Faz 3B-1 Frontend Tedarik Zinciri & Tarayıcı Kasa Kriptografisi Sertleştirmesi

1. **Tailwind CDN Tamamen Kaldırıldı (`tailwind.config.js`, `frontend/vendor/tailwind.min.css`, `scripts/sync_csp.py`, `frontend/sw.js`):**
   - `https://cdn.tailwindcss.com` harici script yüklemesi ve satır içi `#tailwind-config` bloğu tamamen kaldırıldı.
   - Tüm Stitch Gündüz/Gece tema token'larını içeren kendi barındırdığımız `frontend/vendor/tailwind.min.css` derlendi, `scripts/sync_csp.py` ile SHA-256 SRI (`integrity="sha256-..."`) sabitlendi, PWA Service Worker (`locktrace-pwa-v128`) önbelleğine alındı ve `cdn.tailwindcss.com` tüm CSP başlıklarından (`server.py`, `deploy/nginx.conf`, `deploy/nginx_ssl.conf`, `frontend/netlify.toml`, `node_runner.py`) temizlendi.
2. **Tarayıcı Cüzdan Kasası Kriptografik Yükseltmesi (`frontend/index.html`):**
   - **PIN Kasası:** `PBKDF2-SHA256` iterasyon sayısı `100,000` → `600,000` (`v: 2`, OWASP 2023+ standardı) seviyesine yükseltildi; eski `100k` kasalar ilk başarılı PIN açılışında sessizce `600k` sürümüne yükseltiliyor.
   - **PIN'siz Cihaz Kasası (`v4`):** Özel SHA-256 CTR XOR + `localStorage` `locktrace_device_entropy` yapısı, `IndexedDB` (`locktrace_keystore_v4`) içinde saklanan **WebCrypto `non-extractable` 256-bit `AES-GCM` `CryptoKey`** ile değiştirildi; eski `v2`/`v3` kasalar otomatik `v4:` formatına taşınıp `locktrace_device_entropy` siliniyor.

## 🛡️ 52. BlocTag / LockTrace v2.36.0: Tam İngilizce Standardizasyon, Validator APR Düzeltmesi & Protokol Paritesi
- **Tokenomik & Sürüm Paritesi (`core/blockchain.py`, `config.py`, `docs/`, `frontend/`):** `get_validator_telemetry()` validatör APR hesabı %40 Quorum havuzuna (`86.4 BCT/gün`, `31,536 BCT/yıl`) düzeltildi; `UNSTAKE_UNBONDING_SECONDS = 86400` (24 saat) SSOT'a eklendi; `MAX_SUPPLY` (`1 Trillion`), slashing (`%100`), PBKDF2 (`600,000`), Uniswap v4 ve 50/40/10 dağılım metinleri tüm dokümanlar ve arayüzle eşitlendi.
- **İngilizce Dil Birliği (`server.py`, `core/blockchain.py`, `frontend/index.html`, `frontend/simple-mode/simple-mode.js`):** API yanıtları, bekleme süresi (cooldown) hataları, staking/teklif/madencilik hata mesajları, oda bildirimleri, tüm 18 VAPID Web Push bildirimi ve arayüzdeki sabit Türkçe metinler standart İngilizceye çevrildi.

## 🛡️ 51. BlocTag / LockTrace v2.35.0: Tam Yığın 3 Dalgalı Derin Güvenlik & Güvenilirlik İyileştirmesi
- **Dalga 1 (`v2.33.0`):** Blok v3/v4 Merkle & 7-alanlı kanonik PoW başlığı paritesi, `validator_slash` çoklu kesinti engeli & öncelikli mempool kabulü, sıkı `escrow_refunds` konsensüs doğrulaması, Rust `compact.rs` şema hizalaması, `DeviceKeyStore` yarış/epoch/fallback sertleştirmesi, PIN kilit mutex & üstel bekleme, Simple Mode delegasyon/modal düzeltmeleri, Service Worker SRI/vendor Network-First & open-redirect koruması.
- **Dalga 2 (`v2.34.0`):** Space alan-ayrımlı ECDSA imzalama (`SPACE_POST:`/`LIKE:`/`COMMENT:`), ön-doğrulama replay-burn giderimi, IPv6 `/64` hız sınırlaması, RFC 6979 deterministik `Wallet.sign()`, kalıcı SQLite equivocation kanıtları, genişletilmiş snapshot state root paritesi, Base Mainnet `WrappedBlocTag.sol` ABI/bytes32 relayer uyumu & RPC yedeklemesi, fail-closed Uniswap V4 `getSlot0()` market maker, sertleştirilmiş Nginx & özel staging deploy betiği.
- **Dalga 3 (`v2.35.0`):** BNS Emanet (Escrow) açıklaması + TTL seçici + sıfır komisyonlu süresi dolmuş emanet iadesi arayüzü, fail-closed yerel SHA-256 `verifyFrontendIntegrityState()`, BIP-39 4-bit checksum doğrulaması, aktif emanetli `burn_wallet` koruması, Simple Mode Gündüz Modu/UX iyileştirmeleri ve tam `v2.35.0` sürüm paritesi.

## 🛡️ 50. BlocTag / LockTrace v2.32.0: Faz 3B-2 Sıfır Satır İçi Event (`script-src-attr 'none'`) & Faz 3C BNS Emanet / Deterministik Konsensüs

1. **Faz 3B-2 — Sıfır Satır İçi Event & Katı CSP (`frontend/index.html`, `frontend/simple-mode/simple-mode.js`, `scripts/sync_csp.py`):**
   - Toplam **868** satır içi HTML event niteliği (`675` `index.html` + `193` `simple-mode.js`) `eval`'siz merkezi event delegation (`LockTraceEventDelegator`, `data-lt-*`) yapısına taşındı ve tüm CSP başlıkları **`script-src-attr 'none'`** olarak sertleştirildi.
2. **Faz 3C (#12) — BNS Teklif Emaneti (Escrow), Son Kullanma Süresi & Atomik Geçişler (`core/blockchain.py`, `server.py`):**
   - `BNS_ESCROW_VAULT_ADDRESS` ile teklif tutarı `bns_make_offer` anında emanete kilitleniyor; kabul anında teklif sahibinin cüzdanından habersiz bakiye çekilmiyor.
   - Tekliflere 7 gün varsayılan geçerlilik süresi (`1 saat – 30 gün`), süresi dolan tekliflerin reddi, ücretsiz `bns_expire_offer` (`/api/v1/bns/offer/expire`) iadesi, `bns_accept_offer`/`bns_buy`/`bns_transfer` sırasında rakip tekliflerin atomik iadesi ve `_validate_bns_tx_transition()` ön-doğrulaması eklendi.
3. **Faz 3C (#4) — Deterministik Zincir İçi Validatör Ödülleri & Slashing (`V4_CONSENSUS_HEIGHT = 2000`, v2.38.0):**
   - `V4_CONSENSUS_HEIGHT = 2000` itibarıyla validatör ödülleri yalnızca zincir içi ECDSA attestation kanıtı (`[N-3..N-1]`, replay korumalı) ve `>= 1.000 BCT` stake'e sahip çevrimiçi düğümlere ödenir; tek validator `40% → 25%` (1 haftalık `30.240` blok kilitli) düşüş, `%45 + %5` madenci sansür koruması (dağıtılmayan kısım Hazine'de kalır) ve 100 blokluk epoch (min 10 blok) gözlemci havuzu devreye alınır.
   - Çift-imza kanıtlı, izinsiz (permissionless) zincir içi `validator_slash` işlemi (`POST /api/v1/validators/slash-evidence`, `verify_slash_evidence`) eklendi.
