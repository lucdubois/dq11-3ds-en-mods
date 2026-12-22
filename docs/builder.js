// Puts a code.ips together from the pieces in data.js (made by mod/mkweb.py). Used by index.html and by test.mjs.
// options: { tilt, nudge, orbit, skipIntro, invert, bars, catchup, zrToggle: true/false, fastSpeed: 0 (off) or a speed from data.speeds,
//            mode: 'none' | 'both' | 'cull' | 'alt', values: { SETTING: number, ... } }
(function (root) {
  'use strict';
  const f32 = (x) => { const v = new DataView(new ArrayBuffer(4)); v.setFloat32(0, x, true); return v.getUint32(0, true); };
  // The same formulas as in mod/mkweb.py: what a number in the code is, given the settings (INV = 1, or -1 for inverted).
  const FORMULAS = {
    dead: (v) => v.DEADZONE,
    speed: (v) => v.INV * v.SPEED / (1 - v.DEADZONE),
    up: (v) => v.LOOK_UP,
    down: (v) => -v.LOOK_DOWN,
    ex: (v) => v.CS_AMOUNT,
    ey: (v) => v.INV * v.CS_AMOUNT,
    orbx: (v) => -v.ORBIT_SPEED * 65536 / 360 / 30,
    orby: (v) => -v.INV * 0.6 * v.ORBIT_SPEED * 65536 / 360 / 30,
    zoom: (v) => -v.ORBIT_ZOOM / 262144,
    ff: (v) => v.FF_SPEED,
    depth: (v) => v.DEPTH,
    lim: (v) => v.CULL_DIST * v.CULL_DIST,
    fade: (v) => v.CULL_FADE * v.CULL_FADE,
    k: (v) => (v.CULL_FADE < v.CULL_DIST ? 255.0 / (v.CULL_DIST * v.CULL_DIST - v.CULL_FADE * v.CULL_FADE) : 0.0),
  };
  const unhex = (h) => { const b = new Uint8Array(h.length / 2); for (let i = 0; i < b.length; i++) b[i] = parseInt(h.substr(2 * i, 2), 16); return b; };

  function pieceKeys(o) {
    const bit = (x) => (x ? '1' : '0');
    const mode = o.mode || 'none';
    return {
      std: bit(o.tilt) + bit(o.nudge) + bit(o.skipIntro),
      fast: String(o.fastSpeed || 0),
      orbit: bit(o.orbit),
      toggle: bit(o.zrToggle),
      s3d: [mode, bit(o.bars && mode !== 'none'), bit(o.catchup), bit(o.fastForward)].join(','),
    };
  }

  function buildIps(data, o) {
    const values = { INV: o.invert ? -1 : 1 };
    for (const n in data.settings) values[n] = (o.values && o.values[n] !== undefined) ? Number(o.values[n]) : data.settings[n].default;
    const keys = pieceKeys(o);
    const recs = new Map();
    for (const [addr, hex] of data.always || []) recs.set(addr, unhex(hex));   // in every patch, whatever the options
    for (const m of ['std', 'fast', 'orbit', 'toggle', 's3d']) {
      const piece = data.modules[m][keys[m]];
      if (!piece) throw new Error('no such piece: ' + m + ' ' + keys[m]);
      for (const [addr, hex, holes] of piece) {
        if (recs.has(addr)) throw new Error('two pieces write to ' + addr.toString(16));
        const bytes = unhex(hex);
        const view = new DataView(bytes.buffer);
        for (const [off, f] of holes || []) view.setUint32(off, f32(FORMULAS[f](values)), true);
        recs.set(addr, bytes);
      }
    }
    const addrs = [...recs.keys()].sort((a, b) => a - b);
    let size = 5 + 3;
    for (const a of addrs) size += 5 + recs.get(a).length;
    const out = new Uint8Array(size);
    out.set([0x50, 0x41, 0x54, 0x43, 0x48]);                     // "PATCH"
    let p = 5;
    for (const a of addrs) {
      const b = recs.get(a), off = a - data.base;
      if (b.length > 0xffff || off > 0xffffff) throw new Error('record too large');
      out.set([off >> 16 & 255, off >> 8 & 255, off & 255, b.length >> 8, b.length & 255], p);
      out.set(b, p + 5); p += 5 + b.length;
    }
    out.set([0x45, 0x4f, 0x46], p);                              // "EOF"
    return out;
  }

  // Where the game's code is in a file: a .3ds, a .cia, or a file that already is the code. -> byte offset, or -1
  function codeOffset(name, head, fileSize, codeSize) {
    const low = name.toLowerCase();
    if (low.endsWith('.3ds')) return 0x4000 + 0x2c00 + 0x200;
    if (low.endsWith('.cia')) {
      const v = new DataView(head.buffer, head.byteOffset, 0x20), pad = (x) => (x + 63) & ~63;
      return pad(v.getUint32(0, true)) + pad(v.getUint32(8, true)) + pad(v.getUint32(12, true)) + pad(v.getUint32(16, true)) + 0x2c00 + 0x200;
    }
    return fileSize === codeSize ? 0 : -1;
  }

  root.DQ11Builder = { buildIps, pieceKeys, codeOffset, FORMULAS };
})(typeof module !== 'undefined' && module.exports ? module.exports : window);
