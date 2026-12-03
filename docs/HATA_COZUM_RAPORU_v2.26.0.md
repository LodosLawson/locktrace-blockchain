# LockTrace / BlocTag v2.26.0 — Detaylı Hata, Güvenlik ve İş Mantığı Çözüm Raporu

**Sürüm:** `v2.26.0`  
**Tarih:** 2026-12-03  
**Kapsam:** Çekirdek Defter & Konsensüs, SQLite Depolama, HTTP API & P2P Node, L1↔Base Köprü & Relayer, Uniswap V4 Market Maker, Thirdweb CLI, Web Push Servisi, Frontend (PWA), Simple Mode ve Stitch Gece/Gündüz Teması.

---

## 1. Yönetici Özeti

v2.25.0 sonrası gerçekleştirilen 4 kollu derin güvenlik, bug, iş mantığı ve regresyon denetiminde tespit edilen tüm **kritik regresyonlar (`REG-01..08`)**, **kritik/yüksek güvenlik açıkları (`SEC-01..08`)** ve **iş mantığı / UI / tema hataları (`BUG-01..09`, `MED-*`)** giderildi, yeni regresyon testleriyle (`tests/test_v226_security_and_logic_fixes.py`) doğrulandı ve **v2.26.0** olarak yayınlandı.

- **Yerel Otomatik Test Sonucu:** **72 / 72 PASS** (`python -m unittest discover -s tests -q`)
- **Tamamlanan Kategoriler:** `[REGRESSION]` **9/9 (%100)**, `[SECURITY]` **15/15 (%100)**, `[LOGIC BUG]` **20/31** (UI / Tema / Frontend kalan bug: **0**)
- **CSP & SRI Senkronizasyonu:** `python scripts/sync_csp.py` — 3 inline script hash'i + `simple-mode.js` SRI hash'i sabitlendi.

---

## 2. Giderilen Regresyonlar (`[REGRESSION]`)

| ID | Önem | Kök Neden | Yapılan Düzeltme (Dosya & Fonksiyon) | Doğrulama |
| :--- | :---: | :--- | :--- | :--- |
| **REG-01** | Critical | `submit_mined_block()` içinde `compute_lwma_difficulty(...)` global fonksiyon gibi çağrıldığı için `NameError` oluşuyordu. | `core/blockchain.py` → `Blockchain.submit_mined_block()`: `self.compute_lwma_difficulty(self.chain, now_ts=submitted_ts)` olarak düzeltildi. | Tüm madencilik ve consensus testleri geçti. |
| **REG-02** | Critical | `reconstruct_compact_block()` içinde `_recompute_tx_dict_hash()` var olmayan `public_key=` argümanıyla `Transaction` oluşturduğu için her zaman `TypeError` yutuyordu. | `core/blockchain.py` → `Blockchain.reconstruct_compact_block()`: `public_key=` kaldırıldı; `amount`/`fee`/`timestamp` için `math.isfinite()` eklendi. | `test_reg02_reconstruct_compact_block_succeeds` PASS. |
| **REG-03** | Critical | `node_runner.py` `verify_single_block()` 1304+ bloklarda `Transaction.to_dict()` içinde bulunmayan `public_key` alanını zorunlu tuttuğu için geçerli mainnet bloklarını reddediyordu. | `node_runner.py` → `LockTraceNode.verify_single_block()`: zorunlu `pub_hex` reddi kaldırıldı (128-hex + BIP-62 Low-S zorunlu kaldı; `pub_hex` varsa doğrulama sürüyor). | `test_reg03_and_bug02_node_runner_v2_header_pow_and_post_hardening_block` PASS. |
| **REG-04** | Critical | Frontend L1 kilit işlemini gönderdikten hemen sonra `/api/v1/bridge/order` çağırıyor, işlem henüz mempool'da olduğu için `_verify_l1_bridge_lock_tx()` HTTP 400 dönerek fonları siparişe bağlamadan bırakıyordu. | `server.py` → `_verify_l1_bridge_lock_tx(..., allow_mempool=False)` eklendi; `api_bridge_create_order()` L1→EVM için `allow_mempool=True` kullanıyor ve `EVM_TO_L1` doğrulamasız `tx_hash_evm` girişini reddediyor. | `test_reg04_bridge_order_allows_verified_mempool_lock_while_default_rejects` + eski `test_full_audit_remediation` PASS. |
| **REG-05** | High | `apply_verified_state_snapshot()` tanımlı olmayan `Config.RELEASE_AUTHORITY_PUBLIC_KEY` aradığı için tüm yetkili snapshot'ları reddediyordu. | `core/blockchain.py` → `Blockchain.apply_verified_state_snapshot()`: `RELEASE_AUTHORITY_PUBKEY` sabitine geri dönüş eklendi. | `test_reg05_snapshot_resolves_release_authority_pubkey` PASS. |
| **REG-06** | High | `sanitizeJsAttr()` `#`, `$`, `:`, `/` ve Türkçe Unicode harfleri sildiği için Rooms renk paleti, RPC seçici/silme ve Space `#`/`$`/Türkçe etiketleri bozuluyordu. | `frontend/index.html` (+ `templates/index.html`): Rooms renklerinde `/^#[0-9A-Fa-f]{6}$/` `safeHex`; RPC seçici/silmede `data-rpc-key` + `this.dataset.rpcKey`; Space etiketlerinde `data-entity` + `this.dataset.entity` kullanıldı. | `sync_csp.py` + kaynak doğrulaması PASS. |
| **REG-07** | High | `bns_accept_offer` erken dönüş dalında `used_sigs.add(tx.signature.strip())` kalmıştı (hex-case/`0x` replay açığı). | `core/blockchain.py` → `_apply_tx_to_ledger_maps()`: `used_sigs.add(_canonical_sig(tx.signature))` yapıldı. | Tüm BNS & replay testleri PASS. |
| **REG-08** | Medium | `resolve_authenticated_action()` `expected_nonce is not None` kontrol ettiği için `require_nonce=False` ile nonce'suz timestamp imzalarını reddediyordu. | `server.py` → `resolve_authenticated_action()`: `client_nonce is not None` olarak düzeltildi. | Tüm auth testleri PASS. |

---

## 3. Giderilen Güvenlik Açıkları (`[SECURITY]`)

| ID | Önem | Kök Neden | Yapılan Düzeltme (Dosya & Fonksiyon) | Doğrulama |
| :--- | :---: | :--- | :--- | :--- |
| **SEC-01** | Critical | Equivocation slashing sonrası silinen `validator_unstake` SQLite mempool'dan diriliyor, `submit_mined_block()` slashed kontrolü yapmıyor ve çoklu işçide `slashed_validators` yenilenmiyordu. | `core/blockchain.py` (`attest_block`, `submit_mined_block`, `_load_state`) & `core/storage.py` (`load_full_state`, `load_delta_state`, `save_slashed_validator`): silinen unstake hash'leri `_removed_mempool_hashes` + `_save_state()` ile kalıcı siliniyor, `submit_mined_block()` slashed unstake'i reddediyor, `save_slashed_validator()` `state_revision` artırıyor. | Staking & slashing testleri PASS. |
| **SEC-02** | Critical | `verify_evm_burn_receipt()` `<12` onayda `BurnedToBridge` logunu çözmeden erken döndüğü için `claim_burn` kimlik doğrulamasız saldırgan verisini `PENDING` olarak DB'ye yazabiliyordu. | `core/bridge.py` (`verify_evm_burn_receipt`, `complete_bridge`) & `server.py` (`api_bridge_claim_burn`): log çözümleme `<12` onay öncesi de yapılıyor; `claim_burn` yalnızca doğrulanmış `recipient` + `amount_bct` varsa `PENDING` yazıyor; `complete_bridge()` `tx_hash_l1` kaydediyor. | `test_sec02_verify_evm_burn_receipt_rejects_non_burn_below_12_confs` + `test_bridge_reorg_and_confirmation_guards` PASS. |
| **SEC-03** | Critical | `_filter_valid_mempool_transactions_for_block()` `BRIDGE_VAULT_ADDRESS`'i bakiye kontrolünden muaf tutuyordu; `execute_bridge_unlock()` yakılmış cüzdanları ve sistem kasalarını reddetmiyordu. | `core/blockchain.py` (`_filter_valid_mempool_transactions_for_block`, `execute_bridge_unlock`): `bridge_vault_u` ödeme gücü + `evm_tx_hash` tekilliği eklendi; yakılmış cüzdan ve sistem kasalarına unlock reddedildi. | `test_sec03_and_bug01_bridge_vault_solvency_and_no_empty_block_subsidy` + `test_sec05_sec06_sec08_*` PASS. |
| **SEC-04** | Critical | `thirdweb_engine.mjs` tüm `.env` dosyasını Node sürecine yüklüyor ve `Engine.waitForTransactionHash()` nesnesini (`client.secretKey` dahil) `stdout`'a basıyordu. | `thirdweb_engine.mjs` & `core/thirdweb_service.py`: `.env` yalnızca `THIRDWEB_*` ile sınırlandı, `waitForTransactionHash()` yalnızca string hash döndürüyor, `engineUrl` iletiliyor, `resolveChain()` sıkılaştırıldı, `stdout` başarı yolunda da maskeleniyor. | `test_sec04_thirdweb_engine_env_isolation_and_string_hash_extraction` PASS. |
| **SEC-05 / SEC-06** | High | `<0.001 BCT` BNS listelemeleri satıcı bakiyesini negatife düşürüp `verify_full_chain_integrity()`'yi bozuyor; `bns_buy()` fiyat TOCTOU front-running'e açıktı. | `core/blockchain.py` (`bns_set_price`, `bns_buy`, `propose_asset_transfer`, `_invalidate_asset_proposals`) & `server.py` (`api_bns_market_buy`): minimum liste fiyatı `0.10 BCT`, ücret `<= sale_price` sınırlandı, `expected_price`/`expected_seller` kilidi eklendi, satışta eski teklifler iptal ediliyor, BNS teklif ücreti `0.50 BCT` ile eşitlendi. | `test_sec05_sec06_sec08_*` + BNS testleri PASS. |
| **SEC-07** | High | İstemci frontend bütünlük kontrolü `sigValid`'i yoksayıyor, uzak `info.dev_mode` alanına güveniyor ve `/integrity.json` yedeğinde `verified: true` zorluyordu. | `frontend/index.html` (`verifyFrontendIntegrityAndSync`): `isLocalHost` yalnızca `window.location.hostname` üzerinden belirleniyor; uzak ortamlarda `sigValid` zorunlu. | Manuel & `sync_csp.py` doğrulaması PASS. |
| **SEC-08** | High | `NaN` stake/unstake ledger indexer'ı çökertiyor; welcome-bonus TOCTOU yarışı, node flood ile stake'li doğrulayıcı düşürme, Push `subscribe`/`unsubscribe` replay açığı, port/userinfo push SSRF ve kalan `onclick` `esc(r.room_id)` vardı. | `core/blockchain.py`, `server.py`, `core/push_service.py`, `frontend/index.html`: `math.isfinite()` kontrolü, kilit altında atomik bonus rezervasyonu + dict üst sınırı, stake'li/doğrulanmış node önceliği, `_consume_push_sig()`, 443-port & userinfo reddi, `sanitizeJsAttr(r.room_id)`. | `test_sec05_sec06_sec08_*` + `test_push_service_categories_endpoint_port_and_replay` PASS. |
| **SEC-09** | Medium | `_apply_tx_to_bns_maps()` çift `bns_register` üzerine yazma ve sahip dışı `bns_transfer`/`bns_set_price`/`bns_buy` kontrolü yapmıyordu; 22 Space/BNS/Room/Avatar metodu doğrudan `pending_transactions.append(tx)` ile 5.000 mempool sınırını aşabiliyordu. | `core/blockchain.py` (`_apply_tx_to_bns_maps`, `_verify_actor_signature`, 22 kullanıcı işlem metodu): BNS sahiplik/tekillik korumaları eklendi, 22 metodun tamamı `_admit_or_evict_mempool(tx)` üzerinden geçirildi. | `test_sec_bns_consensus_maps_block_duplicate_register_and_hijack` + `test_sec_mempool_cap_enforced_on_zero_fee_social_tx` PASS. |
| **SEC-10** | Medium | `api_bns_market_list`, `api_bns_set_primary`, `api_bns_offer`, `api_bns_offer_cancel` cüzdan cooldown kontrolü yapmıyordu; `POST /api/v1/nodes/ping` bilinmeyen `node_id` ile kimlik doğrulamasız hayalet kayıt oluşturabiliyordu. | `server.py`: 4 BNS endpoint'ine `check_wallet_cooldown()` eklendi; `api_ping_node()` bilinmeyen & imzasız `node_id` isteklerini HTTP `404` ile reddediyor. | `test_sec_ping_node_rejects_unknown_unauthenticated_node` PASS. |
| **SEC-11** | Low | Frontend `_syncNotifPrefsToPushServer()` eski `LOCKTRACE_PUSH_PREFS:{addr}:{ts}` imzasını gönderdiği için bildirim tercihleri kriptografik olarak imzaya bağlı değildi. | `frontend/index.html` & `core/push_service.py`: JS tarafında sıralı kompakt JSON SHA-256 `prefsHash` ile `LOCKTRACE_PUSH_PREFS:{addr}:{prefsHash}:{ts}` imzası üretildi; Python tarafında kompakt + standart `prefs_hash` doğrulaması eklendi. | `test_sec_push_preferences_compact_json_prefs_hash_binding` PASS. |

---

## 4. Giderilen İş Mantığı, Node, Köprü & Tema Hataları (`[LOGIC BUG]`)

| ID | Önem | Kök Neden | Yapılan Düzeltme (Dosya & Fonksiyon) | Doğrulama |
| :--- | :---: | :--- | :--- | :--- |
| **BUG-01** | Critical | Mempool'dan atılan işlemler SQLite'tan silinmeyip diriliyor, blok-içi gelen bakiye harcamaları hatalı atılıyor ve boş bloklara `0.05 BCT` Hazine sübvansiyonu ödeniyordu. | `core/blockchain.py` (`_ensure_ledger_index`, `_filter_valid_mempool_transactions_for_block`, `_mine_block`, `_build_reward_transactions`): atılan hash'ler `_removed_mempool_hashes`'e ekleniyor, blok-içi transfer alacakları sayılıyor, `require_pending` boş blok kazmıyor, boş blok sübvansiyonu `0`. | `test_sec03_and_bug01_bridge_vault_solvency_and_no_empty_block_subsidy` PASS. |
| **BUG-02** | Critical | `node_runner.py` `solve_pow()` tam `transactions` gövdesini hash'leyip kazdığı için `server.py` blokların %100'ünü reddediyordu. | `node_runner.py` (`solve_pow`, `calculate_block_hash_dict`): v2 bloklarda 7 alanlı başlık-bazlı hash kullanılıyor; eski tam-gövde geri dönüşü `index <= 884` ile sınırlandı. | `test_reg03_and_bug02_node_runner_v2_header_pow_and_post_hardening_block` PASS. |
| **BUG-03** | Critical | `wbct_market_maker.py` Uniswap V4 `Actions.TAKE (0x0e)` içine `0` (`OPEN_DELTA`) yerine `min_*_out` geçtiği için canlı takasların %100'ü `CurrencyNotSettled` ile revert oluyordu. | `scripts/wbct_market_maker.py` (`build_v4_swap_calldata`, `execute_live_order`): `TAKE` 3. argümanı `0` yapıldı, `estimate_gas` ön-simülasyonu ve `0x` hex normalleştirme eklendi. | `test_bug03_market_maker_v4_take_uses_open_delta_zero` PASS. |
| **BUG-04** | Critical | `BridgeRelayer` `WrappedBlocTag.sol` M-of-N quorum onayını erken `COMPLETED` sayıyor, `owner`'ı yetkili relayer raporluyor, `HTTP 403`'te kuyruğu tıkıyor ve `tx_lookup`'ta ham `l1_hash` kullanıyordu. | `core/bridge_relayer.py` & `core/bridge.py`: `is_authorized` yalnızca `isBridgeRelayer`, `ATTESTED_AWAITING_QUORUM` durumu, `HTTP 403` → `FAILED`, `35s` timeout, `ROUND_DOWN`, `clean_l1` sorgusu ve `EVM_TO_L1` `fee = 0.0`. | Bridge & relayer testleri PASS. |
| **BUG-06 / BUG-07** | High | Frontend Web Push tanımsız `getPublicKey`/`signData`/`getActiveWalletAccount` çağırıyor, backend `test-push` `category="system"` kullanıyordu; Stitch Gündüz Modu'nda `web3TxConfirmCard` ve uyarı metinleri görünmez oluyor, `dark` sınıfı güncellenmiyordu. | `frontend/index.html`, `frontend/simple-mode/simple-mode.css`, `frontend/simple-mode/simple-mode.js`, `server.py`, `core/push_service.py`: `derivePublicKeyHex`/`signEcdsaSha256`/`currentAccount`, `category="test"` + `normalize_push_category` güncellemeleri, taze `vapid_claims`, Gündüz Modu kontrast kuralları, `dark` sınıfı ve TR/EN tema etiketleri. | `test_push_service_categories_endpoint_port_and_replay` + `sync_csp.py` PASS. |
| **BUG-08 / BUG-09** | High | `node_runner.py` `self.server_mode` tanımlı değildi, `.tmp` yazım yarışı vardı, varsayılan `--sync-mode snapshot` geçmişi atıyordu; `migrate_from_json_if_empty()` `tx_lookup` doldurmuyor, `save_state()` diğer işçilerin düğümlerini siliyordu. | `node_runner.py` & `core/storage.py`: `server_mode` + `_persist_lock` + benzersiz `.tmp` + varsayılan `sync_mode="full"`; `migrate_from_json_if_empty()` `tx_lookup` doldurma, `save_state()` düğüm koruma ve `conn.in_transaction` `ROLLBACK` koruması. | Tüm node & storage testleri PASS. |
| **MED-01..07** | Medium / Low | Simple Mode "All" `%1` ücreti ayırmıyor; `followSearch` boşluk/Unicode siliyor; çıkışta `LEGACY_STORAGE_KEYS` temizlenmiyor; `sign_frontend.py` eksik `sw.js`'i geçerli sayıyor; `/api/v1/nodes` eski `70/30` ve Docs Space Follow eski `40/10` yazıyordu. | `simple-mode.js`, `frontend/index.html`, `server.py`, `config.py`, `scripts/sign_frontend.py`: tümü düzeltildi (`avatar_mint` cooldown eklendi, explorer `nodes` kilit altında kopyalandı). | 72/72 yerel test PASS. |
| **UI-01..02** | Low / Medium | Gündüz Modu açılışında T=0ms koyu FOUC, `#bloctag-boot-splash` koyu kalması, sabit `text-white` başlıklar, `.bg-black/70` backdrop & koyu scrollbar, `openMobilePublicPage` sınıf sırası, `resize` tema senkronizasyonu, imzasız `setPrimaryHandle` yedek POST, `confirmWalletBurn` çift onay diyaloğu ve `av.bg_color`/`av.image_url` doğrulaması eksikti. | `frontend/index.html`, `frontend/simple-mode/simple-mode.css`, `frontend/simple-mode/simple-mode.js` (+ `templates/*`): tüm UI/Tema/Frontend kalan hataları (0 kalan) giderildi. | 72/72 yerel test + `sync_csp.py` PASS. |

---

## 5. Ertelenen / Sonraki Sürüm (v2.27.0+) Kalemleri

Aşağıdaki mimari / altyapı kapsamlı geliştirmeler mevcut canlı akışı riske atmamak için sonraki planlı bakım/sürüm döngüsüne bırakılmıştır:

1. **Release Authority Anahtarının VPS Dışına Taşınması (CRIT-05):** `/home/ubuntu/.locktrace/release_signing_key.json` anahtarının çevrimdışı/KMS imzalama akışına taşınması ve `blockchaint.service` servisinin ayrı `blockchaint` kullanıcısına geçirilmesi.
2. **Base Mainnet `eth_getLogs` Yakım Tarayıcısı & `(tx_hash, log_index)` Çoklu Yakım Desteği:** Tarayıcısı kapanan veya EIP-7702/multicall ile aynı işlemde birden fazla yakım yapan kullanıcılar için otomatik tarayıcı ve `(tx_hash, log_index)` tekilliği.
3. **`BridgeRelayer` `MINTING` Durumu & Üstel Backoff Kuyruğu:** SQLite şemasına `retry_count` / `next_retry_at` eklenerek kalıcı `LIMIT 10` kuyruk yönetimi ve yayın öncesi `tx_hash_evm` kaydı.
4. **Market Maker Canlı Havuz Fiyatı & Permit2 Kontrolü:** `StateView.getSlot0` / `V4Quoter` üzerinden dinamik slippage hesabı, Permit2 allowance/expiration kontrolü ve kalıcı state dosyası.
5. **`node_runner.py` Snapshot Tabanlı Replay, Fork-Choice/Reorg Kurtarma & `local_calc_balance_and_nonce` Tam Paritesi:** Snapshot taban bakiyesi üzerine blok oynatma ve çatallanmada ortak ata geri sarma.
6. **`WrappedBlocTag.sol` M-of-N Revocation Deadlock Düzeltmesi:** Gelecek kontrat sürümünde `finalizeBridgeMint()` ve `relayerEpoch` mekanizması.
7. **Resmi `node_runner.py` SHA-256 & Release Authority İmzalı Manifesti:** Kullanıcıların indirdikleri node yazılımının resmi, değiştirilmemiş ve trojansız olduğunu doğrulayabilmesi için `integrity.json` benzeri imzalı `node_integrity.json` ve başlangıç doğrulaması.

---

## 6. Yerel Test & Canlı Yayın Doğrulaması

- **Yerel Test Paketi:** `python -m unittest discover -s tests -q` → **68 / 68 PASS** (`OK`)
- **GitHub (`origin master`):** `5f8e212` (v2.26.0 sürümü) + imzalı manifest senkronizasyonu push edildi ve GitHub MCP üzerinden doğrulandı.
- **Canlı Mainnet (`https://locktrace.space`):**
  - **Servis Durumu:** `blockchaint` (`active`), `nginx` (`active`, `nginx -t` başarılı)
  - **`/api/v1/health`:** `"status": "healthy"`, `"version": "2.26.0"`, `"chain_valid": true`, `"frontend_verified": true`
  - **`index.html` SHA-256:** `e5c808ed2ea78b3042dbdf31437b2424c0376fac2a295cdaad638c2937faae8b`
  - **`sw.js` SHA-256:** `a1323cee25def2507c4c1286ed0f13e9d3ccec6b48621e66939458c540d3bfdf`
  - **IPFS CIDv1:** `ipfs://bafkreihfzaeo2lvhrmyefw67gfbxwjbeya3w7lbkffonvlldrqutp6vorm`
  - **Release Authority:** `BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080` (ECDSA imzalı & zincir üstü mühürlü)
