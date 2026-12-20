/* LockTrace UI v2 — On-Chain Binary Photo Protocol (BETA Sandbox)
 * Strictly CSP-safe (zero inline handlers), zero Base64 wire payloads,
 * zero blockchain writes (reads/writes isolated /api/v1/media-beta/* store). */
(function (global) {
  'use strict';

  const V2 = global.LTv2;
  if (!V2) return;
  const P = (V2.pages = V2.pages || {});

  const MAX_SOURCE_BYTES = 5 * 1024 * 1024; // 5 MB input cap
  const MAX_LONG_EDGE = 1440;
  const MIN_SHORT_EDGE = 320;
  const Q_MAX = 90;
  const Q_MIN = 58;
  const MAX_INFLATED_BYTES = 6 * 1024 * 1024; // 6 MB Zip-Bomb guard

  const CODEC_AVIF = 0x01;
  const CODEC_WEBP = 0x02;
  const CODEC_JPEG = 0x03;
  const DEFLATE_FLAG = 0x80;

  const CODEC_INFO = {
    [CODEC_AVIF]: { id: CODEC_AVIF, name: 'avif', mime: 'image/avif', label: 'AVIF' },
    [CODEC_WEBP]: { id: CODEC_WEBP, name: 'webp', mime: 'image/webp', label: 'WebP' },
    [CODEC_JPEG]: { id: CODEC_JPEG, name: 'jpeg', mime: 'image/jpeg', label: 'JPEG' },
  };

  /* ── 1. Magic-Byte Detection & Lossless JPEG Header Stripping ── */
  function detectCodecMagic(u8) {
    if (!u8 || u8.length < 16) return 0;
    if (u8[0] === 0xff && u8[1] === 0xd8 && u8[2] === 0xff && u8[3] >= 0xc0) return CODEC_JPEG;
    if (
      u8[0] === 0x52 && u8[1] === 0x49 && u8[2] === 0x46 && u8[3] === 0x46 &&
      u8[8] === 0x57 && u8[9] === 0x45 && u8[10] === 0x42 && u8[11] === 0x50 &&
      u8[12] === 0x56 && u8[13] === 0x50 && u8[14] === 0x38
    ) {
      return CODEC_WEBP;
    }
    if (u8[4] === 0x66 && u8[5] === 0x74 && u8[6] === 0x79 && u8[7] === 0x70) {
      const m = String.fromCharCode(u8[8], u8[9], u8[10], u8[11]);
      if (m === 'avif' || m === 'avis') return CODEC_AVIF;
      const boxSize = (((u8[0] << 24) | (u8[1] << 16) | (u8[2] << 8) | u8[3]) >>> 0);
      if (boxSize >= 16 && boxSize <= 128) {
        const end = Math.min(u8.length, boxSize, 64);
        for (let i = 16; i + 4 <= end; i += 4) {
          const b = String.fromCharCode(u8[i], u8[i + 1], u8[i + 2], u8[i + 3]);
          if (b === 'avif' || b === 'avis') return CODEC_AVIF;
        }
      }
    }
    return 0;
  }

  /**
   * Losslessly strips APP0 (JFIF), APP1 (Exif), APP2 (ICC), and COM segments
   * from a JPEG byte stream so it starts directly at FF D8 FF DB / image tables.
   */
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
    return detectCodecMagic(out) === CODEC_JPEG ? out : u8;
  }

  /* ── 2. Optional Deflate-Raw (Browser CompressionStream) ── */
  async function tryDeflateRaw(u8) {
    if (typeof CompressionStream !== 'function') return null;
    try {
      const cs = new CompressionStream('deflate-raw');
      const writer = cs.writable.getWriter();
      writer.write(u8).catch(() => {});
      writer.close().catch(() => {});
      const buf = await new Response(cs.readable).arrayBuffer();
      return new Uint8Array(buf);
    } catch (_) {
      return null;
    }
  }

  async function inflateRawBoundedClient(u8, maxBytes = MAX_INFLATED_BYTES) {
    if (typeof DecompressionStream !== 'function') {
      throw new Error('This browser does not support DecompressionStream(deflate-raw).');
    }
    const ds = new DecompressionStream('deflate-raw');
    const writer = ds.writable.getWriter();
    writer.write(u8).catch(() => {});
    writer.close().catch(() => {});

    const reader = ds.readable.getReader();
    const parts = [];
    let total = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if (value) {
          total += value.byteLength;
          if (total > maxBytes) {
            try { await reader.cancel(); } catch (_) {}
            throw new Error('Zip-Bomb guard triggered while decoding payload.');
          }
          parts.push(value);
        }
      }
    } finally {
      try { reader.releaseLock(); } catch (_) {}
    }
    const out = new Uint8Array(total);
    let pos = 0;
    for (const p of parts) {
      out.set(p, pos);
      pos += p.byteLength;
    }
    return out;
  }

  /* ── 3. Canvas Encoding & Magic-Byte Verified Codec Picker ── */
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

  let _cachedBestCodec = null;
  async function pickRealLossyCodec() {
    if (_cachedBestCodec) return _cachedBestCodec;
    const probe = document.createElement('canvas');
    probe.width = 16;
    probe.height = 16;
    const ctx = probe.getContext('2d');
    if (ctx) {
      ctx.fillStyle = '#3b82f6';
      ctx.fillRect(0, 0, 16, 16);
      ctx.fillStyle = '#f59e0b';
      ctx.fillRect(4, 4, 8, 8);
    }
    for (const codecId of [CODEC_AVIF, CODEC_WEBP, CODEC_JPEG]) {
      const info = CODEC_INFO[codecId];
      const bytes = await canvasToBytes(probe, info.mime, 0.8);
      if (bytes && detectCodecMagic(bytes) === codecId) {
        _cachedBestCodec = info;
        return info;
      }
    }
    _cachedBestCodec = CODEC_INFO[CODEC_JPEG];
    return _cachedBestCodec;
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

  /**
   * Full Client Compression Pipeline (Spec §2 & §3):
   *  1. 5 MB source cap
   *  2. EXIF orientation baked into pixels + all EXIF/GPS stripped
   *  3. RGBA -> RGB alpha flatten on white canvas
   *  4. Magic-byte verified codec (AVIF -> WebP -> JPEG)
   *  5. Long edge capped at 1440 px
   *  6. Quality-Floored Binary Search [Q_min=58 .. Q_max=90], 15% downscale down to 320 px
   *  7. Lossless JPEG APP0/APP1/APP2/COM stripping
   *  8. Optional Deflate-Raw only if strictly smaller
   *  9. 1-Byte Ultra-Minimal Binary Envelope (Uint8Array, zero Base64)
   */
  async function compressPhotoToEnvelope(file, targetBudgetBytes) {
    if (!file) throw new Error('No photo selected.');
    if (file.size > MAX_SOURCE_BYTES) {
      throw new Error(`Photo exceeds 5 MB upload limit (${(file.size / (1024 * 1024)).toFixed(2)} MB).`);
    }
    const rawBudget = Math.max(1024, targetBudgetBytes - 1); // reserve 1 byte for envelope header
    const codec = await pickRealLossyCodec();
    const source = await loadOrientedBitmap(file);

    const srcW = source.width || source.naturalWidth || 1;
    const srcH = source.height || source.naturalHeight || 1;

    // Step 5: Cap long edge at 1440 px while preserving aspect ratio
    let curW = srcW;
    let curH = srcH;
    const longEdge = Math.max(curW, curH);
    if (longEdge > MAX_LONG_EDGE) {
      const ratio = MAX_LONG_EDGE / longEdge;
      curW = Math.max(1, Math.round(curW * ratio));
      curH = Math.max(1, Math.round(curH * ratio));
    }

    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', { alpha: false });

    function drawScaled(w, h) {
      canvas.width = w;
      canvas.height = h;
      ctx.fillStyle = '#ffffff'; // Step 3: RGBA -> RGB flatten
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(source, 0, 0, w, h);
    }

    async function encodeAt(qInt) {
      let bytes = await canvasToBytes(canvas, codec.mime, qInt / 100);
      if (!bytes || detectCodecMagic(bytes) !== codec.id) {
        // Silent PNG fallback caught via magic-byte check -> force JPEG
        bytes = await canvasToBytes(canvas, 'image/jpeg', qInt / 100);
        if (!bytes || detectCodecMagic(bytes) !== CODEC_JPEG) {
          throw new Error('Browser encoder failed magic-byte verification.');
        }
        return { bytes: stripJpegMetadata(bytes), codec: CODEC_INFO[CODEC_JPEG] };
      }
      if (codec.id === CODEC_JPEG) {
        bytes = stripJpegMetadata(bytes);
      }
      return { bytes, codec };
    }

    let best = null;
    let iterations = 0;

    try {
      // Step 6: Quality-Floored Binary Search + 15% downscale loop
      while (true) {
        drawScaled(curW, curH);

        // Try Q_max (90) first: single-step finish if it fits
        iterations++;
        const atMax = await encodeAt(Q_MAX);
        if (atMax.bytes.length <= rawBudget) {
          best = { ...atMax, width: curW, height: curH, quality: Q_MAX };
          break;
        }

        // Try Q_min (58)
        iterations++;
        const atMin = await encodeAt(Q_MIN);
        if (atMin.bytes.length <= rawBudget) {
          // Binary search [Q_min + 1, Q_max - 1] for highest quality that fits
          let lo = Q_MIN + 1;
          let hi = Q_MAX - 1;
          best = { ...atMin, width: curW, height: curH, quality: Q_MIN };
          while (lo <= hi) {
            const mid = (lo + hi) >> 1;
            iterations++;
            const cand = await encodeAt(mid);
            if (cand.bytes.length <= rawBudget) {
              best = { ...cand, width: curW, height: curH, quality: mid };
              lo = mid + 1;
            } else {
              hi = mid - 1;
            }
          }
          break;
        }

        // Even Q_min exceeds budget -> downscale 15% (clamping once to exact 320px short-edge floor)
        const curShort = Math.min(curW, curH);
        let nextW = Math.max(1, Math.round(curW * 0.85));
        let nextH = Math.max(1, Math.round(curH * 0.85));
        if (curShort > MIN_SHORT_EDGE && Math.min(nextW, nextH) < MIN_SHORT_EDGE) {
          const clampScale = MIN_SHORT_EDGE / curShort;
          nextW = Math.max(1, Math.round(curW * clampScale));
          nextH = Math.max(1, Math.round(curH * clampScale));
          curW = nextW;
          curH = nextH;
          continue;
        }
        if (Math.min(nextW, nextH) < MIN_SHORT_EDGE) {
          // Last-resort lowest-quality check at minimum allowed dimensions [35 .. Q_min - 1]
          let lo = 35;
          let hi = Q_MIN - 1;
          let smallestCand = atMin;
          let smallestQ = Q_MIN;
          while (lo <= hi) {
            const mid = (lo + hi) >> 1;
            iterations++;
            const cand = await encodeAt(mid);
            if (cand.bytes.length < smallestCand.bytes.length) {
              smallestCand = cand;
              smallestQ = mid;
            }
            if (cand.bytes.length <= rawBudget) {
              best = { ...cand, width: curW, height: curH, quality: mid };
              lo = mid + 1;
            } else {
              hi = mid - 1;
            }
          }
          if (!best) {
            best = { ...smallestCand, width: curW, height: curH, quality: smallestQ };
          }
          break;
        }
        curW = nextW;
        curH = nextH;
      }
    } finally {
      if (source && typeof source.close === 'function') {
        try { source.close(); } catch (_) {}
      }
    }

    // Step 8: Optional Deflate-Raw only if strictly smaller
    let payloadBody = best.bytes;
    let deflateUsed = false;
    const deflated = await tryDeflateRaw(best.bytes);
    if (deflated && deflated.length < best.bytes.length) {
      payloadBody = deflated;
      deflateUsed = true;
    }

    // Step 9: Build 1-Byte Ultra-Minimal Binary Envelope
    const headerByte = best.codec.id | (deflateUsed ? DEFLATE_FLAG : 0x00);
    const envelope = new Uint8Array(1 + payloadBody.length);
    envelope[0] = headerByte;
    envelope.set(payloadBody, 1);

    if (envelope.length > targetBudgetBytes) {
      throw new Error(`Could not compress photo below ${(targetBudgetBytes / 1024).toFixed(0)} KB budget (${(envelope.length / 1024).toFixed(1)} KB). Try a higher tier.`);
    }

    // Compute MediaID (first 16 bytes of SHA-256 of envelope) for 20-byte chunk preview
    let mediaIdHex = '';
    if (window.crypto && window.crypto.subtle) {
      const digest = await window.crypto.subtle.digest('SHA-256', envelope);
      mediaIdHex = bytesToHex(new Uint8Array(digest).subarray(0, 16));
    }

    return {
      envelope,
      previewBytes: best.bytes,
      headerByte,
      headerByteHex: '0x' + headerByte.toString(16).padStart(2, '0'),
      codec: best.codec,
      deflateUsed,
      rawBytes: best.bytes.length,
      envelopeBytes: envelope.length,
      originalBytes: file.size,
      width: best.width,
      height: best.height,
      quality: best.quality,
      iterations,
      mediaIdHex,
      headerHex: bytesToHex(envelope.subarray(0, 48)),
      rawMagicHex: bytesToHex(best.bytes.subarray(0, 16)),
      chunkCount32k: Math.max(1, Math.ceil(envelope.length / (32 * 1024 - 20))),
    };
  }

  /* ── 4. Deterministic Receiver Decoder (Spec §6) ── */
  async function decodeEnvelopeToObjectUrl(envelopeU8) {
    if (!envelopeU8 || envelopeU8.length < 12) {
      throw new Error('Invalid binary envelope.');
    }
    const b0 = envelopeU8[0];
    let deflate = false;
    let codecId = 0;
    let body = null;

    if (b0 === 0x01 || b0 === 0x02 || b0 === 0x03 || b0 === 0x81 || b0 === 0x82 || b0 === 0x83) {
      deflate = Boolean(b0 & DEFLATE_FLAG);
      codecId = b0 & 0x7f;
      body = envelopeU8.subarray(1);
    } else {
      codecId = detectCodecMagic(envelopeU8);
      if (!codecId) throw new Error('Unrecognized binary envelope header.');
      body = envelopeU8;
    }

    const rawBytes = deflate ? await inflateRawBoundedClient(body, MAX_INFLATED_BYTES) : body;
    const actualCodec = detectCodecMagic(rawBytes);
    if (!actualCodec || actualCodec !== codecId) {
      throw new Error('Magic-byte verification failed during decode.');
    }
    const mime = CODEC_INFO[actualCodec].mime;
    const blob = new Blob([rawBytes], { type: mime });
    return {
      url: URL.createObjectURL(blob),
      mime,
      codec: CODEC_INFO[actualCodec].label,
      deflate,
      rawBytes: rawBytes.length,
    };
  }

  function bytesToHex(u8) {
    return Array.from(u8, (b) => b.toString(16).padStart(2, '0')).join('');
  }

  function formatHexSpaced(hexStr) {
    const clean = String(hexStr || '').toUpperCase();
    return clean.replace(/(.{2})/g, '$1 ').trim();
  }

  function fmtBytes(n) {
    const v = Number(n || 0);
    if (v >= 1024 * 1024) return (v / (1024 * 1024)).toFixed(2) + ' MB';
    if (v >= 1024) return (v / 1024).toFixed(1) + ' KB';
    return v + ' B';
  }

  function buildBlockImpactSvg(photoBytes, textBytes, blockCapBytes) {
    const cap = Math.max(1024, blockCapBytes || 1024 * 1024);
    const mediaLaneCap = Math.min(cap * 0.55, 3 * 120 * 1024);
    const normalLaneBytes = Math.min(cap - mediaLaneCap, Math.max(16384, textBytes * 20));
    const pW = Math.max(3, Math.min(100, (photoBytes / cap) * 100));
    const tW = Math.max(1, Math.min(100 - pW, (textBytes / cap) * 100));
    const nW = Math.max(4, Math.min(100 - pW - tW, (normalLaneBytes / cap) * 100));
    const freeW = Math.max(0, 100 - pW - tW - nW);

    return `
      <svg class="v2-pb-svg" viewBox="0 0 420 96" role="img" aria-label="Single block capacity impact chart">
        <text x="0" y="14" class="v2-pb-svg-lbl">Single 1 MB Block Dual-Lane Budget</text>
        <text x="420" y="14" text-anchor="end" class="v2-pb-svg-val">${V2.esc(((photoBytes / cap) * 100).toFixed(1))}% photo share</text>
        <rect x="0" y="24" width="420" height="24" rx="6" class="v2-pb-bar-bg"></rect>
        <rect x="0" y="24" width="${(nW * 4.2).toFixed(1)}" height="24" rx="4" class="v2-pb-bar-normal"></rect>
        <rect x="${(nW * 4.2).toFixed(1)}" y="24" width="${(tW * 4.2).toFixed(1)}" height="24" class="v2-pb-bar-text"></rect>
        <rect x="${((nW + tW) * 4.2).toFixed(1)}" y="24" width="${(pW * 4.2).toFixed(1)}" height="24" class="v2-pb-bar-photo"></rect>
        <rect x="0" y="62" width="10" height="10" rx="2" class="v2-pb-bar-normal"></rect>
        <text x="15" y="71" class="v2-pb-svg-sub">Normal Tx Lane (Isolated)</text>
        <rect x="160" y="62" width="10" height="10" rx="2" class="v2-pb-bar-text"></rect>
        <text x="175" y="71" class="v2-pb-svg-sub">Post Text+Tags (${V2.esc(fmtBytes(textBytes))})</text>
        <rect x="305" y="62" width="10" height="10" rx="2" class="v2-pb-bar-photo"></rect>
        <text x="320" y="71" class="v2-pb-svg-sub">Photo (${V2.esc(fmtBytes(photoBytes))})</text>
        <text x="0" y="90" class="v2-pb-svg-sub">Remaining free block headroom: ${V2.esc(freeW.toFixed(1))}% · Normal transfers &amp; text posts are never displaced.</text>
      </svg>
    `;
  }

  function buildTenYearProjectionSvg(proj, selectedTierId) {
    const p = proj || {
      text_only_moderate_gb: 3600,
      daily_1000_tier_60_gb: 219,
      daily_1000_tier_120_gb: 438,
      daily_1000_tier_256_gb: 934,
    };
    const rows = [
      { id: 'text', label: 'Text-only Chain (10y)', gb: p.text_only_moderate_gb, cls: 'v2-pb-bar-normal' },
      { id: 'tier_60', label: '+ 1,000/day @ 60 KB', gb: p.daily_1000_tier_60_gb, cls: selectedTierId === 'tier_60' ? 'v2-pb-bar-photo' : 'v2-pb-bar-muted' },
      { id: 'tier_120', label: '+ 1,000/day @ 120 KB', gb: p.daily_1000_tier_120_gb, cls: selectedTierId === 'tier_120' ? 'v2-pb-bar-photo' : 'v2-pb-bar-muted' },
      { id: 'tier_256', label: '+ 1,000/day @ 256 KB', gb: p.daily_1000_tier_256_gb, cls: selectedTierId === 'tier_256' ? 'v2-pb-bar-photo' : 'v2-pb-bar-muted' },
    ];
    const maxGb = Math.max(1000, ...rows.map((r) => r.gb));
    const bars = rows.map((r, i) => {
      const y = 22 + i * 28;
      const w = Math.max(8, (r.gb / maxGb) * 230);
      const valText = r.gb >= 1000 ? (r.gb / 1000).toFixed(2) + ' TB' : r.gb.toFixed(0) + ' GB';
      return `
        <text x="0" y="${y + 12}" class="v2-pb-svg-sub">${V2.esc(r.label)}</text>
        <rect x="138" y="${y}" width="230" height="16" rx="4" class="v2-pb-bar-bg"></rect>
        <rect x="138" y="${y}" width="${w.toFixed(1)}" height="16" rx="4" class="${r.cls}"></rect>
        <text x="420" y="${y + 12}" text-anchor="end" class="v2-pb-svg-val">${V2.esc(valText)}</text>
      `;
    }).join('');
    return `
      <svg class="v2-pb-svg" viewBox="0 0 420 136" role="img" aria-label="10-year blockchain storage projection">
        <text x="0" y="12" class="v2-pb-svg-lbl">10-Year Storage Impact (1,000 Photos/Day Global Cap)</text>
        ${bars}
      </svg>
    `;
  }

  /* ── 5. Main UI v2 Page: LTv2.pages['photo-beta'] ── */
  const apiBase = () => (typeof V2.getApiBase === 'function' ? V2.getApiBase() : '');
  const MEDIA_ID_RE = /^[0-9a-f]{32}$/;

  P['photo-beta'] = async function renderPhotoBeta(container) {
    container.className = 'v2-container narrow';

    let disposed = false;
    let compressSeq = 0;
    let feedSeq = 0;
    let feedAbort = null;
    let configData = null;
    let selectedTierId = 'tier_120';
    let lastCompressed = null;
    let previewUrl = '';
    const feedObjectUrls = new Set();
    const selectedTags = ['#LockTrace'];

    function revokePreviewUrl() {
      if (previewUrl) {
        try { URL.revokeObjectURL(previewUrl); } catch (_) {}
        previewUrl = '';
      }
    }
    function revokeFeedUrls() {
      for (const u of feedObjectUrls) {
        try { URL.revokeObjectURL(u); } catch (_) {}
      }
      feedObjectUrls.clear();
    }

    V2.cleanupPage = function cleanupPhotoBetaPage() {
      disposed = true;
      if (feedAbort) {
        try { feedAbort.abort(); } catch (_) {}
        feedAbort = null;
      }
      revokePreviewUrl();
      revokeFeedUrls();
    };

    container.innerHTML = `
      <div class="v2-page-head">
        <div>
          <div class="v2-row" style="gap:8px;align-items:center;">
            <h1 class="v2-page-title">Photo Share</h1>
            <span class="v2-pb-beta-badge">BETA TEST</span>
          </div>
          <p class="v2-page-sub">Off-chain VPS sandbox · Binary 1-byte envelope · Zero blockchain writes</p>
        </div>
        <button type="button" class="v2-btn v2-btn-secondary sm" data-nav="space">
          <span class="material-symbols-outlined" style="font-size:17px;">arrow_back</span>
          <span>Space</span>
        </button>
      </div>

      <div class="v2-card compact v2-pb-notice" role="status">
        <div class="v2-row" style="gap:10px;align-items:flex-start;">
          <span class="material-symbols-outlined" style="color:var(--v2-warning);font-size:20px;flex-shrink:0;">science</span>
          <div style="font-size:12.5px;line-height:1.45;">
            <strong>BETA TEST SANDBOX — NOT WRITTEN TO BLOCKCHAIN:</strong>
            Photos uploaded here are stored in an isolated VPS test database (<code>media_beta.db</code>) separately from on-chain Space posts. No BCT is deducted; tier fees (25 / 150 / 1,000 BCT) are simulated to measure compression, on-chain binary impact, and multi-user decoding.
          </div>
        </div>
      </div>

      <!-- 1. Composer + Tier Selector -->
      <form class="v2-card v2-stack" id="v2-pb-form" style="gap:12px;">
        <div class="v2-row between">
          <div class="v2-card-title">1. Compress &amp; Publish Photo (BETA)</div>
          <span class="mono" id="v2-pb-quota-pill" style="font-size:11.5px;color:var(--v2-text-muted);">Loading quota…</span>
        </div>

        <div class="v2-pb-tiers" id="v2-pb-tiers" role="radiogroup" aria-label="Photo Size Tier"></div>

        <label class="v2-pb-dropzone" for="v2-pb-file" id="v2-pb-dropzone">
          <input type="file" id="v2-pb-file" accept="image/*" hidden>
          <span class="material-symbols-outlined" style="font-size:28px;color:var(--v2-primary);">add_a_photo</span>
          <div style="font-weight:600;font-size:14px;">Select Photo or Take with Camera</div>
          <div style="font-size:12px;color:var(--v2-text-muted);">Max 5 MB input · Auto EXIF/GPS strip · Magic-byte AVIF/WebP/JPEG · Zero Base64</div>
        </label>

        <div id="v2-pb-preview-wrap" hidden class="v2-stack" style="gap:10px;">
          <div class="v2-pb-preview-frame">
            <span class="v2-pb-beta-overlay">BETA TEST · DECODED BINARY</span>
            <img id="v2-pb-preview-img" alt="Compressed binary preview">
          </div>
          <div class="v2-pb-stat-grid" id="v2-pb-compress-stats"></div>
        </div>

        <textarea class="v2-composer-textarea" id="v2-pb-caption" maxlength="280" placeholder="Write a caption for your photo… (simulated with post text + tags)"></textarea>
        <div class="v2-row between" style="gap:8px;flex-wrap:wrap;">
          <div class="v2-row wrap" id="v2-pb-tags-list" style="gap:6px;"></div>
          <span class="mono" id="v2-pb-char" style="font-size:11.5px;color:var(--v2-text-muted);">0 / 280</span>
        </div>
        <div class="v2-row" style="gap:6px;">
          <input class="v2-input mono" id="v2-pb-tag-input" type="text" maxlength="24" placeholder="Add #tag (e.g. Photo)" style="flex:1;padding:7px 10px;">
          <button type="button" class="v2-btn v2-btn-secondary sm" id="v2-pb-tag-add">Add Tag</button>
          <button type="submit" class="v2-btn v2-btn-primary sm" id="v2-pb-submit" disabled>
            <span class="material-symbols-outlined" style="font-size:17px;">cloud_upload</span>
            <span>Publish BETA</span>
          </button>
        </div>
      </form>

      <!-- 2. Blockchain Impact Charts & On-Chain Binary Inspector -->
      <section class="v2-card v2-stack" style="gap:12px;">
        <div class="v2-row between">
          <div class="v2-card-title">2. Blockchain Impact &amp; On-Chain Data Preview</div>
          <span class="v2-pb-beta-badge subtle">LIVE SIMULATOR</span>
        </div>
        <div id="v2-pb-block-chart"></div>
        <div id="v2-pb-tenyear-chart"></div>
        <div id="v2-pb-inspector" class="v2-pb-inspector">
          <div style="font-size:12.5px;color:var(--v2-text-muted);">Select a photo above (or click <strong>Inspect On-Chain Data</strong> on any BETA post below) to inspect its exact 1-byte envelope hex, 20-byte chunk header, and simulated on-chain transaction payload.</div>
        </div>
      </section>

      <!-- 3. Other Users' View (Isolated VPS BETA Feed) -->
      <section class="v2-stack" style="gap:10px;">
        <div class="v2-row between">
          <div>
            <h2 class="v2-card-title" style="font-size:16px;">3. Shared BETA Photo Feed (How Other Users See It)</h2>
            <p style="font-size:12px;color:var(--v2-text-muted);margin:2px 0 0;">Read from isolated VPS sandbox · Decoded locally from raw binary <code>Uint8Array</code></p>
          </div>
          <button type="button" class="v2-btn v2-btn-ghost xs" id="v2-pb-refresh">
            <span class="material-symbols-outlined" style="font-size:16px;">refresh</span>
            <span>Refresh</span>
          </button>
        </div>
        <div class="v2-stack" id="v2-pb-feed">${V2.skeletonRows(2)}</div>
      </section>
    `;

    const tiersEl = container.querySelector('#v2-pb-tiers');
    const quotaPill = container.querySelector('#v2-pb-quota-pill');
    const fileInput = container.querySelector('#v2-pb-file');
    const previewWrap = container.querySelector('#v2-pb-preview-wrap');
    const previewImg = container.querySelector('#v2-pb-preview-img');
    const statsGrid = container.querySelector('#v2-pb-compress-stats');
    const captionEl = container.querySelector('#v2-pb-caption');
    const charEl = container.querySelector('#v2-pb-char');
    const tagsListEl = container.querySelector('#v2-pb-tags-list');
    const tagInputEl = container.querySelector('#v2-pb-tag-input');
    const tagAddBtn = container.querySelector('#v2-pb-tag-add');
    const submitBtn = container.querySelector('#v2-pb-submit');
    const blockChartEl = container.querySelector('#v2-pb-block-chart');
    const tenYearChartEl = container.querySelector('#v2-pb-tenyear-chart');
    const inspectorEl = container.querySelector('#v2-pb-inspector');
    const feedEl = container.querySelector('#v2-pb-feed');
    const refreshBtn = container.querySelector('#v2-pb-refresh');
    const formEl = container.querySelector('#v2-pb-form');

    function currentTier() {
      const list = (configData && configData.tiers) || [
        { id: 'tier_60', label: '60 KB · Compact', max_kb: 60, max_bytes: 61440, demo_fee_bct: 25, effective_demo_fee_bct: 25 },
        { id: 'tier_120', label: '120 KB · Standard', max_kb: 120, max_bytes: 122880, demo_fee_bct: 150, effective_demo_fee_bct: 150 },
        { id: 'tier_256', label: '256 KB · High Detail', max_kb: 256, max_bytes: 262144, demo_fee_bct: 1000, effective_demo_fee_bct: 1000 },
      ];
      return list.find((t) => t.id === selectedTierId) || list[1];
    }

    function renderTags() {
      tagsListEl.innerHTML = selectedTags.map((t, idx) => `
        <button type="button" class="v2-tag-chip" data-remove-tag="${idx}" title="Remove tag">
          <span>${V2.esc(t)}</span>
          <span class="material-symbols-outlined" style="font-size:13px;">close</span>
        </button>
      `).join('');
      tagsListEl.querySelectorAll('[data-remove-tag]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const idx = Number(btn.getAttribute('data-remove-tag'));
          if (idx >= 0) {
            selectedTags.splice(idx, 1);
            renderTags();
            updateChartsAndInspector();
          }
        });
      });
    }

    function renderTiers() {
      const tiers = (configData && configData.tiers) || [];
      tiersEl.innerHTML = tiers.map((t) => {
        const active = t.id === selectedTierId;
        return `
          <button type="button" class="v2-pb-tier-card${active ? ' active' : ''}" data-tier-id="${V2.esc(t.id)}" role="radio" aria-checked="${active ? 'true' : 'false'}">
            <div class="v2-row between">
              <span style="font-weight:700;font-size:14px;">${V2.esc(t.max_kb)} KB</span>
              <span class="mono" style="font-size:12px;font-weight:700;color:var(--v2-primary);">${V2.esc(t.effective_demo_fee_bct)} BCT</span>
            </div>
            <div style="font-size:11px;color:var(--v2-text-muted);text-align:left;margin-top:3px;">Demo tier · ${V2.esc(t.count || 0)} uploaded</div>
          </button>
        `;
      }).join('');
      tiersEl.querySelectorAll('[data-tier-id]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          selectedTierId = btn.getAttribute('data-tier-id') || 'tier_120';
          renderTiers();
          updateChartsAndInspector();
          if (fileInput.files && fileInput.files[0]) {
            await handleFileSelection(fileInput.files[0]);
          }
        });
      });
    }

    function renderInspectorHtml(data) {
      const cap = (data.caption || captionEl.value || '').trim();
      const tags = data.tags || selectedTags;
      const textBytes = 920 + new TextEncoder().encode(cap + ' ' + tags.join(' ')).length;
      const totalBytes = textBytes + (data.envelopeBytes || 0);
      const simTx = {
        tx_type: 'space_post',
        sender: data.author || 'BETA-GUEST',
        fee_demo_bct: data.demoFeeBct || currentTier().effective_demo_fee_bct,
        extra_data: {
          text: cap || '(caption preview)',
          tags,
          media_ref: {
            media_id: data.mediaIdHex || '(computed)',
            envelope_header: data.headerByteHex,
            codec: data.codecName,
            deflate_raw: Boolean(data.deflateUsed),
            envelope_bytes: data.envelopeBytes,
            chunks_32k: data.chunkCount32k,
            storage: 'BINARY_BLOB_LANE (ZERO_BASE64)',
          },
        },
      };
      const firstChunkHdr = data.firstChunkHdrHex || (
        (data.mediaIdHex || '0'.repeat(32)).slice(0, 32) +
        '0000' +
        Number(data.chunkCount32k || 1).toString(16).padStart(4, '0')
      );

      return `
        <div class="v2-pb-stat-grid" style="margin-bottom:10px;">
          <div class="v2-pb-stat"><span>Post Text+Tags</span><strong class="mono">${V2.esc(fmtBytes(textBytes))}</strong></div>
          <div class="v2-pb-stat"><span>Binary Photo</span><strong class="mono">${V2.esc(fmtBytes(data.envelopeBytes))}</strong></div>
          <div class="v2-pb-stat"><span>Total On-Chain</span><strong class="mono">${V2.esc(fmtBytes(totalBytes))}</strong></div>
          <div class="v2-pb-stat"><span>32 KB Chunks</span><strong class="mono">${V2.esc(data.chunkCount32k)} part(s)</strong></div>
        </div>
        <div class="v2-pb-code-block">
          <div class="v2-pb-code-title">1-Byte Ultra-Minimal Envelope Hex (First 48 Bytes · Byte 0 = ${V2.esc(data.headerByteHex)})</div>
          <pre class="mono">${V2.esc(formatHexSpaced(data.headerHex))}</pre>
        </div>
        <div class="v2-pb-code-block">
          <div class="v2-pb-code-title">20-Byte Chunk Header Preview (16B MediaID + 2B Index + 2B Total)</div>
          <pre class="mono">${V2.esc(formatHexSpaced(firstChunkHdr))}</pre>
        </div>
        <div class="v2-pb-code-block">
          <div class="v2-pb-code-title">Simulated On-Chain Transaction JSON (Zero Base64 · Media Held in Binary Lane)</div>
          <pre class="mono">${V2.esc(JSON.stringify(simTx, null, 2))}</pre>
        </div>
      `;
    }

    function updateChartsAndInspector() {
      const tier = currentTier();
      const photoBytes = lastCompressed ? lastCompressed.envelopeBytes : tier.max_bytes;
      const cap = (captionEl.value || '').trim();
      const textBytes = 920 + new TextEncoder().encode(cap + ' ' + selectedTags.join(' ')).length;
      blockChartEl.innerHTML = buildBlockImpactSvg(photoBytes, textBytes, configData && configData.block_http_cap_bytes);
      tenYearChartEl.innerHTML = buildTenYearProjectionSvg(configData && configData.projections_10y_gb, selectedTierId);

      if (lastCompressed) {
        inspectorEl.innerHTML = renderInspectorHtml({
          mediaIdHex: lastCompressed.mediaIdHex,
          headerByteHex: lastCompressed.headerByteHex,
          codecName: lastCompressed.codec.name,
          deflateUsed: lastCompressed.deflateUsed,
          envelopeBytes: lastCompressed.envelopeBytes,
          chunkCount32k: lastCompressed.chunkCount32k,
          headerHex: lastCompressed.headerHex,
          demoFeeBct: tier.effective_demo_fee_bct,
        });
      }
    }

    async function handleFileSelection(file) {
      const seq = ++compressSeq;
      const tier = currentTier();
      submitBtn.disabled = true;
      previewWrap.hidden = false;
      statsGrid.innerHTML = '<div class="v2-pb-stat" style="grid-column:1/-1;"><span>Status</span><strong>Compressing on device (EXIF strip + Quality-Floored Binary Search)…</strong></div>';
      try {
        const res = await compressPhotoToEnvelope(file, tier.max_bytes);
        if (disposed || seq !== compressSeq) return;

        // Decode through the exact same deterministic receiver decoder (Spec §6)
        const decoded = await decodeEnvelopeToObjectUrl(res.envelope);
        if (disposed || seq !== compressSeq) {
          try { URL.revokeObjectURL(decoded.url); } catch (_) {}
          return;
        }
        lastCompressed = res;
        revokePreviewUrl();
        previewUrl = decoded.url;
        previewImg.src = previewUrl;

        const savedPct = res.originalBytes > 0
          ? ((1 - res.envelopeBytes / res.originalBytes) * 100).toFixed(1)
          : '0.0';
        statsGrid.innerHTML = `
          <div class="v2-pb-stat"><span>Original</span><strong class="mono">${V2.esc(fmtBytes(res.originalBytes))}</strong></div>
          <div class="v2-pb-stat"><span>Binary Envelope</span><strong class="mono">${V2.esc(fmtBytes(res.envelopeBytes))} (-${V2.esc(savedPct)}%)</strong></div>
          <div class="v2-pb-stat"><span>Codec / Byte 0</span><strong class="mono">${V2.esc(res.codec.label)} (${V2.esc(res.headerByteHex)})</strong></div>
          <div class="v2-pb-stat"><span>Resolution / Q</span><strong class="mono">${V2.esc(res.width)}×${V2.esc(res.height)} · Q${V2.esc(res.quality)}</strong></div>
          <div class="v2-pb-stat"><span>Deflate-Raw</span><strong class="mono">${res.deflateUsed ? 'Active (Smaller)' : 'Skipped (Optimal)'}</strong></div>
          <div class="v2-pb-stat"><span>Demo Fee</span><strong class="mono">${V2.esc(tier.effective_demo_fee_bct)} BCT (0 charged)</strong></div>
        `;
        submitBtn.disabled = false;
        updateChartsAndInspector();
      } catch (err) {
        if (disposed || seq !== compressSeq) return;
        lastCompressed = null;
        previewWrap.hidden = true;
        V2.toast(err.message || 'Compression failed', true);
      }
    }

    async function loadConfig() {
      try {
        const res = await fetch(`${apiBase()}/api/v1/media-beta/config`, { cache: 'no-store' });
        const json = await res.json();
        if (disposed) return;
        if (json && json.success && json.data) {
          configData = json.data;
          quotaPill.textContent = `${configData.daily_count} / ${configData.daily_limit} today · ${configData.surge_multiplier}x`;
          renderTiers();
          updateChartsAndInspector();
        }
      } catch (_) {
        if (!disposed) quotaPill.textContent = 'BETA Offline';
      }
    }

    async function loadFeed() {
      const seq = ++feedSeq;
      if (feedAbort) {
        try { feedAbort.abort(); } catch (_) {}
      }
      feedAbort = typeof AbortController === 'function' ? new AbortController() : null;
      const signal = feedAbort ? feedAbort.signal : undefined;
      revokeFeedUrls();

      try {
        const res = await fetch(`${apiBase()}/api/v1/media-beta/items?limit=24`, { cache: 'no-store', signal });
        const json = await res.json();
        if (disposed || seq !== feedSeq) return;
        const items = (json && json.success && json.data && json.data.items) || [];
        if (!items.length) {
          feedEl.innerHTML = `
            <div class="v2-empty">
              <span class="material-symbols-outlined">photo_library</span>
              <div class="v2-empty-title">No BETA photos shared yet</div>
              <div style="font-size:12.5px;color:var(--v2-text-muted);">Upload a test photo above to see how other users decode and view it from the isolated VPS sandbox.</div>
            </div>
          `;
          return;
        }
        feedEl.innerHTML = items.map((it, idx) => `
          <article class="v2-card v2-pb-feed-card" data-pb-idx="${idx}">
            <div class="v2-row between" style="gap:8px;margin-bottom:8px;">
              <div class="v2-row" style="gap:8px;min-width:0;">
                <span class="v2-pb-beta-badge">BETA TEST</span>
                <span class="mono v2-truncate" style="font-size:12px;font-weight:600;">Beta Tester</span>
              </div>
              <span class="mono" style="font-size:11px;color:var(--v2-text-muted);">${V2.esc(fmtBytes(it.envelope_bytes))} · ${V2.esc(String(it.codec || '').toUpperCase())}</span>
            </div>
            <div class="v2-pb-feed-img-wrap" data-media-id="${V2.esc(it.media_id)}">
              <span class="v2-pb-beta-overlay">BETA TEST · OFF-CHAIN</span>
              <div class="v2-pb-img-loading mono">Decoding raw binary…</div>
            </div>
            ${it.caption ? `<p style="margin:10px 0 6px;font-size:13.5px;line-height:1.45;word-break:break-word;">${V2.esc(it.caption)}</p>` : ''}
            ${Array.isArray(it.tags) && it.tags.length ? `<div class="v2-row wrap" style="gap:5px;margin-bottom:8px;">${it.tags.map((t) => `<span class="v2-tag-chip">${V2.esc(t)}</span>`).join('')}</div>` : ''}
            <div class="v2-row between wrap" style="gap:6px;padding-top:8px;border-top:1px solid var(--v2-outline-variant);font-size:11.5px;color:var(--v2-text-muted);">
              <span class="mono">Byte0 ${V2.esc(it.envelope_byte_hex)} · ${V2.esc(it.width)}×${V2.esc(it.height)} · Demo ${V2.esc(it.demo_fee_bct)} BCT</span>
              <button type="button" class="v2-btn v2-btn-ghost xs" data-inspect-idx="${idx}">
                <span class="material-symbols-outlined" style="font-size:15px;">data_object</span>
                <span>Inspect On-Chain Data</span>
              </button>
            </div>
          </article>
        `).join('');

        // Wire inspect buttons
        feedEl.querySelectorAll('[data-inspect-idx]').forEach((btn) => {
          btn.addEventListener('click', () => {
            const it = items[Number(btn.getAttribute('data-inspect-idx'))];
            if (!it) return;
            const html = `
              <div class="v2-stack" style="gap:10px;">
                ${buildBlockImpactSvg(it.envelope_bytes, it.simulated_text_tx_bytes, configData && configData.block_http_cap_bytes)}
                ${renderInspectorHtml({
                  author: it.author,
                  caption: it.caption,
                  tags: it.tags,
                  mediaIdHex: it.media_id,
                  headerByteHex: it.envelope_byte_hex,
                  codecName: it.codec,
                  deflateUsed: it.deflate_used,
                  envelopeBytes: it.envelope_bytes,
                  chunkCount32k: it.chunk_count_32k,
                  headerHex: it.header_hex,
                  firstChunkHdrHex: it.first_chunk_hdr_hex,
                  demoFeeBct: it.demo_fee_bct,
                })}
              </div>
            `;
            V2.openModal('On-Chain Binary Preview (BETA)', html);
          });
        });

        // Deterministic binary fetch & decode for each card (Spec §6)
        feedEl.querySelectorAll('.v2-pb-feed-img-wrap').forEach(async (wrap) => {
          const mid = wrap.getAttribute('data-media-id') || '';
          if (!MEDIA_ID_RE.test(mid)) return;
          const url = `${apiBase()}/api/v1/media-beta/items/${mid}/blob`;
          try {
            const resp = await fetch(url, { signal });
            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            const buf = await resp.arrayBuffer();
            if (disposed || seq !== feedSeq || !wrap.isConnected) return;
            const decoded = await decodeEnvelopeToObjectUrl(new Uint8Array(buf));
            if (disposed || seq !== feedSeq || !wrap.isConnected) {
              try { URL.revokeObjectURL(decoded.url); } catch (_) {}
              return;
            }
            feedObjectUrls.add(decoded.url);
            const img = document.createElement('img');
            img.src = decoded.url;
            img.alt = 'BETA decoded photo';
            img.loading = 'lazy';
            const loader = wrap.querySelector('.v2-pb-img-loading');
            if (loader) loader.remove();
            wrap.appendChild(img);
          } catch (err) {
            if (disposed || seq !== feedSeq || (err && err.name === 'AbortError')) return;
            const loader = wrap.querySelector('.v2-pb-img-loading');
            if (loader) loader.textContent = 'Decode error: ' + (err.message || 'invalid binary');
          }
        });
      } catch (err) {
        if (disposed || seq !== feedSeq || (err && err.name === 'AbortError')) return;
        feedEl.innerHTML = '<div class="v2-empty"><div class="v2-empty-title">Could not load BETA photo feed</div></div>';
      }
    }

    // Event bindings (100% addEventListener, zero inline handlers)
    fileInput.addEventListener('change', async () => {
      if (fileInput.files && fileInput.files[0]) {
        await handleFileSelection(fileInput.files[0]);
      }
    });

    captionEl.addEventListener('input', () => {
      charEl.textContent = `${captionEl.value.length} / 280`;
      updateChartsAndInspector();
    });

    tagAddBtn.addEventListener('click', () => {
      const clean = (tagInputEl.value || '').trim().replace(/^[#$]+/, '');
      if (!/^[a-zA-Z0-9_]{1,24}$/.test(clean)) {
        V2.toast('Tags must be 1–24 letters, numbers, or underscores.', true);
        return;
      }
      if (selectedTags.length >= 5) {
        V2.toast('Maximum 5 tags allowed.', true);
        return;
      }
      const tag = '#' + clean;
      if (!selectedTags.some((t) => t.toLowerCase() === tag.toLowerCase())) {
        selectedTags.push(tag);
        renderTags();
        updateChartsAndInspector();
      }
      tagInputEl.value = '';
    });

    refreshBtn.addEventListener('click', () => {
      loadConfig();
      loadFeed();
    });

    formEl.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      if (!lastCompressed || !lastCompressed.envelope) {
        V2.toast('Select and compress a photo first.', true);
        return;
      }
      submitBtn.disabled = true;
      try {
        const fd = new FormData();
        // Raw binary Uint8Array blob — ZERO Base64 encoding
        fd.append('envelope', new Blob([lastCompressed.envelope], { type: 'application/octet-stream' }), 'envelope.ltm');
        fd.append('tier_id', selectedTierId);
        fd.append('caption', (captionEl.value || '').trim());
        fd.append('tags', selectedTags.join(' '));
        const activeAuthor = (V2.state && V2.state.wallet && V2.state.wallet.address) ? V2.state.wallet.address : 'BETA-GUEST';
        fd.append('author', activeAuthor);
        fd.append('original_bytes', String(lastCompressed.originalBytes));
        fd.append('width', String(lastCompressed.width));
        fd.append('height', String(lastCompressed.height));
        fd.append('quality', String(lastCompressed.quality));

        const resp = await fetch(`${apiBase()}/api/v1/media-beta/upload`, { method: 'POST', body: fd });
        const json = await resp.json();
        if (!resp.ok || !json.success) {
          throw new Error((json && json.message) || 'Upload rejected by node validator');
        }
        V2.toast('Published to BETA Sandbox (Off-Chain)!');
        captionEl.value = '';
        charEl.textContent = '0 / 280';
        fileInput.value = '';
        lastCompressed = null;
        revokePreviewUrl();
        previewWrap.hidden = true;
        await Promise.all([loadConfig(), loadFeed()]);
      } catch (err) {
        V2.toast(err.message || 'Upload failed', true);
        submitBtn.disabled = !lastCompressed;
      }
    });

    renderTags();
    await Promise.all([loadConfig(), loadFeed()]);
  };

  /* ── Shared Helper for Space Feed & Reels Inline BETA Photo Integration ── */
  function fmtKB(bytes) {
    const n = Number(bytes || 0);
    if (!Number.isFinite(n) || n <= 0) return '0 KB';
    if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(2) + ' MB';
    return (n / 1024).toFixed(1) + ' KB';
  }
  const _sharedMediaCache = new Map();

  async function fetchBetaItems(limit = 15, signal) {
    try {
      const resp = await fetch(`${apiBase()}/api/v1/media-beta/items?limit=${encodeURIComponent(String(limit))}`, { signal });
      if (!resp.ok) return [];
      const json = await resp.json();
      const items = (json && json.data && Array.isArray(json.data.items)) ? json.data.items : [];
      items.forEach((it) => {
        if (it && it.media_id) _sharedMediaCache.set(String(it.media_id), it);
      });
      return items;
    } catch (_) {
      return [];
    }
  }

  function hydrateBetaImages(rootEl, objectUrlsSet, signal) {
    if (!rootEl) return;
    const wraps = rootEl.querySelectorAll('[data-beta-media-id]');
    wraps.forEach(async (wrap) => {
      if (wrap.dataset.betaHydrated === '1') return;
      const mid = wrap.getAttribute('data-beta-media-id') || '';
      if (!MEDIA_ID_RE.test(mid)) return;
      wrap.dataset.betaHydrated = '1';
      try {
        const resp = await fetch(`${apiBase()}/api/v1/media-beta/items/${mid}/blob`, { signal });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const buf = await resp.arrayBuffer();
        if ((signal && signal.aborted) || !wrap.isConnected) return;
        const decoded = await decodeEnvelopeToObjectUrl(new Uint8Array(buf));
        if ((signal && signal.aborted) || !wrap.isConnected) {
          try { URL.revokeObjectURL(decoded.url); } catch (_) {}
          return;
        }
        if (objectUrlsSet) objectUrlsSet.add(decoded.url);
        const img = document.createElement('img');
        img.src = decoded.url;
        img.alt = wrap.getAttribute('data-beta-alt') || 'LockTrace BETA photo';
        img.loading = 'lazy';
        const loader = wrap.querySelector('.v2-pb-img-loading');
        if (loader) loader.remove();
        wrap.appendChild(img);
      } catch (err) {
        if ((signal && signal.aborted) || (err && err.name === 'AbortError')) return;
        const loader = wrap.querySelector('.v2-pb-img-loading');
        if (loader) loader.textContent = 'Preview unavailable';
      }
    });
  }

  function openBetaLightbox(mediaId, itemMeta) {
    const it = itemMeta || _sharedMediaCache.get(String(mediaId || ''));
    if (!it || !V2.openModal) return;
    const authorLabel = (it.author && it.author !== 'BETA-GUEST') ? V2.shortAddr(it.author) : 'BETA-GUEST';
    const codecLbl = String(it.codec || 'img').toUpperCase();
    const tagsHtml = Array.isArray(it.tags) && it.tags.length
      ? `<div class="v2-row wrap" style="gap:6px;margin-top:8px;">${it.tags.map((t) => `<span class="v2-tag-chip">${V2.esc(t)}</span>`).join('')}</div>`
      : '';
    const body = `
      <div class="v2-photo-lightbox">
        <div class="v2-space-photo-frame lightbox" data-beta-media-id="${V2.esc(it.media_id)}" data-beta-alt="${V2.esc(it.caption || 'LockTrace BETA photo')}">
          <div class="v2-pb-img-loading">Decoding binary envelope…</div>
          <span class="v2-space-photo-pill">BETA · Off-Chain</span>
        </div>
        ${it.caption ? `<div class="v2-photo-lightbox-cap">${V2.esc(it.caption)}</div>` : ''}
        ${tagsHtml}
        <div class="v2-photo-lightbox-meta mono">
          <span>${V2.esc(authorLabel)}</span>
          <span>·</span>
          <span>${V2.esc(codecLbl)} ${V2.esc(it.width || '?')}×${V2.esc(it.height || '?')}</span>
          <span>·</span>
          <span>${V2.esc(fmtKB(it.envelope_bytes))} (${it.savings_pct ? '-' + V2.esc(it.savings_pct) + '%' : 'binary'})</span>
        </div>
        <div class="v2-row between wrap" style="gap:8px;margin-top:12px;">
          <span style="font-size:11.5px;color:var(--v2-text-muted);">Stored in isolated BETA sandbox (not written to mainnet chain yet).</span>
          <button type="button" class="v2-btn v2-btn-primary sm" id="v2-lb-upload-btn">
            <span class="material-symbols-outlined" style="font-size:16px;">add_a_photo</span>
            <span>Upload Photo (BETA)</span>
          </button>
        </div>
      </div>
    `;
    V2.openModal('Photo Preview (BETA)', body);
    const modalBody = document.getElementById('v2-modal-body');
    const lbUrls = new Set();
    if (modalBody) {
      hydrateBetaImages(modalBody, lbUrls);
      const upBtn = modalBody.querySelector('#v2-lb-upload-btn');
      if (upBtn) {
        upBtn.addEventListener('click', () => {
          if (V2.closeModal) V2.closeModal();
          V2.navigate('photo-beta');
        });
      }
    }
  }

  async function uploadBetaEnvelope(compressed, opts = {}) {
    if (!compressed || !compressed.envelope) {
      throw new Error('Select and compress a photo first.');
    }
    const tierId = String(opts.tierId || 'tier_60');
    const caption = String(opts.caption || '').trim();
    const tags = Array.isArray(opts.tags) ? opts.tags.join(' ') : String(opts.tags || '');
    const activeAuthor = (V2.state && V2.state.wallet && V2.state.wallet.address) ? V2.state.wallet.address : 'BETA-GUEST';
    const fd = new FormData();
    fd.append('envelope', new Blob([compressed.envelope], { type: 'application/octet-stream' }), 'envelope.ltm');
    fd.append('tier_id', tierId);
    fd.append('caption', caption);
    fd.append('tags', tags);
    fd.append('author', activeAuthor);
    fd.append('original_bytes', String(compressed.originalBytes));
    fd.append('width', String(compressed.width));
    fd.append('height', String(compressed.height));
    fd.append('quality', String(compressed.quality));

    const resp = await fetch(`${apiBase()}/api/v1/media-beta/upload`, { method: 'POST', body: fd });
    const json = await resp.json();
    if (!resp.ok || !json.success) {
      throw new Error((json && json.message) || 'Upload rejected by node validator');
    }
    return json.data || json;
  }

  V2.photoBeta = {
    fetchItems: fetchBetaItems,
    hydrateImages: hydrateBetaImages,
    openLightbox: openBetaLightbox,
    compressPhoto: compressPhotoToEnvelope,
    uploadEnvelope: uploadBetaEnvelope,
    fmtKB,
  };
})(window);
