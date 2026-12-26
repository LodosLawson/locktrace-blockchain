/* LockTrace UI v2 — on-chain photos: composer with quality control, feed cards, blur and reports.
 * No inline handlers. The photo bytes sent here are the bytes stored in the blockchain. */
(function (global) {
  'use strict';

  const V2 = global.LTv2;
  if (!V2) return;

  const MAX_SOURCE_BYTES = 30 * 1024 * 1024;
  const MAX_LONG_EDGE = 1440;
  const MIN_SHORT_EDGE = 320;
  const Q_MAX = 90;
  const Q_MIN = 58;
  const Q_FLOOR = 35;
  const PRESETS = [['Small', 32], ['Standard', 60], ['High', 120], ['Maximum', 256]];
  const DEFAULT_KB = 60;
  const DEFAULTS = {
    open: false, new_split_active: true, network: 'mainnet', post_fee_bct: 0.1, fee_per_kb_bct: 1, like_fee_bct: 0.05,
    comment_fee_bct: 0.07, report_fee_bct: 2, max_bytes: 262144, free_rejections: 5, reports_to_blur: 3
  };

  /* ── Prices and status ── */
  const posNum = (val, fallback) => {
    if (typeof val === 'boolean' || val === null || val === '') return fallback;
    const n = Number(val);
    return Number.isFinite(n) && n > 0 ? n : fallback;
  };
  const posInt = (val, fallback) => {
    const n = posNum(val, NaN);
    return Number.isFinite(n) && Math.floor(n) > 0 ? Math.floor(n) : fallback;
  };
  const nonNegInt = (val, fallback) => {
    if (typeof val === 'boolean' || val === null || val === '') return fallback;
    const n = Number(val);
    return Number.isFinite(n) && n >= 0 ? Math.floor(n) : fallback;
  };
  function sanitizeConfig(raw) {
    const d = (raw && typeof raw === 'object') ? raw : {};
    const netRaw = typeof d.network === 'string' ? d.network.trim() : '';
    return {
      open: typeof d.open === 'boolean' ? d.open : DEFAULTS.open,
      new_split_active: typeof d.new_split_active === 'boolean' ? d.new_split_active : DEFAULTS.new_split_active,
      network: /^[a-z0-9_-]{1,32}$/i.test(netRaw) ? netRaw.toLowerCase() : DEFAULTS.network,
      post_fee_bct: posNum(d.post_fee_bct, DEFAULTS.post_fee_bct),
      fee_per_kb_bct: posNum(d.fee_per_kb_bct, DEFAULTS.fee_per_kb_bct),
      like_fee_bct: posNum(d.like_fee_bct, DEFAULTS.like_fee_bct),
      comment_fee_bct: posNum(d.comment_fee_bct, DEFAULTS.comment_fee_bct),
      report_fee_bct: posNum(d.report_fee_bct, DEFAULTS.report_fee_bct),
      max_bytes: posInt(d.max_bytes, DEFAULTS.max_bytes),
      free_rejections: nonNegInt(d.free_rejections, DEFAULTS.free_rejections),
      reports_to_blur: posInt(d.reports_to_blur, DEFAULTS.reports_to_blur)
    };
  }

  let config = { ...DEFAULTS };
  let configAt = 0;
  let configBase = '';
  async function loadConfig(fresh = false) {
    const base = apiBase();
    if (!fresh && configBase === base && Date.now() - configAt < 60000) return config;
    try {
      const res = await V2.apiGet('/api/v1/photos/config', { force: true, ttl: 0 });
      if (apiBase() !== base) return config;
      config = sanitizeConfig(res?.data);
      configAt = Date.now();
      configBase = base;
    } catch (_) {
      if (configBase !== base) {
        config = { ...DEFAULTS };
        configAt = 0;
        configBase = '';
      }
    }
    return config;
  }
  const isPhoto = pid => String(pid || '').startsWith('photo_');
  const likeFee = pid => (isPhoto(pid) ? config.like_fee_bct : 0.01).toFixed(2);
  const commentFee = pid => (isPhoto(pid) ? config.comment_fee_bct : 0.02).toFixed(2);
  const royaltyPercent = () => (config.new_split_active ? 80 : 20);
  const photoCost = bytes => Math.ceil(bytes / 1024) * config.fee_per_kb_bct + config.post_fee_bct;
  const kb = bytes => (bytes / 1024).toFixed(bytes < 10240 ? 1 : 0) + ' KB';
  const apiBase = () => (typeof V2.getApiBase === 'function' ? V2.getApiBase() : '');
  const photoUrl = id => (/^[0-9a-f]{64}$/.test(id) ? apiBase() + '/api/v1/photos/' + id : '');

  /* ── Compression ── */
  function codecOf(u8) {
    if (!u8 || u8.length < 16) return '';
    if (u8[0] === 0xff && u8[1] === 0xd8 && u8[2] === 0xff) return 'jpeg';
    const text = String.fromCharCode(...u8.subarray(0, 12));
    return text.startsWith('RIFF') && text.endsWith('WEBP') ? 'webp' : '';
  }

  /** Removes camera, location and comment segments from a JPEG without changing the picture. */
  function stripJpegMetadata(u8) {
    if (!u8 || u8.length < 4 || u8[0] !== 0xff || u8[1] !== 0xd8) return u8;
    const chunks = [u8.subarray(0, 2)];
    let offset = 2;
    let strippedBytes = 0;

    while (offset + 1 < u8.length) {
      if (u8[offset] !== 0xff) {
        chunks.push(u8.subarray(offset));
        break;
      }
      while (offset < u8.length && u8[offset] === 0xff) offset++;
      if (offset >= u8.length) break;
      const marker = u8[offset++];

      // Start of Scan (0xDA) or End of Image (0xD9): keep remainder verbatim
      if (marker === 0xda || marker === 0xd9) {
        chunks.push(new Uint8Array([0xff, marker]));
        chunks.push(u8.subarray(offset));
        break;
      }
      // Standalone markers without length
      if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) {
        chunks.push(new Uint8Array([0xff, marker]));
        continue;
      }
      if (offset + 2 > u8.length) {
        chunks.push(new Uint8Array([0xff, marker]));
        chunks.push(u8.subarray(offset));
        break;
      }
      const segLen = (u8[offset] << 8) | u8[offset + 1];
      if (segLen < 2 || offset + segLen > u8.length) {
        chunks.push(new Uint8Array([0xff, marker]));
        chunks.push(u8.subarray(offset));
        break;
      }
      // Drop ALL APP0..APP15 (E0..EF, incl. JFIF/EXIF/ICC/Photoshop APP13/Adobe APP14) and COM (FE)
      if ((marker >= 0xe0 && marker <= 0xef) || marker === 0xfe) {
        strippedBytes += segLen + 2;
        offset += segLen;
        continue;
      }
      chunks.push(new Uint8Array([0xff, marker]));
      chunks.push(u8.subarray(offset, offset + segLen));
      offset += segLen;
    }

    if (strippedBytes === 0) return u8;
    const total = chunks.reduce((acc, c) => acc + c.length, 0);
    const out = new Uint8Array(total);
    let pos = 0;
    for (const c of chunks) {
      out.set(c, pos);
      pos += c.length;
    }
    return codecOf(out) === 'jpeg' ? out : u8;
  }

  function canvasToBytes(canvas, mime, quality01) {
    return new Promise((resolve) => {
      try {
        canvas.toBlob(
          (blob) => {
            if (!blob) { resolve(null); return; }
            blob.arrayBuffer().then((ab) => resolve(new Uint8Array(ab))).catch(() => resolve(null));
          },
          mime,
          quality01
        );
      } catch (_) {
        resolve(null);
      }
    });
  }

  async function loadOrientedBitmap(file) {
    if (typeof createImageBitmap === 'function') {
      try {
        return await createImageBitmap(file, { imageOrientation: 'from-image' });
      } catch (_) {
        try {
          return await createImageBitmap(file);
        } catch (_) {}
      }
    }
    return await new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.addEventListener('load', () => { URL.revokeObjectURL(url); resolve(img); }, { once: true });
      img.addEventListener('error', () => { URL.revokeObjectURL(url); reject(new Error('Could not decode selected image.')); }, { once: true });
      img.src = url;
    });
  }

  let encoderType = '';
  async function pickEncoder() {
    if (encoderType) return encoderType;
    const probe = document.createElement('canvas');
    probe.width = probe.height = 16;
    probe.getContext('2d').fillRect(0, 0, 8, 8);
    encoderType = codecOf(await canvasToBytes(probe, 'image/webp', 0.8)) === 'webp' ? 'webp' : 'jpeg';
    return encoderType;
  }

  /** Finds the best picture that fits `maxBytes`: highest quality first, then smaller dimensions. */
  async function compress(source, maxBytes, isStale) {
    const type = await pickEncoder();
    const srcW = source.width || source.naturalWidth || 1;
    const srcH = source.height || source.naturalHeight || 1;
    const fit = Math.min(1, MAX_LONG_EDGE / Math.max(srcW, srcH));
    let w = Math.max(1, Math.round(srcW * fit));
    let h = Math.max(1, Math.round(srcH * fit));
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { alpha: false });

    const encode = async quality => {
      if (isStale()) throw new DOMException('Replaced by a newer setting', 'AbortError');
      const raw = await canvasToBytes(canvas, 'image/' + type, quality / 100);
      if (codecOf(raw) !== type) throw new Error('This browser cannot prepare photos.');
      const bytes = type === 'jpeg' ? stripJpegMetadata(raw) : raw;
      return { bytes, quality, w, h, codec: type };
    };
    const search = async (low, high) => {
      let best = null;
      while (low <= high) {
        const mid = (low + high) >> 1;
        const tried = await encode(mid);
        if (tried.bytes.length <= maxBytes) { best = tried; low = mid + 1; } else high = mid - 1;
      }
      return best;
    };

    for (;;) {
      canvas.width = w;
      canvas.height = h;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(source, 0, 0, w, h);
      const top = await encode(Q_MAX);
      if (top.bytes.length <= maxBytes) return { ...top, best: true };
      const found = await search(Q_MIN, Q_MAX - 1);
      if (found) return found;
      const short = Math.min(w, h);
      if (short <= MIN_SHORT_EDGE) {
        const last = await search(Q_FLOOR, Q_MIN - 1);
        if (last) return last;
        throw new Error('This photo does not fit. Choose a higher quality.');
      }
      const scale = Math.max(0.85, MIN_SHORT_EDGE / short);
      w = Math.max(1, Math.round(w * scale));
      h = Math.max(1, Math.round(h * scale));
    }
  }

  const sha256 = bytes => global.ethers.sha256(bytes).slice(2);
  const utf8 = text => global.ethers.toUtf8Bytes(text);

  /* ── Photo studio: choose, preview and set the quality ── */
  function mountStudio(host, { onChange = () => {}, caption = () => '' } = {}) {
    const uid = 'v2-ph-' + Math.random().toString(36).slice(2, 8);
    host.innerHTML = `
      <input type="file" class="v2-sr-file" id="${uid}" accept="image/*">
      <label class="v2-ph-drop" for="${uid}" data-drop>
        <span class="material-symbols-outlined">add_photo_alternate</span>
        <strong data-drop-title>Add a photo</strong>
        <small data-drop-sub>Choose from your device or drop it here</small>
      </label>
      <div class="v2-ph-edit" data-edit hidden>
        <div class="v2-ps-stage" data-stage>
          <img alt="Preview of your photo" data-img>
          <div class="v2-ps-reel-overlay" data-reel hidden>
            <div class="v2-ps-reel-cap" data-reel-cap></div>
          </div>
        </div>
        <div class="v2-row between wrap" style="gap:8px;">
          <div class="v2-ps-mode-seg" role="group" aria-label="Preview as">
            <button type="button" class="active" data-mode="feed">Feed</button>
            <button type="button" data-mode="reels">Reels</button>
          </div>
          <div class="v2-row" style="gap:6px;">
            <label class="v2-btn v2-btn-ghost xs" for="${uid}" data-change>Change</label>
            <button type="button" class="v2-btn v2-btn-ghost xs" data-remove>Remove</button>
          </div>
        </div>
        <div class="v2-ph-quality">
          <div class="v2-row between">
            <label for="${uid}-q"><strong>Quality</strong> <span data-level></span></label>
            <strong class="mono" data-cost></strong>
          </div>
          <input type="range" id="${uid}-q" class="v2-ph-range" min="16" max="256" step="4" value="${DEFAULT_KB}" data-range>
          <div class="v2-ph-presets" role="group" aria-label="Quality presets">
            ${PRESETS.map(([name, size]) => `<button type="button" data-preset="${size}">${name}</button>`).join('')}
          </div>
          <small data-stat aria-live="polite"></small>
        </div>
        <p class="v2-ph-note" data-note></p>
      </div>
    `;
    const el = key => host.querySelector('[data-' + key + ']');
    const input = host.querySelector('input[type=file]');
    const range = el('range');
    let source = null;
    let photo = null;
    let run = 0;
    let timer = 0;
    let shownUrl = '';
    let locked = false;

    const show = blob => {
      if (shownUrl) URL.revokeObjectURL(shownUrl);
      shownUrl = blob ? URL.createObjectURL(blob) : '';
      const imgEl = el('img');
      if (imgEl) {
        if (blob) imgEl.src = shownUrl; else imgEl.removeAttribute('src');
      }
    };
    const closeSource = () => { try { source?.close?.(); } catch (_) {} source = null; };
    const describe = () => {
      const limit = Number(range.value);
      el('note').textContent = `Stored in the blockchain permanently; it cannot be deleted. Photos are checked automatically: the first ${config.free_rejections} refusals are free, after that the photo fee is charged.`;
      range.style.setProperty('--fill', (limit - range.min) / (range.max - range.min) * 100 + '%');
      const level = PRESETS.reduce((a, b) => (Math.abs(b[1] - limit) < Math.abs(a[1] - limit) ? b : a));
      el('level').textContent = '· up to ' + limit + ' KB';
      host.querySelectorAll('[data-preset]').forEach(b => b.classList.toggle('active', b.dataset.preset === String(level[1])));
      range.setAttribute('aria-valuetext', level[0] + ', up to ' + limit + ' KB');
      el('cost').textContent = photo ? photoCost(photo.bytes.length).toFixed(2) + ' BCT' : '…';
      el('stat').textContent = !photo ? 'Preparing your photo…'
        : `${kb(photo.bytes.length)} · ${photo.w} × ${photo.h}` + (photo.best && photo.bytes.length < limit * 1000 ? ' · Best quality reached' : '');
    };
    const prepare = async () => {
      const mine = ++run;
      photo = null;
      describe();
      onChange();
      try {
        const result = await compress(source, Number(range.value) * 1024, () => mine !== run);
        if (mine !== run) return;
        photo = result;
        show(new Blob([photo.bytes], { type: 'image/' + photo.codec }));
      } catch (err) {
        if (mine !== run || err.name === 'AbortError') return;
        V2.toast(err.message || 'The photo could not be prepared.', true);
        el('stat').textContent = err.message || '';
        return;
      }
      describe();
      onChange();
    };
    const clear = () => {
      run++;
      clearTimeout(timer);
      closeSource();
      photo = null;
      if (input) input.value = '';
      show(null);
      if (el('edit')) el('edit').hidden = true;
      if (el('drop')) el('drop').hidden = false;
      onChange();
    };
    const choose = async file => {
      if (locked || !file) return;
      await loadConfig();
      if (!config.open) return V2.toast('Photo publishing is not open yet.', true);
      if (file.size > MAX_SOURCE_BYTES) return V2.toast('This file is larger than 30 MB.', true);
      const mine = ++run;
      try {
        const next = await loadOrientedBitmap(file);
        if (mine !== run) {
          try { next?.close?.(); } catch (_) {}
          return;
        }
        closeSource();
        source = next;
      } catch (_) {
        return V2.toast('This file cannot be opened as a photo.', true);
      }
      show(file);
      el('drop').hidden = true;
      el('edit').hidden = false;
      syncCaption();
      void prepare();
    };
    const syncCaption = () => { el('reel-cap').textContent = caption() || 'Your caption appears here'; };

    input.addEventListener('change', () => choose(input.files[0]));
    range.addEventListener('input', () => { describe(); clearTimeout(timer); timer = setTimeout(prepare, 220); });
    el('edit').addEventListener('click', ev => {
      const preset = ev.target.closest('[data-preset]');
      const mode = ev.target.closest('[data-mode]');
      if (preset && !locked) { range.value = preset.dataset.preset; clearTimeout(timer); void prepare(); }
      if (mode) {
        const reels = mode.dataset.mode === 'reels';
        host.querySelectorAll('[data-mode]').forEach(b => b.classList.toggle('active', b === mode));
        el('stage').classList.toggle('reels-sim', reels);
        el('reel').hidden = !reels;
        syncCaption();
      }
      if (!locked && ev.target.closest('[data-remove]')) clear();
    });
    for (const name of ['dragenter', 'dragover', 'dragleave', 'drop']) {
      host.addEventListener(name, ev => {
        ev.preventDefault();
        el('drop').classList.toggle('over', !locked && (name === 'dragenter' || name === 'dragover'));
        if (name === 'drop' && !locked) void choose(ev.dataTransfer?.files?.[0]);
      });
    }
    const showStatus = () => {
      input.disabled = locked || !config.open;
      el('drop').classList.toggle('closed', !config.open);
      el('drop-title').textContent = config.open ? 'Add a photo' : 'Photos open soon';
      el('drop-sub').textContent = config.open ? 'Choose from your device or drop it here' : 'Tap to check again';
    };
    const setLocked = next => {
      locked = Boolean(next);
      input.disabled = locked || !config.open;
      range.disabled = locked;
      host.querySelectorAll('[data-preset], [data-remove]').forEach(b => { b.disabled = locked; });
      const changeLbl = el('change');
      if (changeLbl) {
        changeLbl.setAttribute('aria-disabled', String(locked));
        changeLbl.style.pointerEvents = locked ? 'none' : '';
        changeLbl.style.opacity = locked ? '0.5' : '';
      }
    };
    let checking = false;
    el('drop').addEventListener('click', async () => {
      if (locked || !input.disabled || checking) return;
      checking = true;
      try {
        await loadConfig(true);
        if (!host.isConnected) return;
        showStatus();
        V2.toast(config.open ? 'Photos are open now. Tap again to choose one.' : 'Photo publishing is not open yet. Please try again later.', !config.open);
      } finally {
        checking = false;
      }
    });
    showStatus();
    void loadConfig().then(() => { if (host.isConnected) showStatus(); });
    return {
      pick: () => { if (!locked) input.click(); }, clear, syncCaption, setLocked,
      selected: () => Boolean(source), photo: () => photo, cost: () => (photo ? photoCost(photo.bytes.length) : 0)
    };
  }

  /* ── Publish and report ── */
  function showRejection(message, data) {
    V2.openModal('Photo not published', `
      <div class="v2-stack" style="gap:12px;">
        <p style="margin:0;line-height:1.5;">${V2.esc(message)}</p>
        <div class="v2-list-item wrap"><span class="v2-page-sub">Charged</span><strong>${data.fee_returned ? '0.00' : V2.esc(Number(data.fee_bct || 0).toFixed(2))} BCT</strong></div>
        <div class="v2-list-item wrap"><span class="v2-page-sub">Free refusals left</span><strong>${V2.esc(data.free_left)}</strong></div>
      </div>
    `);
  }

  function assertConsistentContext(wallet, base, action) {
    if (V2.state.wallet?.address !== wallet.address) {
      throw new Error(`Active wallet changed while ${action}. Please try again.`);
    }
    if (apiBase() !== base) {
      throw new Error(`RPC node changed while ${action}. Please try again.`);
    }
  }

  function applyBlurToDom(pid, data) {
    const pidStr = String(pid || '');
    const mediaIdFromData = String(data?.photo_id || data?.media_id || '');
    document.querySelectorAll('[data-chain-photo]').forEach(img => {
      const imgMediaId = img.dataset.chainPhoto || '';
      const imgPostId = img.dataset.postId || '';
      const matchesPost = pidStr && (imgPostId === pidStr || img.closest?.(`[data-open-post="${pidStr.replace(/"/g, '\\"')}"]`));
      const matchesMedia = mediaIdFromData && imgMediaId === mediaIdFromData;
      if (!matchesPost && !matchesMedia) return;
      const revealKey = imgMediaId || mediaIdFromData;
      if (revealKey) revealed.delete(revealKey);
      img.classList.add('v2-ph-blur');
      const parent = img.parentElement;
      if (parent && !parent.querySelector('[data-reveal-photo]')) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'v2-ph-reveal';
        btn.dataset.revealPhoto = revealKey;
        btn.innerHTML = '<span class="material-symbols-outlined">visibility_off</span><strong>Reported by users</strong><span>Show anyway</span>';
        img.insertAdjacentElement('afterend', btn);
      }
    });
  }

  async function publish(photo, content, bnsName = '') {
    const wallet = V2.state.wallet;
    if (!wallet?.address) throw new Error('Connect a wallet to publish a photo.');
    const base = apiBase();
    await loadConfig(true);
    assertConsistentContext(wallet, base, 'publishing');
    await V2.requireLiveChain();
    assertConsistentContext(wallet, base, 'publishing');
    const author = V2.normalizeAddr(wallet.address);
    const cleanBns = String(bnsName || '').trim().toLowerCase();
    const text = String(content || '').replace(/\r\n/g, '\n').trim();
    const media = `${sha256(photo.bytes)}:${photo.bytes.length}:${photo.codec}:${photo.w}x${photo.h}`;
    const payload = `SPACE_PHOTO:${config.network}:${author}:${media}:${photoCost(photo.bytes.length).toFixed(8)}:${sha256(utf8(cleanBns + '\n' + text))}`;
    const auth = await V2.signAction(payload, true);
    assertConsistentContext(wallet, base, 'publishing');
    V2.toast('Checking your photo…');
    const form = new FormData();
    form.append('photo', new Blob([photo.bytes], { type: 'image/' + photo.codec }), 'photo.' + photo.codec);
    form.append('author', author);
    form.append('content', text);
    form.append('bns_name', cleanBns);
    Object.entries(auth).forEach(([key, value]) => form.append(key, String(value)));
    let response, body;
    const ctrl = new AbortController();
    const tId = setTimeout(() => ctrl.abort(), 60000);
    try {
      response = await fetch(base + '/api/v1/photos', { method: 'POST', body: form, signal: ctrl.signal });
      body = await response.json();
    } catch (_) {
      throw new Error('Connection lost or timed out. Check your posts before trying again.');
    } finally {
      clearTimeout(tId);
    }
    V2.clearCache?.();
    if (response.ok && body.success) {
      void V2.refreshBalance(true);
      return body.data;
    }
    const error = new Error(body.message || 'The photo was not published.');
    if (body.data?.code === 'photo_rejected') {
      showRejection(body.message, body.data);
      void V2.refreshBalance(true);
      error.shown = true;
    }
    throw error;
  }

  async function report(pid) {
    const wallet = V2.state.wallet;
    if (!wallet?.address) return V2.toast('Connect a wallet to report a photo.', true);
    const base = apiBase();
    try {
      await loadConfig(true);
      assertConsistentContext(wallet, base, 'reporting');
      const agreed = await V2.review('Report photo', [
        ['Report fee', config.report_fee_bct.toFixed(2) + ' BCT'],
        ['What happens', `Reports from ${config.reports_to_blur} wallets blur the photo. It is not deleted.`]
      ], 'Sign & report');
      if (!agreed) return;
      assertConsistentContext(wallet, base, 'reporting');
      const reporter = V2.normalizeAddr(wallet.address);
      const auth = await V2.signAction(`PHOTO_REPORT:${config.network}:${reporter}:${pid}`, true);
      assertConsistentContext(wallet, base, 'reporting');
      const res = await V2.apiPost(`/api/v1/photos/${encodeURIComponent(pid)}/report`, { reporter, ...auth });
      void V2.refreshBalance(true);
      const data = res?.data || res || {};
      if (data.blurred === true || (Number.isFinite(Number(data.reports_count)) && Number(data.reports_count) >= config.reports_to_blur)) {
        applyBlurToDom(pid, data);
      }
      V2.toast(res.message || 'Report received. Thank you.');
    } catch (err) {
      V2.toast(err.message || 'The report could not be sent.', true);
    }
  }

  /* ── Composer: photo first, then text. Opened by the Post buttons in Space. ── */
  const TEXT_FEE = 0.1;
  V2.mountComposer = function mountComposer(host, { onPublished = () => {} } = {}) {
    const wallet = V2.state.wallet;
    if (!wallet) {
      host.innerHTML = '<div class="v2-empty"><span class="material-symbols-outlined">account_balance_wallet</span><div class="v2-empty-title">Connect a wallet</div><div class="v2-empty-desc">You need a wallet to sign and publish.</div></div>';
      return { clear() {} };
    }
    host.innerHTML = `
      <form class="v2-stack v2-cmp" style="gap:12px;">
        <div data-studio></div>
        <textarea class="v2-composer-textarea" data-text maxlength="560" rows="3" aria-label="Text" placeholder="Write a caption or a post…"></textarea>
        <div class="v2-row between" style="gap:8px;">
          <div class="v2-row wrap" style="gap:6px;">
            <button type="button" class="v2-tag-chip" data-add="#LockTrace">#LockTrace</button>
            <button type="button" class="v2-tag-chip" data-add="$BCT">$BCT</button>
          </div>
          <small class="mono" data-count>0 / 280</small>
        </div>
        <button type="submit" class="v2-btn v2-btn-primary v2-cmp-send" data-send></button>
      </form>
    `;
    const el = key => host.querySelector('[data-' + key + ']');
    const text = el('text');
    let busy = false;
    const refresh = () => {
      const hasPhoto = studio.selected();
      const length = Array.from(text.value.trim()).length;
      el('count').textContent = length + ' / 280';
      el('count').classList.toggle('over', length > 280);
      el('send').textContent = busy ? 'Publishing…'
        : hasPhoto ? (studio.photo() ? 'Sign & publish · ' + studio.cost().toFixed(2) + ' BCT' : 'Preparing…')
          : 'Sign & publish · ' + TEXT_FEE.toFixed(2) + ' BCT';
      el('send').disabled = busy || length > 280 || (hasPhoto ? !studio.photo() : length < 3);
    };
    const studio = mountStudio(el('studio'), { onChange: () => refresh(), caption: () => text.value.trim() });
    text.addEventListener('input', () => { refresh(); studio.syncCaption(); });
    host.querySelectorAll('[data-add]').forEach(b => b.addEventListener('click', () => {
      if (!text.value.includes(b.dataset.add)) text.value = (text.value.trimEnd() + ' ' + b.dataset.add).trimStart();
      text.dispatchEvent(new Event('input'));
      text.focus();
    }));
    host.querySelector('form').addEventListener('submit', async ev => {
      ev.preventDefault();
      if (busy || el('send').disabled) return;
      const activeWallet = V2.state.wallet;
      if (!activeWallet?.address) {
        V2.toast('Connect a wallet first.', true);
        return;
      }
      const content = text.value.trim();
      busy = true;
      studio.setLocked(true);
      refresh();
      try {
        if (studio.selected()) {
          await publish(studio.photo(), content, activeWallet.primary_bns || '');
          V2.toast('Your photo is waiting for the next block.');
        } else {
          const auth = await V2.signAction(`SPACE_POST:${activeWallet.address}:${content}`, true);
          await V2.apiPost('/api/v1/space/post', { author: activeWallet.address, content, ...auth });
          void V2.refreshBalance(true);
          V2.toast('Published to Space!');
        }
        text.value = '';
        studio.clear();
        busy = false;
        studio.setLocked(false);
        onPublished();
      } catch (err) {
        if (!err.shown) V2.toast(err.message || 'Publishing failed.', true);
      } finally {
        busy = false;
        studio.setLocked(false);
        if (host.isConnected && el('send')) refresh();
      }
    });
    refresh();
    void loadConfig().then(() => { if (el('send')) refresh(); });
    return { clear: () => studio.clear() };
  };

  /* ── Photos in the feed ── */
  const revealed = new Set();
  /** `<img>` plus the cover of a blurred photo. */
  function imageHtml(p) {
    const m = p.media;
    const pid = p.id || p.post_id || '';
    const covered = p.blurred && !revealed.has(m.id);
    const why = p.reports_count >= config.reports_to_blur ? 'Reported by users' : 'Sensitive photo';
    return `<img class="${covered ? 'v2-ph-blur' : ''}" src="${V2.esc(photoUrl(m.id))}" width="${Number(m.w)}" height="${Number(m.h)}" loading="lazy" decoding="async" alt="${V2.esc(p.content || 'Photo')}" data-chain-photo="${V2.esc(m.id)}" data-post-id="${V2.esc(pid)}">` +
      (covered ? `<button type="button" class="v2-ph-reveal" data-reveal-photo="${V2.esc(m.id)}"><span class="material-symbols-outlined">visibility_off</span><strong>${why}</strong><span>Show anyway</span></button>` : '');
  }
  const reportButton = (pid, cls = 'v2-icon-btn xs') => {
    const fee = V2.esc(Number(config.report_fee_bct).toFixed(2));
    return `<button type="button" class="${cls}" data-report-photo="${V2.esc(pid)}" aria-label="Report photo (${fee} BCT)" title="Report photo · ${fee} BCT"><span class="material-symbols-outlined" style="font-size:16px;">flag</span></button>`;
  };

  document.addEventListener('click', ev => {
    const reveal = ev.target.closest?.('[data-reveal-photo]');
    if (reveal) {
      ev.stopPropagation();
      revealed.add(reveal.dataset.revealPhoto);
      reveal.parentElement?.querySelector('.v2-ph-blur')?.classList.remove('v2-ph-blur');
      reveal.remove();
      return;
    }
    const flag = ev.target.closest?.('[data-report-photo]');
    if (!flag || flag.disabled) return;
    ev.stopPropagation();
    flag.disabled = true;
    report(flag.dataset.reportPhoto).finally(() => { flag.disabled = false; });
  }, true);
  document.addEventListener('error', ev => {
    const img = ev.target;
    if (!img?.matches?.('[data-chain-photo]')) return;
    const note = document.createElement('div');
    note.className = 'v2-ph-missing';
    note.textContent = 'This photo is not available on this node.';
    img.parentElement?.querySelector('[data-reveal-photo]')?.remove();
    img.replaceWith(note);
  }, true);

  V2.photos = {
    loadConfig, config: () => config, isPhoto, likeFee, commentFee, royaltyPercent, photoCost, kb,
    imageHtml, reportButton, mountStudio, publish
  };
})(window);
