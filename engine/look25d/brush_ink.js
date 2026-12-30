/*
 * Engine Look25D — Reusable Brush-Pen Ink & 2.5D Helpers
 * Adapted from Sen Yapardın 2.5D Hand-Drawn Cartoon pipeline (deterministic seeded PRNG).
 * Combines smoothly with our V5 thick-sleeved, neckless, 4-angle character rig!
 */
(function (global) {
  "use strict";

  const INK_WARM = "#43291c";
  const INK_HORROR = "#211824";

  function makeRng(seed) {
    let s = Math.max(1, Math.floor(seed || 7) % 2147483647);
    return () => ((s = (s * 16807) % 2147483647) / 2147483647);
  }

  // Deterministic slow-sine organic hand wobble
  function createWobble(seed = 7, harmonics = 2) {
    const rand = makeRng(seed);
    const waves = Array.from({ length: harmonics }, (_, i) => [
      rand() * Math.PI * 2,
      1 + i * 1.7 + rand(),
      1 / (1 + i),
    ]);
    return (t) =>
      waves.reduce((sum, [p, f, a]) => sum + a * Math.sin(p + f * t * Math.PI * 2), 0) / 1.8;
  }

  function polyPath(ctx, pts) {
    if (!pts.length) return;
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.closePath();
  }

  function computeNormals(pts) {
    const n = pts.length;
    return pts.map((_, i) => {
      const a = pts[(i - 1 + n) % n];
      const b = pts[(i + 1) % n];
      const dx = b[0] - a[0];
      const dy = b[1] - a[1];
      const len = Math.hypot(dx, dy) || 1;
      return [dy / len, -dx / len];
    });
  }

  /**
   * Variable-width hand-drawn ink ring around a closed polygon:
   * thin on the lit side, heavy on the shadow side (lightDir = [0.62, 0.78] toward shadow).
   */
  function inkRing(ctx, pts, litWidth = 2.0, heavyWidth = 5.4, opts = {}) {
    const color = opts.color || INK_WARM;
    const shadowDir = opts.shadowDir || [0.62, 0.78];
    const wob = createWobble(opts.seed || 7, 1);
    const nm = computeNormals(pts);
    const mx = pts.reduce((a, p) => a + p[0], 0) / pts.length;
    const my = pts.reduce((a, p) => a + p[1], 0) / pts.length;

    const grown = pts.map((p, i) => {
      const dotCenter = nm[i][0] * (p[0] - mx) + nm[i][1] * (p[1] - my);
      const flip = dotCenter < 0 ? -1 : 1;
      const nx = nm[i][0] * flip;
      const ny = nm[i][1] * flip;
      const away = Math.max(0, nx * shadowDir[0] + ny * shadowDir[1]);
      const w = (litWidth + (heavyWidth - litWidth) * Math.pow(away, 1.3)) * (1 + 0.1 * wob(i / pts.length));
      return [p[0] + nx * w, p[1] + ny * w];
    });

    ctx.save();
    polyPath(ctx, grown);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.restore();
  }

  /**
   * Catmull-Rom brush-pen stroke: fuller in the middle, lighter tapered round ends.
   */
  function brushStroke(ctx, pts, width = 4.0, opts = {}) {
    if (pts.length < 2) return;
    const color = opts.color || INK_WARM;
    const swell = Math.min(0.15, opts.swell !== undefined ? opts.swell : 0.12);
    const wob = createWobble(opts.seed || 11, 1);

    const sm = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const p3 = pts[Math.min(pts.length - 1, i + 2)];
      const steps = 10;
      for (let k = 0; k < steps; k++) {
        const t = k / steps, t2 = t * t, t3 = t2 * t;
        sm.push([
          0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
          0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3),
        ]);
      }
    }
    sm.push(pts[pts.length - 1]);

    const left = [], right = [];
    for (let i = 0; i < sm.length; i++) {
      const a = sm[Math.max(0, i - 1)];
      const b = sm[Math.min(sm.length - 1, i + 1)];
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
      const t = i / (sm.length - 1);
      const hw = (width / 2) * (1 + swell * wob(t)) * (0.62 + 0.38 * Math.sin(Math.PI * t));
      left.push([sm[i][0] - (dy / len) * hw, sm[i][1] + (dx / len) * hw]);
      right.push([sm[i][0] + (dy / len) * hw, sm[i][1] - (dx / len) * hw]);
    }

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(left[0][0], left[0][1]);
    for (let i = 1; i < left.length; i++) ctx.lineTo(left[i][0], left[i][1]);
    for (let i = right.length - 1; i >= 0; i--) ctx.lineTo(right[i][0], right[i][1]);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
    for (const end of [sm[0], sm[sm.length - 1]]) {
      ctx.beginPath();
      ctx.arc(end[0], end[1], width * 0.32, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  /**
   * Project a world target coordinate into a character's local canvas arm space,
   * strictly clamped to `maxArmLength` (1.0x constant length — zero rubber-limb stretch!).
   */
  function clampReachLocal(shoulderX, shoulderY, targetX, targetY, maxArmLength = 78) {
    const dx = targetX - shoulderX;
    const dy = targetY - shoulderY;
    const dist = Math.hypot(dx, dy);
    if (dist <= maxArmLength || dist < 1e-6) return { x: targetX, y: targetY, clamped: false, overflow: 0 };
    const ratio = maxArmLength / dist;
    return {
      x: shoulderX + dx * ratio,
      y: shoulderY + dy * ratio,
      clamped: true,
      overflow: dist - maxArmLength,
    };
  }

  /** Subtle warm/cool bloom halo for practical lamps, phone screens, elevator indicators. */
  function drawBloomGlow(ctx, x, y, radius, rgb = "243,220,150", strength = 0.32) {
    ctx.save();
    const g = ctx.createRadialGradient(x, y, radius * 0.08, x, y, radius);
    g.addColorStop(0, `rgba(${rgb}, ${strength})`);
    g.addColorStop(0.45, `rgba(${rgb}, ${strength * 0.38})`);
    g.addColorStop(1, `rgba(${rgb}, 0)`);
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  /** Deterministic wet puddle reflection sheen / slow ripple for rainy night scenes. */
  function drawWetPuddle(ctx, x, y, rx, ry, t, tint = "124,232,255") {
    ctx.save();
    ctx.beginPath();
    ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(18, 28, 38, 0.36)";
    ctx.fill();
    ctx.clip();
    const rPhase = (t * 0.9) % 1;
    ctx.strokeStyle = `rgba(${tint}, ${(1 - rPhase) * 0.34})`;
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.ellipse(x + Math.sin(t * 0.4) * 6, y, rx * (0.15 + rPhase * 0.72), ry * (0.15 + rPhase * 0.72), 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  /** Soft diagonal rain streaks (deterministic from frame/time). */
  function drawRain(ctx, w, h, t, opts = {}) {
    const count = opts.count || 32;
    const seed = opts.seed || 99;
    const rand = makeRng(seed);
    ctx.save();
    ctx.strokeStyle = opts.color || "rgba(190, 224, 240, 0.28)";
    ctx.lineWidth = opts.lineWidth || 1.4;
    for (let i = 0; i < count; i++) {
      const bx = rand() * (w + 160) - 80;
      const by = (rand() * h + t * (520 + rand() * 180)) % (h + 60) - 30;
      const len = 18 + rand() * 18;
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.lineTo(bx - len * 0.18, by + len);
      ctx.stroke();
    }
    ctx.restore();
  }

  global.Look25D = {
    INK_WARM,
    INK_HORROR,
    makeRng,
    createWobble,
    inkRing,
    brushStroke,
    clampReachLocal,
    drawBloomGlow,
    drawWetPuddle,
    drawRain,
  };
})(window);
