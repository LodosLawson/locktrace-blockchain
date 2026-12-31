// Shared by Classic Pro and UI v2. Dates reflect repository entries, not deployment times.
// Newest first: ISO date, source commit, release, Classic build, UI v2 build, categorized notes.
// Empty version slots are intentional. Never infer skipped numbers from adjacent builds.
(() => {
  'use strict';
  const history = [
    ["2026-12-31","","2.40.0","155","84","Update Optimized UI v2 desktop fullscreen Wallet layout with wider balance card proportions, fluid compact/8-decimal balance typography, zero-clipping quick actions, and auto-expanded confirmed block balances on the Balances tab.","Fix Hardened standalone node_runner.py startup registration order before first attestation, added per-height attestation backoff for unstaked observer nodes, and respected --role observer by disabling local PoW mining."],
    ["2026-12-29","","2.39.4","","82","Update Optimized UI v2 with cache-first versioned service worker assets, lazy-loaded ethers.js, offline client-side Receive QR generation, WCAG contrast/focus/ARIA accessibility improvements, and PWA manifest shortcuts.","Security Fixed validator_slash v3+ parity, added cached health & ETag/304 responses, parallel Base RPC quorum verification, BridgeRelayer WAL/TimeExhausted/gas-ceiling hardening, and O(N) chain validation & Explorer indexing."],
    ["2026-12-27","","2.39.3","154","81","Security Hardened validator_slash consensus/node parity, V3+ fail-closed on-chain evm_address relayer verification, server-side UI v2 403 tamper lock, rooms notifications rate-limiting, Classic v4-only vault persistence in modern browsers, secure backup tempdirs, Nginx port 80 server_tokens off, pinned Python dependencies, and VPS PHOTO_AI_TOKEN.","Update Synchronized Whitepaper, README, Security disclosures, UI v2 and Classic API Docs with active v2.39.x tokenomics (80% creator royalties, 50/40/10 split, V4 rules, 24h unbonding, LWMA stall floor 4) and full English Room UI copy."],
    ["2026-12-25","","","153","71","New Yaban, our game: play it or download it from the UI v2 home page.","New Opening film: the characters of Yaban land on UI v2 by parachute, dig in and light a torch."],
    ["2026-12-25","","2.39.2","152","70","Security Hardened validator attestation chain-binding, 2-step .bct asset transfer handle verification, Base bridge claim negative-cache isolation, RPC quorum failover, and canonical bridge vault pinning.","Fix Resolved UI v2 PIN protection downgrade persistence, Site Security verification after MetaMask Mobile load, photo publish CRLF/handle signature normalization, and Room topic/reply whitespace binding.","Update Aligned comment (140), room topic (120/500) and reply (280) limits, avatar swap fee previews (0.40 BCT), dark-mode photo preview contrast, and full English labels across Classic Pro."],
    ["2026-12-22","","2.39.1","151","69","Security Hardened JPEG metadata scanning, peer photo fetch bounds, avatar color validation and cross-origin script verification.","Fix Preserved upstream photo HTTP status codes, normalized BNS handles on photo posts, and cleaned up removed wallets and composer previews.","Update Synced 80% creator royalty and photo like fee descriptions across UI v2."],
    ["2026-12-22","","","150","68","Update Creator earnings are easy to read on every photo and post color in Reels.","Fix Site Security verifies all signed release files in the browser again."],
    ["2026-12-22","","","149","67","Update New BlocTag wordmark with version in the mobile header.","Fix Header buttons stay on screen on narrow phones."],
    ["2026-12-22","","","148","66","Update Space has one Post button, next to each post in Reels.","Update The double-tap hint is at the top of the first post and goes away after a like or swipe.","Fix The photo area says when photos are not open yet and can be checked again."],
    ["2026-12-22","","2.39.0","147","65","New Photos are stored in the blockchain. Choose the quality in Space and see the price before you publish.","New BlocTag home page with live earnings, latest photos and network numbers.","Update Likes and comments pay 80% to the owner. Post fees go 50% to the treasury, 40% to node operators and 10% to observers.","Update Likes on photos cost 0.05 BCT and comments 0.07 BCT.","Security Photos are checked on the node before they are published. Reports from three wallets blur a photo.","Fix New nodes can download and verify the whole chain again."],
    ["2026-12-20","0eb63ec","2.38.0","","64","New Added V4 on-chain attestation validator rewards, solo decay and 100-block epoch observers at block #2000.","New Moved Reels Info icon to top-left with Stream Index inside, lowered right rail, added tap-text reading mode on Feed photo cards, icon-only Publish button and tap-name identity switcher.","Fix Refined Space composer and Reels ergonomics for mobile and desktop."],
    ["2026-12-20","","","146","50","Fix Restored listing, repricing and delisting .bct handles for sale in UI v2."],
    ["2026-12-18","","","145","49","New Browse release notes from the first LockTrace build in Classic Pro and UI v2.","Update Search by version or feature and jump to a release on any screen."],
    ["2026-12-17","a0a3d40","","","48","New Added post history, royalty holder details and avatar previews.","Update Added date and time filters and a switch for exact wallet balances.","Fix Kept long handles and Explorer controls inside their cards."],
    ["2026-12-17","0bb254f","","","47","Fix Prevented overlapping Explorer results and adapted tab names to screen width."],
    ["2026-12-17","156d7a6","","","46","Update Separated Activity, Analytics and Balances. Simplified profile filters."],
    ["2026-12-17","a13ee7a","","","45","Fix Improved mobile layout, room navigation and payment screens."],
    ["2026-12-17","64803aa","","144","","Update Improved Space, profiles, notifications and keyboard navigation in Simple mode."],
    ["2026-12-17","d28f166","","143","","Update Simplified the wallet, payment review and recovery setup in Simple mode."],
    ["2026-12-17","4d02b11","2.37.1","142","44","Fix Reconciled wallet activity with confirmed balances."],
    ["2026-12-16","7c0ffe8","","","42","Fix Kept the verified version visible for the documented historical ledger warning."],
    ["2026-12-16","b9b785a","","141","41","New Displayed confirmed changes in balance and historical Bridge credits."],
    ["2026-12-16","aa013ad","","","40","New Added balance history and mention alerts. Restored Base wallet sessions."],
    ["2026-12-15","30ee8cc","","140","39","New Added held-order recovery to Pro and expanded wallet actions in UI v2."],
    ["2026-12-15","266cdec","","139","38","Security Added signing safeguards and release verification for UI v2."],
    ["2026-12-15","49276ca","","","37","New Added an optional double-tap gesture to like posts."],
    ["2026-12-15","1acbf67","2.37.0","138","36","Fix Aligned exact balances, transfer fees and Bridge recovery."],
    ["2026-12-15","48effa5","","","35","New Added signed recovery for eligible held Bridge orders."],
    ["2026-12-15","ecf31ae","","","34","Security Bound transaction details to signatures and improved Bridge checks."],
    ["2026-12-15","c982bf6","","137","32","Security Updated signed app checks, Bridge validation and node consistency."],
    ["2026-12-14","5132034","","","31","New Added paging for longer Space feeds."],
    ["2026-12-14","5ee9454","","","30","Update Made Reels independent of the selected feed."],
    ["2026-12-14","fcc14dd","","","29","New Added a version badge with network information."],
    ["2026-12-14","d381ee9","","","28","Update Separated search and Reels controls."],
    ["2026-12-14","a49aaa5","","","27","Update Made Reels easier to reach in Space."],
    ["2026-12-14","261cdb8","","","26","Fix Fitted Reels above the bottom navigation."],
    ["2026-12-14","d814bce","","","25","New Introduced vertical Reels in Space."],
    ["2026-12-14","790039d","","","24","New Added domain purchases and offers directly from profiles."],
    ["2026-12-14","98d30ac","","","23","Update Grouped the theme and interface switches."],
    ["2026-12-14","78743a8","","","22","Update Made the light theme the default."],
    ["2026-12-14","45d12aa","","","21","Fix Kept bottom navigation anchored when the keyboard opens."],
    ["2026-12-14","b88da69","","","20","Fix Adjusted the mobile app frame to keep controls visible."],
    ["2026-12-14","fa4bfae","","","19","Fix Improved the stability of mobile navigation."],
    ["2026-12-13","e175e9d","","","18","New Added dedicated post pages and shareable links."],
    ["2026-12-13","62a85b2","","","17","Update Added a filled heart for liked posts."],
    ["2026-12-13","c859e2f","","","16","Update Stabilized mobile gestures and zoom behavior."],
    ["2026-12-13","1ba034b","","","15","New Added threaded replies and a more compact New Room action."],
    ["2026-12-13","c4234ae","","","14","New Added consistent Back navigation."],
    ["2026-12-13","c308bb2","","","13","Update Put Home in the bottom navigation."],
    ["2026-12-13","ee83805","","","12","Update Standardized the layout of tabs across pages."],
    ["2026-12-13","f731755","","","11","New Added a header avatar and expandable Space controls."],
    ["2026-12-13","8b1cff2","","","10","Update Removed duplicate mobile navigation entries."],
    ["2026-12-13","7eef3ba","","","9","Fix Prevented profiles from overflowing narrow screens."],
    ["2026-12-13","6df952c","","","8","Fix Stabilized the bottom navigation while dialogs are open."],
    ["2026-12-13","b0f0ef0","","","7","Fix Restored signing with older encrypted wallets."],
    ["2026-12-13","4ea9290","","","6","Security Added an encrypted PIN vault for local wallets."],
    ["2026-12-13","058b6d6","","","5","New Added QR codes for receiving and camera scanning."],
    ["2026-12-13","f90c23f","","","4","Update Expanded the core screens and navigation."],
    ["2026-12-13","4d95022","","","3","New Added handle registration, the domain market and offers."],
    ["2026-12-13","fe8c262","","","2","Update Improved network refreshes and cached data loading."],
    ["2026-12-13","4b9da79","","","1","New Introduced UI v2 as a separate, installable wallet experience."],
    ["2026-12-13","91a5c2e","","136","","Update Deferred wallet and QR libraries until needed."],
    ["2026-12-13","adf285b","2.36.1","135","","Security Aligned browser security policies and improved edge protection."],
    ["2026-12-13","7f0b656","2.36.0","134","","Fix Corrected validator reward information and standardized English text."],
    ["2026-12-07","f00a53a","","133","","Fix Corrected snapshot sync and domain offer expiry."],
    ["2026-12-06","f4bc575","2.35.0","132","","New Added domain escrow controls and improved Simple mode."],
    ["2026-12-06","ae54514","2.34.0","","","Security The second review covered signed Space actions, API limits and Bridge compatibility."],
    ["2026-12-06","4e1b3f4","2.33.0","","","Security The first review aligned block checks and strengthened vault and delegation handling."],
    ["2026-12-06","9e0c34e","","131","","Fix Restored the desktop sidebar and responsive layout."],
    ["2026-12-06","fb5b5a4","2.32.0","130","","Fix Improved escrow settlement and expiry for domain offers."],
    ["2026-12-06","2891075","2.31.1","129","","Security Classic removed inline event handlers in the v2.31.1 security update."],
    ["2026-12-06","036c310","2.31.0","128","","Security Switched to local styles and strengthened PIN protection."],
    ["2026-12-06","ef7e521","2.30.0","127","","Security Bound signatures to version 3 blocks and authenticated peer messages."],
    ["2026-12-06","6b82876","2.29.0","126","","Security Moved release signing offline and hardened server operations."],
    ["2026-12-06","9a7f1fd","2.28.0","125","","Security Improved snapshot, vault and replay validation."],
    ["2026-12-04","20ae938","2.27.2","","","Fix Verified Base receipts against the matching block and reconciled attested orders."],
    ["2026-12-03","bed99ff","2.27.1","","","Fix Addressed findings across the Bridge, relayer and wallet flows."],
    ["2026-12-03","93e3e16","2.27.0","","","Fix Improved Bridge retries and price handling."],
    ["2026-12-03","5f8e212","2.26.0","124","","Fix Corrected Bridge, consensus and notification issues."],
    ["2026-12-02","f5fbb06","2.25.0","123","","Security Hardened wallet and network checks alongside the theme release."],
    ["2026-12-02","09429b7","","122","","Update Matched notifications and messages to the active theme."],
    ["2026-12-02","d3dfdd7","","121","","New Added desktop theme switching."],
    ["2026-12-02","f3bb4e9","","120","","New Added day and night preferences in mobile Pro."],
    ["2026-12-02","9740c59","","118","","New Added a light theme in Simple mode."],
    ["2026-12-01","dc1d9e7","","117","","Update Expanded browser access to Home and documentation."],
    ["2026-11-29","13bfe3b","","116","","New Added six categories of notification preferences."],
    ["2026-11-28","202c8a4","2.24.0","115","","Security Updated node and Rust validation after a system-wide review."],
    ["2026-11-26","8315cee","2.23.0","114","","Update Aligned security information and English interface text."],
    ["2026-11-26","487d9c8","2.22.0","","","New Added Base relayer activity and live market information."],
    ["2026-11-26","8c4e258","2.21.0","","","Security Improved proof-of-work difficulty checks across forks."],
    ["2026-11-25","3deda46","2.20.0","113","","Update Aligned documentation and user-facing protocol information."],
    ["2026-11-24","f957b5b","","112","","Fix Corrected navigation from mentions to profiles."],
    ["2026-11-24","773d2b8","2.19.0","111","","Security Added signed push tests and limits for expensive API requests."],
    ["2026-11-24","8d24414","","110","","Fix Reduced icon and layout flicker during startup."],
    ["2026-11-24","b2e6a7e","","109","","New Added ownership history for rooms."],
    ["2026-11-24","d060f2b","","108","","Update Displayed vault totals and forfeited funds."],
    ["2026-11-24","413496c","2.18.0","107","","New Added full post ownership transfers with on-chain history."],
    ["2026-11-24","77f695f","","106","","New Added a view for incoming transfer approvals."],
    ["2026-11-24","7de0eed","2.17.0","105","","Security Added recipient approval for asset transfers."],
    ["2026-11-24","dc6f5d4","","104","","Update Centralized protocol fee settings."],
    ["2026-11-24","9d00b14","","103","","New Added the account control center."],
    ["2026-11-24","d8cdc50","2.16.0","102","","Fix Corrected observer reward accounting and staking restrictions."],
    ["2026-11-24","a3aeae8","2.15.0","101","","New Added bulk transfers of Space royalty rights."],
    ["2026-11-24","d3a2007","2.14.0","100","","New Added post royalty transfers and redirected royalties from burned wallets."],
    ["2026-11-24","ae79aac","","99","","Fix Corrected stale assets when switching between Pro and Simple."],
    ["2026-11-24","3dff806","2.13.0","","","New Launched Rooms with special IDs and permanent avatars."],
    ["2026-11-23","2c3cb22","","98","","Update Reduced image size and improved image caching."],
    ["2026-11-23","2eb1c52","2.12.3","97","","New Connected follower and following lists to wallet profiles."],
    ["2026-11-23","195f764","","96","","Update Aligned the default language in Simple mode."],
    ["2026-11-23","4dd08bc","","95","","Update Simplified profile actions on small screens."],
    ["2026-11-22","0d0b087","","94","","Fix Corrected avatar sizing and mobile alignment."],
    ["2026-11-22","6ccc29f","","93","","New Added a Pro shortcut and a handle switcher."],
    ["2026-11-22","e7b317e","","92","","Update Reorganized the mobile navigation bar."],
    ["2026-11-22","18f83d9","","91","","Fix Updated the integrity check for the wallet connection library."],
    ["2026-11-22","0d0a641","","90","","Fix Prevented long post text from stretching the feed."],
    ["2026-11-22","f2c076c","","89","","Update Improved English text for browser translation."],
    ["2026-11-22","c2d1df1","","88","","Update Made Add to Home Screen more prominent."],
    ["2026-11-22","1047c8a","","87","","Update Revised the sharing flow for app installation."],
    ["2026-11-22","ad6d0b5","","86","","New Added access to the iOS share sheet."],
    ["2026-11-22","775557c","","85","","Fix Captured the app installation prompt earlier."],
    ["2026-11-22","9b8f4b4","","84","","Fix Prevented background content from showing through the welcome screen."],
    ["2026-11-22","f65dbb3","","83","","Fix Improved spacing above the mobile safe area."],
    ["2026-11-22","4c1db32","","82","","New Added mode selection on the first visit."],
    ["2026-11-22","f9c4b7d","","81","","Fix Removed duplicate top bars and bottom navigation."],
    ["2026-11-22","37f293b","","80","","Update Reduced flicker during background refreshes."],
    ["2026-11-22","893a346","","79","","Update Made the mode switch more compact."],
    ["2026-11-22","4fafd63","","78","","New Added inline comment previews to the feed."],
    ["2026-11-22","64b9b30","","77","","New Introduced the Simple and Pro mode switch."],
    ["2026-11-22","9800ea6","2.12.2","","","Fix Improved mobile menu behavior and transaction concurrency checks."],
    ["2026-11-22","a25a39b","2.12.1","","","New Added notification muting, swipe-to-close panels and more wallet signing options."],
    ["2026-11-19","f48f709","","76","","Update Removed automatic redirects to in-app browsers."],
    ["2026-11-19","180de63","2.12.0","","","Update Aligned cross-chain Bridge behavior with the protocol release."],
    ["2026-11-19","ec31a8d","","75","","Fix Improved recovery from mobile wallet connection timeouts."],
    ["2026-11-19","7f187c0","","74","","Fix Improved wallet requests from an installed PWA."],
    ["2026-11-19","0202297","","73","","Fix Corrected iOS link handling when returning to the app."],
    ["2026-11-19","ad978a3","","72","","Update Reduced friction when connecting a mobile wallet."],
    ["2026-11-19","fb307f0","","71","","Fix Improved Bridge initialization on mobile."],
    ["2026-11-19","68f3bca","","70","","Fix Corrected the integrity check for the MetaMask library."],
    ["2026-11-19","64d3d93","","69","","New Allowed a connected wallet address to be selected directly."],
    ["2026-11-19","e8632ba","","68","","Update Simplified native wallet connections and signing."],
    ["2026-11-19","5afb24a","","67","","New Added live Bridge transaction activity."],
    ["2026-11-19","0d296b9","","66","","Update Streamlined wallet signatures and mobile connection steps."],
    ["2026-11-19","b913310","","65","","Fix Restored direct signing on mobile."],
    ["2026-11-19","da33d4c","","64","","Fix Improved compatibility with MetaMask signing requests."],
    ["2026-11-19","f8039e2","","63","","Fix Corrected a MetaMask connection error."],
    ["2026-11-19","c7a8341","","62","","New Added direct MetaMask signing."],
    ["2026-11-17","dbc10b7","2.11.0","","","New Introduced observer staking and a three-way reward split."],
    ["2026-11-16","c9cd5a8","2.10.1","","","Fix Prevented the PIN vault and Back button from overlapping on mobile."],
    ["2026-11-16","ba9bf16","2.10.0","","","New Added a dedicated Receive view, payment tracking and profile history."],
    ["2026-11-16","1b24d20","2.9.9","","","Fix Restored the Follow button when switching between creator profiles."],
    ["2026-11-16","3a2de03","2.9.8","","","Fix Corrected balance drift and removed duplicate confirmed transactions from the queue."],
    ["2026-11-16","ef9c333","2.9.7","","","Update Introduced a transfer ceiling and improved validator coordination."],
    ["2026-11-15","a17c829","2.9.6","","","Security Updated wallet and network protections after a security review."],
    ["2026-11-15","0122eca","2.9.5","","","Security Strengthened transaction ordering and duplicate transaction prevention."],
    ["2026-11-13","116d615","2.9.4","","","Security Applied the next review of network and application safeguards."],
    ["2026-11-13","3a56a25","2.9.3","","","Security Completed the fixes from security review 19."],
    ["2026-11-13","b76e506","2.9.2","","","Security Addressed the seven findings from review 18."],
    ["2026-11-13","077a3f2","2.9.1","","","Security Applied the follow-up fixes from review 17B."],
    ["2026-11-12","43d2e47","2.9.0","","","Security Applied the seven changes from security review 17."],
    ["2026-11-12","bbebb9b","2.8.9","","","Security Addressed eight findings from security review 16."],
    ["2026-11-12","3e9dfda","2.8.8","","","Security Addressed eight findings from security review 15."],
    ["2026-11-12","2a78932","2.8.7","","","Security Normalized letter casing and applied security review 14."],
    ["2026-11-12","18dc5d6","2.8.6","","","Fix Improved Bridge gas handling and notification limits."],
    ["2026-11-12","8fd9cdc","2.8.5","","","Fix Corrected health reporting, Bridge mappings and light-client verification."],
    ["2026-11-11","ce09bd5","","61","","Update Introduced the green padlock logo across the app and install icons."],
    ["2026-11-11","bc553b1","2.8.4","","","Security Applied the server security review and follow-up fixes."],
    ["2026-11-11","d626b07","2.8.3","","","Fix Corrected follow history for creators."],
    ["2026-11-11","750caa6","2.8.2","","","Fix Corrected address handling and verification of single-transaction proofs."],
    ["2026-11-11","51f5372","2.8.1","","","Security Strengthened mining and Merkle proof checks."],
    ["2026-11-11","d9a9f2b","2.8.0","","","Security Improved safeguards across the web app, contracts and node infrastructure."],
    ["2026-11-11","e06be95","2.7.0","","","New Added snapshot sync and GPU mining support."],
    ["2026-11-11","e06be95","2.6.0","","","Update The whitepaper records compact block relay, reducing the data nodes need to exchange."],
    ["2026-11-11","560fe3d","2.5.0","","","New Added recovery for stalled blocks and fee-based queue management."],
    ["2026-11-10","c9c4187","2.4.0","","","Security Extended the security review with seven additional findings."],
    ["2026-11-10","ae79fc2","2.3.0","60","","Security Applied the first documented hardening review and updated the whitepaper."],
    ["2026-11-10","ae79fc2","2.2.0","","","Update The whitepaper describes concurrent block production and incremental ledger saves."],
    ["2026-11-09","d4eae2b","2.0.0","50","","Update Published the v2 architecture and technical whitepaper."],
    ["2026-11-08","74861dc","","42","","Fix Corrected burn-address accounting and spacing in the mobile feed."],
    ["2026-11-08","4040cda","","34","","Update Separated profile avatars from domain handles."],
    ["2026-11-08","b40d622","","33","","Fix Resolved overlapping elements in the profile dialog."],
    ["2026-11-08","7c3c770","1.9.8","32","","Fix Completed sales tracking across marketplace and direct offers."],
    ["2026-11-06","83447f7","1.9.7","","","Fix Included accepted offers in domain sales history."],
    ["2026-11-06","986fccc","1.9.6","31","","New Added bids and offers for .bct domains."],
    ["2026-11-06","81099d8","1.9.5","","","New Introduced the For You feed, hashtags, financial tags and mentions."],
    ["2026-11-05","bcef87b","1.9.4","","","New Added a directory of system wallets with grouped navigation."],
    ["2026-11-05","2fa6324","1.9.3","","","Update Standardized English messages across the app, API and nodes."],
    ["2026-11-05","c630ee8","1.9.2","","","Update Documented the network architecture and transaction flow."],
    ["2026-11-05","b51deea","1.9.1","","","Update Blocks could be triggered by time or by the number of pending actions."],
    ["2026-11-05","fa347bb","1.9.0","30","","Update Improved the speed of likes and network latency reporting. The early header also showed v1.8.6."],
    ["2026-11-05","98893aa","1.8.5","26","","New Users could choose a primary .bct handle for their wallet."],
    ["2026-11-05","98893aa","1.8.4","","","Update This signed frontend record was preserved during the mainnet sync."],
    ["2026-11-03","f12e073","1.5.2","13","","Update Translated tabs and dialogs into English."],
    ["2026-11-03","5eea7e1","1.5.1","12","","New Introduced Home and a central documentation library."],
    ["2026-11-02","e53f72b","1.5.0","11","","Security Added signed frontend releases, on-chain verification and node checks."],
    ["2026-11-02","3ecd42e","","10","","Fix Restored mouse-wheel scrolling."],
    ["2026-11-02","8c87ab3","","9","","Fix Improved mobile dialogs and keyboard dismissal."],
    ["2026-11-02","8760358","1.4.0","8","","New Added peer-to-peer block sharing, external mining and fee sharing."],
    ["2026-11-02","6a8af16","1.3.0","7","","New Added an encrypted local wallet vault, transaction proofs and SQLite storage."],
    ["2026-11-02","1d156dd","1.2.1","6","","Security Strengthened Space signatures and balance precision."],
    ["2026-11-02","a910ef1","","5","","Fix Improved iOS stability when the app returns from the background."],
    ["2026-11-02","6ad9dfc","","4","","Update Space introduced a tabbed mobile feed and a wallet-connected composer."],
    ["2026-11-02","553c314","","3","","New Added a mobile layout and app installation on phones and desktops."],
    ["2026-11-02","11363f7","","1.0.4","","Update The early wallet interface adopted a new design. The header displayed v1.0.4."],
    ["2026-11-02","8bb769e","1.2.0","","","Fix Transfers to new recipients became easier. Explorer gained a unified search."],
    ["2026-11-02","d45fc73","1.1.0","","","New Wallets gained 12-word recovery phrases and safer ledger saves."],
    ["2026-11-02","eaa3578","1.0.0","2","","New The first LockTrace build brought the blockchain, web wallet and installable app together."],
  ];

  const monthFormat = new Intl.DateTimeFormat('en-US', {month:'long', year:'numeric', timeZone:'UTC'});
  const dateFormat = new Intl.DateTimeFormat('en-US', {month:'short', day:'numeric', year:'numeric', timeZone:'UTC'});
  const isV2 = !!document.getElementById('v2-mobile-ver-btn');
  const labels = ['All', 'Release', 'Classic', 'UI v2'];
  const records = history.map(([date, source, release, classic, ui, ...notes]) => {
    const versions = [null, release, classic, ui];
    const tags = versions.map((v, i) => v && labels[i] + ' v' + v);
    const text = [source, ...tags.filter(Boolean), monthFormat.format(new Date(date)), date, ...notes].join(' ').toLowerCase();
    return {date, source, tags, notes, text};
  });

  function element(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  }

  function build() {
    const dialog = element('dialog', 'lt-notes');
    dialog.setAttribute('aria-labelledby', 'lt-notes-title');
    dialog.innerHTML = `
      <div class="rn-head">
        <div><h2 id="lt-notes-title">Release notes</h2>
          <p>LockTrace · <span class="rn-count" role="status"></span></p>
        </div>
        <button type="button" class="rn-close" aria-label="Close release notes" autofocus>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19"/></svg>
        </button>
      </div>
      <div class="rn-tools">
        <label class="rn-query">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/></svg>
          <input type="search" aria-label="Search release notes" placeholder="Search versions or changes" autocomplete="off" maxlength="96">
        </label>
        <div class="rn-tracks" role="group" aria-label="Version history"></div>
      </div>
      <div class="rn-main">
        <nav class="rn-index" aria-label="Versions by month"></nav>
        <div class="rn-jump"><select aria-label="Jump to version"></select></div>
        <section class="rn-story" aria-label="Changes by version" tabindex="0"></section>
      </div>
      <div class="rn-empty" hidden><strong>No matching versions</strong><p>Try a feature name or another version.</p>
        <button type="button">Clear filters</button>
      </div>`;
    document.body.append(dialog);
    const find = sel => dialog.querySelector(sel);
    const search = find('input');
    const tracks = find('.rn-tracks');
    const nav = find('.rn-index');
    const select = find('select');
    const story = find('.rn-story');
    let active = -1;
    let track = 0;
    let frame = 0;
    let anchors = [];
    let sections = [];
    function mark(i) {
      if (i === active || !anchors[i]) return;
      anchors[active]?.removeAttribute('aria-current');
      active = i;
      anchors[i].setAttribute('aria-current', 'true');
      select.selectedIndex = i;
      if (nav.clientHeight) {
        const y = anchors[i].offsetTop - nav.scrollTop;
        if (y < 0 || y + anchors[i].offsetHeight > nav.clientHeight)
          nav.scrollTop = anchors[i].offsetTop - nav.clientHeight / 3;
      }
    }
    function jump(i) {
      if (!sections[i]) return;
      story.scrollTop = sections[i].offsetTop;
      mark(i);
    }
    story.addEventListener('scroll', () => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        if (!dialog.open || !sections.length) return;
        let lo = 0, hi = sections.length;
        while (lo + 1 < hi) {
          const mid = Math.floor((hi + lo) / 2);
          if (sections[mid].offsetTop <= story.scrollTop + 2) lo = mid;
          else hi = mid;
        }
        mark(lo);
      });
    }, {passive:true});
    function render() {
      const terms = search.value.toLowerCase().trim().split(/\s+/);
      const results = records.filter(r => (!track || r.tags[track]) && terms.every(t => r.text.includes(t)));
      find('.rn-count').textContent = results.length + (results.length === 1 ? ' entry' : ' entries');
      find('.rn-main').hidden = !results.length;
      find('.rn-empty').hidden = !!results.length;
      Array.from(tracks.children).forEach((btn, i) => btn.setAttribute('aria-pressed', String(i === track)));
      active = -1;
      anchors = [];
      sections = [];
      const list = document.createDocumentFragment();
      const options = document.createDocumentFragment();
      const notes = document.createDocumentFragment();
      let month, group;
      results.forEach((r, i) => {
        const date = new Date(r.date);
        const heading = monthFormat.format(date);
        if (month !== heading) {
          month = heading;
          list.append(element('h3', '', month));
          group = element('optgroup');
          group.label = month;
          options.append(group);
        }
        const title = r.tags[track] || r.tags[1] || r.tags[isV2 ? 3 : 2] || r.tags[3] || r.tags[2];
        const anchor = element('button', '', title);
        anchor.type = 'button';
        anchor.addEventListener('click', () => jump(i));
        anchors.push(anchor);
        list.append(anchor);
        group.append(new Option(title, String(i)));
        const entry = element('article', 'rn-entry');
        if (r.source) entry.dataset.revision = r.source;
        const head = element('div', 'rn-heading');
        const stamp = element('time', '', dateFormat.format(date));
        stamp.dateTime = r.date;
        stamp.title = r.source ? 'Repository date · ' + r.source : 'Build date';
        head.append(element('h3', '', title), stamp);
        entry.append(head);
        const also = r.tags.filter(tag => tag && tag !== title);
        if (also.length) entry.append(element('p', 'rn-also', also.join('  ·  ')));
        const changes = element('ul');
        for (const note of r.notes) {
          const pos = note.indexOf(' ');
          const kind = note.slice(0, pos);
          const item = element('li', 'rn-' + kind.toLowerCase());
          item.append(element('span', 'rn-label', kind === 'Fix' ? 'Bug fix' : kind), element('span', 'rn-copy', note.slice(pos + 1)));
          changes.append(item);
        }
        entry.append(changes);
        sections.push(entry);
        notes.append(entry);
      });
      nav.replaceChildren(list);
      select.replaceChildren(options);
      story.replaceChildren(notes);
      nav.scrollTop = story.scrollTop = 0;
      mark(0);
    }
    labels.forEach((label, i) => {
      const btn = element('button', '', i === 1 ? 'Releases' : label);
      btn.type = 'button';
      btn.addEventListener('click', () => { track = i; render(); });
      tracks.append(btn);
    });
    let pending;
    search.addEventListener('input', () => {
      clearTimeout(pending);
      pending = setTimeout(render, 110);
    });
    select.addEventListener('change', () => jump(select.selectedIndex));
    find('.rn-empty button').addEventListener('click', () => {
      search.value = '';
      track = 0;
      render();
      search.focus();
    });
    find('.rn-close').addEventListener('click', () => dialog.close());
    dialog.addEventListener('click', ev => {
      if (ev.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      if (ev.clientX < rect.left || ev.clientX > rect.right || ev.clientY < rect.top || ev.clientY > rect.bottom) dialog.close();
    });
    // The underlying network dialog has its own Escape handler and focus trap.
    dialog.addEventListener('keydown', ev => {
      if (ev.key === 'Escape' || ev.key === 'Tab') ev.stopPropagation();
    });
    dialog.addEventListener('close', () => {
      clearTimeout(pending);
      if (!dialog.open) document.documentElement.classList.remove('lt-notes-open');
    });
    return () => {
      if (dialog.open) return;
      track = 0;
      search.value = '';
      document.documentElement.classList.add('lt-notes-open');
      dialog.showModal();
      render();
    };
  }
  let show;
  document.addEventListener('click', event => {
    if (!event.target.closest('[data-release-notes]')) return;
    if (!show) show = build();
    show();
  });
})();
