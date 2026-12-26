// Text and insets over the picture. Every number is handed in from a log.
"use strict";
const F = "Inter, 'Helvetica Neue', 'Liberation Sans', Arial, sans-serif", OK = "#63e6a4", WARN = "#ffb648", INK = "#f3f6f8", DIM = "rgba(243,246,248,.68)";
const load = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error(src)); i.src = src; });
const get = async (u, how) => { const r = await fetch(u); if (!r.ok) throw new Error(u); return r[how](); };
const ease = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); }, ramp = (t, a, b) => ease((t - a) / (b - a)), lerp = (a, b, t) => a + (b - a) * t;
class Hud {
  constructor(c) { this.x = c.getContext("2d"); this.W = c.width; this.H = c.height; }
  clear() { this.x.setTransform(1, 0, 0, 1, 0, 0); this.x.globalAlpha = 1; this.x.clearRect(0, 0, this.W, this.H); }
  text(s, x, y, size, col = INK, o = {}) { const c = this.x; c.save(); c.globalAlpha *= o.a ?? 1; c.font = `${o.w || 500} ${size}px ${F}`; c.textAlign = o.align || "left"; c.textBaseline = "alphabetic"; if (o.ls) c.letterSpacing = o.ls; c.shadowColor = "rgba(0,0,0,.65)"; c.shadowBlur = o.sh ?? size * .35; c.fillStyle = col; c.fillText(s, x, y); const w = c.measureText(s).width; c.restore(); return w; }
  panel(x, y, w, h, a = .52) { const c = this.x; c.save(); c.fillStyle = `rgba(9,13,17,${a})`; c.beginPath(); c.roundRect(x, y, w, h, 14); c.fill(); c.strokeStyle = "rgba(255,255,255,.14)"; c.lineWidth = 1; c.stroke(); c.restore(); }
  tag(s = "SIMULATION, drawn from a flight log") { const c = this.x; c.save(); c.font = `600 22px ${F}`; const w = c.measureText(s).width; this.panel(48, 40, w + 40, 46, .5); this.text(s, 68, 71, 22, INK, { w: 600, sh: 0 }); c.restore(); }
  caption(big, small, a = 1) { if (a <= 0) return; const c = this.x; c.save(); c.globalAlpha = a; const g = c.createLinearGradient(0, this.H - 250, 0, this.H); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,.62)"); c.fillStyle = g; c.fillRect(0, this.H - 250, this.W, 250); this.text(big, this.W / 2, this.H - (small ? 96 : 64), 46, INK, { w: 650, align: "center" }); if (small) this.text(small, this.W / 2, this.H - 48, 28, DIM, { align: "center" }); c.restore(); }
  credit(s) { this.text(s, this.W - 40, this.H - 16, 17, "rgba(243,246,248,.6)", { align: "right" }); }
  status(o, x = 48, y = 112) { const c = this.x, col = o.ok ? OK : WARN; this.panel(x, y, 430, 214); c.save(); c.fillStyle = col; c.beginPath(); c.arc(x + 34, y + 42, 10, 0, 7); c.fill(); c.restore(); this.text(o.title, x + 58, y + 51, 26, col, { w: 700, sh: 0 }); const row = (k, v, yy, cc = INK) => { this.text(k, x + 26, yy, 21, DIM, { sh: 0 }); this.text(v, x + 404, yy, 26, cc, { w: 650, align: "right", sh: 0 }); }; o.rows.forEach((r, i) => row(r[0], r[1], y + 100 + i * 42, r[2])); }
  inset(title, x, y, w, h, draw, col = "rgba(255,255,255,.35)") { const c = this.x; c.save(); this.panel(x - 8, y - 44, w + 16, h + 52, .55); this.text(title, x + 4, y - 14, 21, INK, { w: 600, sh: 0 }); c.beginPath(); c.rect(x, y, w, h); c.clip(); draw(c); c.restore(); c.save(); c.strokeStyle = col; c.lineWidth = 2; c.strokeRect(x, y, w, h); c.restore(); }
}
