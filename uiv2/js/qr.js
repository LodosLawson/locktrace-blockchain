/* LockTrace UI v2 — Self-Contained Offline QR Code SVG Generator (ISO/IEC 18004, Versions 1–10, Byte Mode, ECC-M) */
(function (global) {
  'use strict';

  const V2 = global.LTv2 || (global.LTv2 = {});

  /* [version, ecPerBlock, g1Blocks, g1Data, g2Blocks, g2Data, alignCoords] for ECC Level M */
  const VERSIONS = [
    null,
    [1,  10, 1, 16, 0,  0, []],
    [2,  16, 1, 28, 0,  0, [6, 18]],
    [3,  26, 1, 44, 0,  0, [6, 22]],
    [4,  18, 2, 32, 0,  0, [6, 26]],
    [5,  24, 2, 43, 0,  0, [6, 30]],
    [6,  16, 4, 27, 0,  0, [6, 34]],
    [7,  18, 4, 31, 0,  0, [6, 22, 38]],
    [8,  22, 2, 38, 2, 39, [6, 24, 42]],
    [9,  22, 3, 36, 2, 37, [6, 26, 46]],
    [10, 26, 4, 43, 1, 44, [6, 28, 50]]
  ];

  /* GF(256) lookup tables (primitive polynomial 0x11d) */
  const GF_EXP = new Uint8Array(512);
  const GF_LOG = new Uint8Array(256);
  (function initGf() {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) GF_EXP[i] = GF_EXP[i - 255];
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGenerator(degree) {
    let poly = new Uint8Array([1]);
    for (let i = 0; i < degree; i++) {
      const next = new Uint8Array(poly.length + 1);
      const factor = GF_EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsRemainder(data, ecLen) {
    const gen = rsGenerator(ecLen);
    const rem = new Uint8Array(ecLen);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ rem[0];
      for (let j = 0; j < ecLen - 1; j++) rem[j] = rem[j + 1];
      rem[ecLen - 1] = 0;
      if (factor !== 0) {
        for (let j = 0; j < ecLen; j++) rem[j] ^= gfMul(gen[j + 1], factor);
      }
    }
    return rem;
  }

  function selectVersion(byteLen) {
    for (let v = 1; v < VERSIONS.length; v++) {
      const [, , g1b, g1d, g2b, g2d] = VERSIONS[v];
      const totalDataBits = (g1b * g1d + g2b * g2d) * 8;
      const lenBits = v >= 10 ? 16 : 8;
      if (4 + lenBits + byteLen * 8 <= totalDataBits) return v;
    }
    throw new Error('QR payload exceeds maximum supported length.');
  }

  function buildCodewords(bytes, version) {
    const [, ecLen, g1b, g1d, g2b, g2d] = VERSIONS[version];
    const totalDataBytes = g1b * g1d + g2b * g2d;
    const lenBits = version >= 10 ? 16 : 8;

    const bits = [];
    const pushBits = (val, count) => {
      for (let i = count - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    };

    /* Byte mode indicator (0100) + length + payload */
    pushBits(0b0100, 4);
    pushBits(bytes.length, lenBits);
    for (let i = 0; i < bytes.length; i++) pushBits(bytes[i], 8);

    /* Terminator (up to 4 zero bits) + byte alignment */
    const maxBits = totalDataBytes * 8;
    const term = Math.min(4, maxBits - bits.length);
    for (let i = 0; i < term; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    const dataBytes = new Uint8Array(totalDataBytes);
    let idx = 0;
    for (let i = 0; i < bits.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      dataBytes[idx++] = b;
    }
    /* Pad codewords 0xEC, 0x11 alternating */
    let pad = 0;
    while (idx < totalDataBytes) {
      dataBytes[idx++] = (pad++ & 1) ? 0x11 : 0xec;
    }

    /* Split into RS blocks */
    const blocks = [];
    const ecs = [];
    let offset = 0;
    for (let i = 0; i < g1b; i++) {
      const slice = dataBytes.subarray(offset, offset + g1d);
      offset += g1d;
      blocks.push(slice);
      ecs.push(rsRemainder(slice, ecLen));
    }
    for (let i = 0; i < g2b; i++) {
      const slice = dataBytes.subarray(offset, offset + g2d);
      offset += g2d;
      blocks.push(slice);
      ecs.push(rsRemainder(slice, ecLen));
    }

    /* Interleave data + EC codewords */
    const maxDataLen = Math.max(g1d, g2d);
    const out = [];
    for (let i = 0; i < maxDataLen; i++) {
      for (let b = 0; b < blocks.length; b++) {
        if (i < blocks[b].length) out.push(blocks[b][i]);
      }
    }
    for (let i = 0; i < ecLen; i++) {
      for (let b = 0; b < ecs.length; b++) out.push(ecs[b][i]);
    }
    return out;
  }

  function formatBitsM(mask) {
    /* ECC Level M = 00 */
    const data = mask & 7;
    let rem = data << 10;
    for (let i = 4; i >= 0; i--) {
      if ((rem >>> (i + 10)) & 1) rem ^= 0x537 << i;
    }
    return ((data << 10) | rem) ^ 0x5412;
  }

  function versionBits(version) {
    let rem = version << 12;
    for (let i = 5; i >= 0; i--) {
      if ((rem >>> (i + 12)) & 1) rem ^= 0x1f25 << i;
    }
    return (version << 12) | rem;
  }

  function createMatrix(version) {
    const n = version * 4 + 17;
    const mod = Array.from({ length: n }, () => new Uint8Array(n));
    const fn = Array.from({ length: n }, () => new Uint8Array(n));

    const setFn = (r, c, dark) => {
      if (r < 0 || c < 0 || r >= n || c >= n) return;
      mod[r][c] = dark ? 1 : 0;
      fn[r][c] = 1;
    };

    /* Finder patterns + separators */
    const drawFinder = (top, left) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const r = top + dr;
          const c = left + dc;
          if (r < 0 || c < 0 || r >= n || c >= n) continue;
          const inOuter = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          const isBorder = dr === 0 || dr === 6 || dc === 0 || dc === 6;
          const isCore = dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4;
          setFn(r, c, inOuter && (isBorder || isCore));
        }
      }
    };
    drawFinder(0, 0);
    drawFinder(0, n - 7);
    drawFinder(n - 7, 0);

    /* Alignment patterns */
    const coords = VERSIONS[version][6];
    for (let i = 0; i < coords.length; i++) {
      for (let j = 0; j < coords.length; j++) {
        const cr = coords[i];
        const cc = coords[j];
        if (fn[cr][cc]) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            const dist = Math.max(Math.abs(dr), Math.abs(dc));
            setFn(cr + dr, cc + dc, dist === 0 || dist === 2);
          }
        }
      }
    }

    /* Timing patterns */
    for (let i = 8; i < n - 8; i++) {
      if (!fn[6][i]) setFn(6, i, (i & 1) === 0);
      if (!fn[i][6]) setFn(i, 6, (i & 1) === 0);
    }

    /* Dark module + reserve format info areas */
    setFn(n - 8, 8, true);
    for (let i = 0; i <= 8; i++) {
      if (!fn[8][i]) setFn(8, i, false);
      if (!fn[i][8]) setFn(i, 8, false);
    }
    for (let i = n - 8; i < n; i++) {
      if (!fn[8][i]) setFn(8, i, false);
    }
    for (let i = n - 7; i < n; i++) {
      if (!fn[i][8]) setFn(i, 8, false);
    }

    /* Version info blocks for versions 7+ */
    if (version >= 7) {
      const vb = versionBits(version);
      for (let i = 0; i < 18; i++) {
        const bit = ((vb >>> i) & 1) === 1;
        const r = Math.floor(i / 3);
        const c = n - 11 + (i % 3);
        setFn(r, c, bit);
        setFn(c, r, bit);
      }
    }

    return { n, mod, fn };
  }

  function placeData(matrix, codewords) {
    const { n, mod, fn } = matrix;
    let bitIdx = 0;
    const totalBits = codewords.length * 8;
    let upward = true;

    for (let right = n - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let step = 0; step < n; step++) {
        const r = upward ? n - 1 - step : step;
        for (let dx = 0; dx < 2; dx++) {
          const c = right - dx;
          if (fn[r][c]) continue;
          let bit = 0;
          if (bitIdx < totalBits) {
            bit = (codewords[bitIdx >>> 3] >>> (7 - (bitIdx & 7))) & 1;
            bitIdx++;
          }
          mod[r][c] = bit;
        }
      }
      upward = !upward;
    }
  }

  function writeFormat(mod, n, mask) {
    const bits = formatBitsM(mask);
    for (let i = 0; i < 15; i++) {
      const bit = (bits >>> i) & 1;
      /* Vertical copy (col 8) */
      if (i < 6) mod[i][8] = bit;
      else if (i < 8) mod[i + 1][8] = bit;
      else mod[n - 15 + i][8] = bit;
      /* Horizontal copy (row 8) */
      if (i < 8) mod[8][n - 1 - i] = bit;
      else if (i < 9) mod[8][15 - i] = bit;
      else mod[8][14 - i] = bit;
    }
  }

  function maskCondition(mask, r, c) {
    switch (mask) {
      case 0: return ((r + c) & 1) === 0;
      case 1: return (r & 1) === 0;
      case 2: return c % 3 === 0;
      case 3: return (r + c) % 3 === 0;
      case 4: return (((r >>> 1) + Math.floor(c / 3)) & 1) === 0;
      case 5: return ((r * c) & 1) + ((r * c) % 3) === 0;
      case 6: return ((((r * c) & 1) + ((r * c) % 3)) & 1) === 0;
      case 7: return ((((r + c) & 1) + ((r * c) % 3)) & 1) === 0;
      default: return false;
    }
  }

  function penaltyScore(mod, n) {
    let score = 0;

    /* Rule 1: runs of 5+ same-color modules in rows & cols */
    for (let r = 0; r < n; r++) {
      let runColor = mod[r][0], runLen = 1;
      for (let c = 1; c < n; c++) {
        if (mod[r][c] === runColor) {
          runLen++;
        } else {
          if (runLen >= 5) score += 3 + (runLen - 5);
          runColor = mod[r][c];
          runLen = 1;
        }
      }
      if (runLen >= 5) score += 3 + (runLen - 5);
    }
    for (let c = 0; c < n; c++) {
      let runColor = mod[0][c], runLen = 1;
      for (let r = 1; r < n; r++) {
        if (mod[r][c] === runColor) {
          runLen++;
        } else {
          if (runLen >= 5) score += 3 + (runLen - 5);
          runColor = mod[r][c];
          runLen = 1;
        }
      }
      if (runLen >= 5) score += 3 + (runLen - 5);
    }

    /* Rule 2: 2x2 same-color blocks */
    for (let r = 0; r < n - 1; r++) {
      for (let c = 0; c < n - 1; c++) {
        const v = mod[r][c];
        if (v === mod[r][c + 1] && v === mod[r + 1][c] && v === mod[r + 1][c + 1]) score += 3;
      }
    }

    /* Rule 3: finder-like 1:1:3:1:1 patterns with 4 light modules on either side */
    const matchFinder = (arr) => {
      let hits = 0;
      for (let i = 0; i <= arr.length - 11; i++) {
        const p1 = arr[i] && !arr[i + 1] && arr[i + 2] && arr[i + 3] && arr[i + 4] && !arr[i + 5] && arr[i + 6]
          && !arr[i + 7] && !arr[i + 8] && !arr[i + 9] && !arr[i + 10];
        const p2 = !arr[i] && !arr[i + 1] && !arr[i + 2] && !arr[i + 3]
          && arr[i + 4] && !arr[i + 5] && arr[i + 6] && arr[i + 7] && arr[i + 8] && !arr[i + 9] && arr[i + 10];
        if (p1 || p2) hits++;
      }
      return hits * 40;
    };
    const colBuf = new Uint8Array(n);
    for (let r = 0; r < n; r++) score += matchFinder(mod[r]);
    for (let c = 0; c < n; c++) {
      for (let r = 0; r < n; r++) colBuf[r] = mod[r][c];
      score += matchFinder(colBuf);
    }

    /* Rule 4: dark/light balance */
    let dark = 0;
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) if (mod[r][c]) dark++;
    }
    const pct = (dark * 100) / (n * n);
    const prev5 = Math.floor(pct / 5) * 5;
    const next5 = prev5 + 5;
    score += Math.min(Math.abs(prev5 - 50), Math.abs(next5 - 50)) * 2;

    return score;
  }

  function encodeMatrix(text) {
    const bytes = new TextEncoder().encode(String(text || ''));
    const version = selectVersion(bytes.length);
    const codewords = buildCodewords(bytes, version);
    const base = createMatrix(version);
    placeData(base, codewords);

    const { n, fn } = base;
    let bestMod = null;
    let bestPenalty = Infinity;

    for (let mask = 0; mask < 8; mask++) {
      const cand = base.mod.map((row) => new Uint8Array(row));
      for (let r = 0; r < n; r++) {
        for (let c = 0; c < n; c++) {
          if (!fn[r][c] && maskCondition(mask, r, c)) cand[r][c] ^= 1;
        }
      }
      writeFormat(cand, n, mask);
      const p = penaltyScore(cand, n);
      if (p < bestPenalty) {
        bestPenalty = p;
        bestMod = cand;
      }
    }

    return { n, mod: bestMod, version };
  }

  V2.generateQrSvg = function generateQrSvg(text, size = 210) {
    const { n, mod } = encodeMatrix(text);
    const qz = 4;
    const dim = n + qz * 2;
    const paths = [];
    for (let r = 0; r < n; r++) {
      let c = 0;
      while (c < n) {
        if (!mod[r][c]) { c++; continue; }
        const start = c;
        while (c < n && mod[r][c]) c++;
        paths.push(`M${start + qz} ${r + qz}h${c - start}v1h-${c - start}z`);
      }
    }
    const px = Number.isFinite(Number(size)) && Number(size) > 0 ? Math.round(Number(size)) : 210;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${dim} ${dim}" width="${px}" height="${px}" shape-rendering="crispEdges" aria-hidden="true" focusable="false"><rect width="${dim}" height="${dim}" fill="#ffffff"/><path fill="#111111" d="${paths.join('')}"/></svg>`;
  };
})(window);
