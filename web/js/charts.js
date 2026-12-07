/* Chart helpers — canvas based, no deps */
window.Charts = {
  weekBars(canvas, week, goal) {
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const style = getComputedStyle(document.documentElement);
    const card2 = style.getPropertyValue("--panel-2").trim() || style.getPropertyValue("--card2").trim() || "#182433";
    const accent = style.getPropertyValue("--accent").trim() || "#3ec6b2";
    const green = style.getPropertyValue("--green").trim() || "#3dd68c";
    const muted = style.getPropertyValue("--muted").trim() || "#8b9aab";
    const text = style.getPropertyValue("--text").trim() || "#eef3f8";
    const orange = style.getPropertyValue("--orange").trim() || "#f0a04b";
    const pad = 12, top = 22, bottom = H - 40;
    const vals = week.map(d => d.seconds);
    const mx = Math.max(...vals, goal || 0, 1800) * 1.1;
    const slot = (W - pad * 2) / week.length;
    const gy = bottom - (bottom - top) * ((goal || 0) / mx);

    ctx.setLineDash([4, 3]);
    ctx.strokeStyle = orange;
    ctx.beginPath(); ctx.moveTo(pad, gy); ctx.lineTo(W - pad, gy); ctx.stroke();
    ctx.setLineDash([]);

    week.forEach((d, i) => {
      const cx = pad + slot * (i + 0.5);
      const bw = Math.min(42, slot * 0.55);
      ctx.fillStyle = card2;
      roundRect(ctx, cx - bw / 2, top, bw, bottom - top, 8);
      ctx.fill();
      if (d.seconds > 0) {
        const bh = (bottom - top) * d.seconds / mx;
        ctx.fillStyle = d.seconds >= (goal || Infinity) ? green : accent;
        roundRect(ctx, cx - bw / 2, bottom - bh, bw, bh, 8);
        ctx.fill();
        ctx.fillStyle = text;
        ctx.font = "700 11px Vazirmatn";
        ctx.textAlign = "center";
        ctx.fillText(d.text, cx, bottom - bh - 8);
      }
      ctx.fillStyle = d.is_today ? text : muted;
      ctx.font = (d.is_today ? "700 " : "") + "12px Vazirmatn";
      ctx.textAlign = "center";
      ctx.fillText(d.label, cx, bottom + 16);
      ctx.fillStyle = muted;
      ctx.font = "10px Vazirmatn";
      ctx.fillText(d.jshort, cx, bottom + 30);
    });
  },

  timeline(canvas, sessions, hours) {
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const W = canvas.clientWidth, H = canvas.clientHeight;
    canvas.width = W * dpr; canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const style = getComputedStyle(document.documentElement);
    const card2 = style.getPropertyValue("--panel-2").trim() || style.getPropertyValue("--card2").trim();
    const green = style.getPropertyValue("--green").trim();
    const orange = style.getPropertyValue("--orange").trim();
    const muted = style.getPropertyValue("--muted").trim();
    const red = style.getPropertyValue("--red").trim();
    const pad = 14;
    const h0 = hours.h0, h1 = hours.h1;
    const now = Date.now() / 1000;
    const day0 = new Date(); day0.setHours(0, 0, 0, 0);
    const d0 = day0.getTime() / 1000;
    const t0 = d0 + h0 * 3600, t1 = d0 + h1 * 3600;
    const X = t => pad + ((Math.min(t1, Math.max(t0, t)) - t0) / (t1 - t0)) * (W - 2 * pad);

    ctx.fillStyle = card2;
    roundRect(ctx, pad, 14, W - 2 * pad, 30, 8); ctx.fill();

    const step = (h1 - h0) <= 12 ? 1 : 2;
    ctx.fillStyle = muted; ctx.font = "11px Vazirmatn"; ctx.textAlign = "center";
    for (let h = h0; h <= h1; h += step) {
      const x = X(d0 + h * 3600);
      ctx.fillText(String(h).padStart(2, "0"), x, 62);
    }

    if (!sessions.length) {
      ctx.fillStyle = muted;
      ctx.font = "13px Vazirmatn";
      ctx.fillText("امروز هنوز مطالعه‌ای ثبت نشده", W / 2, 34);
      return;
    }
    sessions.forEach(s => {
      const x1 = X(s.start_ts), x2 = X(s.end_ts);
      ctx.fillStyle = green;
      roundRect(ctx, Math.min(x1, x2), 16, Math.abs(x2 - x1), 26, 6); ctx.fill();
      (s.pause_list || []).forEach(p => {
        const a = X(p.start), b = X(p.end);
        ctx.fillStyle = orange;
        roundRect(ctx, Math.min(a, b), 16, Math.abs(b - a), 26, 4); ctx.fill();
      });
    });
    const xn = X(now);
    ctx.strokeStyle = red; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(xn, 8); ctx.lineTo(xn, 50); ctx.stroke();
  },

  setRing(el, pct) {
    if (!el) return;
    const c = 2 * Math.PI * 52;
    const p = Math.max(0, Math.min(1, pct));
    el.style.strokeDasharray = String(c);
    el.style.strokeDashoffset = String(c * (1 - p));
  },
};

function roundRect(ctx, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
