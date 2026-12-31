# LockTrace UI v2 — Design System & Architecture Baseline

**Source:** Stitch MCP Project `MIGRATED COPY of Modern Crypto Wallet App` (`projects/18229189947445555185`, v2 screens).
**Purpose:** Eliminate complexity across both Simple and Pro pages by providing a unified, calm, ultra-simple v2 interface for Web, Android, and iOS PWA. This also serves as the clean structural baseline before building `uiv3` later.

## 1. Visual Language (`bloctag-v2` / Kinetic Minimalist Crypto)
- **Canvas:** `#131315` (`--v2-bg`)
- **Tonal Surfaces:** `#0e0e10` (lowest/sidebar), `#1b1b1d` (cards), `#1f1f21` (containers), `#2a2a2c` (active/high), `#353437` (highest)
- **Primary Brand:** `#4edea3` (mint accent), `#10b981` (primary CTA), `#12d594` (hover)
- **Typography:** `Geist` (UI/headings) + `JetBrains Mono` (addresses, hashes, numbers) + `Material Symbols Outlined`
- **Grid & Radii:** 8px spacing rhythm, `20px–24px` card radii, `9999px` pill buttons & segmented controls
- **Morph Tabs (`.v2-morph-tabs` + `.v2-icon-pill`):** Standard UI v2 compact navigation control used across Space, Profile, Wallet, Explorer, BNS, Bridge, Wallet Setup, and Settings. Inactive items render as clean icon-only pills (with desktop hover tooltips); tapping/activating morphs the active item into `[Icon + Label]` to save horizontal space without sacrificing clarity.

## 2. Ultra-Simple Page Map (13 Complete Pages — Core + Pro)
### Core Pages
1. `home` — Ana Sayfa (Canlı ağ özeti, hızlı işlemler, son blok/aktivite)
2. `wallet` — Cüzdanım (Bakiye hero kartı, Gönder/Al/Yak, çoklu cüzdan, işlem geçmişi)
3. `send` — Para Gönder (Alıcı / `.bct` BNS adı, tutar, %25/%50/MAX, canlı ücret)
4. `create-wallet` — Cüzdan Oluştur & İçe Aktar (12 kelime oluşturma veya içe aktarma)
5. `space` — Space (Sosyal akış, trend etiketler, gönderi detay/yorumlar, profil/takip, bildirimler)
6. `rooms` — Odalar / Topluluklar (Oda listesi, konular, yanıtlar, beğeni)

### Pro Pages (Redesigned Ultra-Simple)
7. `bns` — BNS `.bct` İsimler (Tek arama kutusu, müsaitlik, pazar, teklifler)
8. `explorer` — Ağ & Explorer (Evrensel arama, 4 canlı metrik, bloklar, işlemler, zenginler)
9. `nodes` — Düğüm & Staking (Aktif düğümler, validator/observer stake, `node_runner.py` indir)
10. `system-wallets` — Sistem & Bot Cüzdanları (Hazine, Köprü, Stake ve bot cüzdanları)
11. `bridge` — Köprü / Bridge (LockTrace BCT ↔ Base wBCT, canlı ayarlar ve geçmiş)
12. `api-docs` — API & Geliştirici (Gruplanmış uç noktalar + tek tık canlı test)
13. `settings` — Güvenlik & Ayarlar (Bütünlük, tema, PWA kurulum rehberi, Whitepaper, Klasik UI)

## 3. Security & Data Policy
- **Zero Mock Data:** All views bind directly to live `/api/v1/*` endpoints with clean contextual empty states.
- **Strict CSP:** Zero inline scripts and zero inline `on*` event attributes (`script-src 'self'; script-src-attr 'none'`).
- **Server-Side Tamper Lock (`v2.39.3` / `v81`):** Live `/uiv2/` routes enforce a fail-closed HTTP 403 guard against `uiv2/integrity.json` (`Cache-Control: no-store`).

## v84 (2026-12-31 — Protocol v2.40.0)
- Desktop fullscreen Wallet (`>= 1200px`): widened 2-column canvas (`1200px`), fluid balance typography (`clamp`) with automatic 8-decimal precision scaling, zero-clipping quick actions and chips, and auto-expanded confirmed block balances on the Balances tab.

## v82 (2026-12-29 — Protocol v2.39.4)
- Cache-first Service Worker for versioned assets/vendors/avatars/icons (keeping HTML & manifest network-first for HTTP 403 tamper lock), lazy SRI-pinned `ethers.umd.min.js` (505 KB), offline client-side Receive QR SVG generator (`uiv2/js/qr.js`), WCAG AA light-theme contrast, `:focus-visible`, ARIA tablists/icons, global `prefers-reduced-motion`, and PWA manifest shortcuts.

## v81 (2026-12-27 — Protocol v2.39.3)
- Server-side `/uiv2/` 403 tamper lock, `no-store` on `/uiv2/integrity.json`, updated 80% creator royalty & `/api/v1/peers` API Docs, 24h validator unbonding & V4 split details, and fixed 40-zero Treasury fallback address.

## v65 (2026-12-22)
- Brand: "BlocTag" with the logo from `/icons/icon-192.png`, and "By LockTrace" below it.
- `uiv2/js/pages-home.js`: Home with introduction, live earnings, latest on-chain photos and shortcuts. Visitors without a wallet start here.
- `uiv2/js/photos.js`: one photo studio (quality slider, live price, Feed and Reels preview) for the Space composer and the Post window. Photos are shared from Space only; there is no separate photo page.
