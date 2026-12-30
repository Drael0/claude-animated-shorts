/*
 * SON FREKANS — Unified Parametric 2D Character Rig (Aras, Mira, Demir)
 * Driven strictly by each character's JSON assets (identity, appearance, proportions).
 *
 * Quality guarantees baked into the rig:
 *  - Path2D used for every clipped shape -> ZERO stray rim lines stroked in black ink.
 *  - Locked arm symmetry: left and right upper_arm_len & forearm_len match identically.
 *  - Relaxed rounded hand silhouette with fingertip marks only (zero folded V-notch).
 *  - Clean back view: solid outer garment back + nape + collar return (no front bleed).
 *  - Mature, restrained expressions (9) and body poses (7) with live animation channels.
 */

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

function solve2Bone(sx, sy, targetX, targetY, L1, L2, bendDir = 1) {
  const dx = targetX - sx, dy = targetY - sy;
  const dist = clamp(Math.hypot(dx, dy), Math.abs(L1 - L2) + 2, L1 + L2 - 0.5);
  const baseAng = Math.atan2(dy, dx);
  const cosA = clamp((L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist), -1, 1);
  const ang1 = baseAng + bendDir * Math.acos(cosA);
  const ex = sx + Math.cos(ang1) * L1;
  const ey = sy + Math.sin(ang1) * L1;
  const ang2 = Math.atan2(targetY - ey, targetX - ex);
  const wx = ex + Math.cos(ang2) * L2;
  const wy = ey + Math.sin(ang2) * L2;
  return { ex, ey, wx, wy, handAng: ang2 };
}

function drawLimbSeg(ctx, x1, y1, x2, y2, thickness, fillCol, shadowCol, inkCol, inkW, rimCol = null, rimSide = 0) {
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = thickness + inkW * 2;
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

  ctx.strokeStyle = fillCol;
  ctx.lineWidth = thickness;
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

  ctx.save();
  ctx.strokeStyle = shadowCol;
  ctx.globalAlpha = 0.36;
  ctx.lineWidth = thickness * 0.34;
  ctx.beginPath(); ctx.moveTo(x1 + 2, y1 + thickness * 0.22); ctx.lineTo(x2 + 2, y2 + thickness * 0.20); ctx.stroke();
  ctx.restore();

  if (rimCol && rimSide !== 0) {
    ctx.save();
    ctx.strokeStyle = rimCol;
    ctx.globalAlpha = 0.52;
    ctx.lineWidth = 3.8;
    const off = (thickness / 2 - 2.5) * rimSide;
    ctx.beginPath(); ctx.moveTo(x1 + off, y1); ctx.lineTo(x2 + off, y2); ctx.stroke();
    ctx.restore();
  }
}

function drawHand(ctx, wx, wy, angle, P, inkW, scale = 1.0, flipY = 1) {
  ctx.save();
  ctx.translate(wx, wy);
  ctx.rotate(angle);
  ctx.scale(scale, scale * flipY);

  const p = new Path2D();
  p.moveTo(-2, -10);
  p.quadraticCurveTo(14, -18, 30, -15);
  p.quadraticCurveTo(42, -13, 52, -7);
  p.quadraticCurveTo(66, -3, 68, 4);
  p.quadraticCurveTo(66, 13, 54, 15);
  p.quadraticCurveTo(36, 18, 16, 17);
  p.quadraticCurveTo(0, 15, -2, 6);
  p.closePath();

  ctx.fillStyle = P.skin;
  ctx.fill(p);
  ctx.strokeStyle = P.ink;
  ctx.lineWidth = inkW * 0.85;
  ctx.stroke(p);

  ctx.strokeStyle = "rgba(32,24,22,0.44)";
  ctx.lineWidth = 1.9;
  ctx.beginPath();
  ctx.moveTo(46, -2); ctx.lineTo(62, 1);
  ctx.moveTo(45, 7); ctx.lineTo(58, 9);
  ctx.stroke();
  ctx.restore();
}

function buildFacePath(hw, hh, jawStyle) {
  const p = new Path2D();
  if (jawStyle === "soft_oval_diamond") {
    // Mira: softer tapered oval-diamond jawline
    p.moveTo(-hw * 0.94, -hh * 0.24);
    p.quadraticCurveTo(-hw * 0.96, -hh * 0.96, 0, -hh);
    p.quadraticCurveTo(hw * 0.96, -hh * 0.96, hw * 0.94, -hh * 0.24);
    p.quadraticCurveTo(hw * 0.94, hh * 0.34, hw * 0.56, hh * 0.72);
    p.quadraticCurveTo(hw * 0.16, hh * 1.02, 0, hh * 1.00);
    p.quadraticCurveTo(-hw * 0.16, hh * 1.02, -hw * 0.56, hh * 0.72);
    p.quadraticCurveTo(-hw * 0.94, hh * 0.34, -hw * 0.94, -hh * 0.24);
  } else if (jawStyle === "weathered_square") {
    // Demir: broader, heavier square jaw
    p.moveTo(-hw, -hh * 0.28);
    p.quadraticCurveTo(-hw * 0.98, -hh * 0.96, 0, -hh);
    p.quadraticCurveTo(hw * 0.98, -hh * 0.96, hw, -hh * 0.28);
    p.quadraticCurveTo(hw * 1.04, hh * 0.42, hw * 0.76, hh * 0.80);
    p.quadraticCurveTo(hw * 0.36, hh * 0.98, 0, hh * 0.96);
    p.quadraticCurveTo(-hw * 0.36, hh * 0.98, -hw * 0.76, hh * 0.80);
    p.quadraticCurveTo(-hw * 1.04, hh * 0.42, -hw, -hh * 0.28);
  } else {
    // Aras: sculpted lean young-adult jaw
    p.moveTo(-hw * 0.96, -hh * 0.26);
    p.quadraticCurveTo(-hw * 0.96, -hh * 0.96, 0, -hh);
    p.quadraticCurveTo(hw * 0.96, -hh * 0.96, hw * 0.96, -hh * 0.26);
    p.quadraticCurveTo(hw * 0.98, hh * 0.36, hw * 0.64, hh * 0.76);
    p.quadraticCurveTo(hw * 0.24, hh * 1.02, 0, hh * 0.98);
    p.quadraticCurveTo(-hw * 0.24, hh * 1.02, -hw * 0.64, hh * 0.76);
    p.quadraticCurveTo(-hw * 0.98, hh * 0.36, -hw * 0.96, -hh * 0.26);
  }
  p.closePath();
  return p;
}

function drawHairBack(ctx, hw, hh, style, P, inkW) {
  if (style !== "wavy_chestnut_bob") return;
  const backBob = new Path2D();
  backBob.moveTo(-hw * 1.18, -hh * 0.10);
  backBob.quadraticCurveTo(-hw * 1.32, hh * 0.56, -hw * 1.02, hh * 1.08);
  backBob.quadraticCurveTo(-hw * 0.58, hh * 1.16, 0, hh * 1.08);
  backBob.quadraticCurveTo(hw * 0.58, hh * 1.16, hw * 1.02, hh * 1.08);
  backBob.quadraticCurveTo(hw * 1.32, hh * 0.56, hw * 1.18, -hh * 0.10);
  backBob.closePath();
  ctx.fillStyle = P.hair;
  ctx.fill(backBob);
  ctx.strokeStyle = P.ink;
  ctx.lineWidth = inkW;
  ctx.stroke(backBob);
}

function drawHairFront(ctx, hw, hh, style, P, inkW, angle) {
  const hp = new Path2D();
  if (angle === "back") {
    if (style === "wavy_chestnut_bob") {
      hp.moveTo(-hw * 1.14, -hh * 0.14);
      hp.quadraticCurveTo(-hw * 1.12, -hh * 1.18, 0, -hh * 1.24);
      hp.quadraticCurveTo(hw * 1.12, -hh * 1.18, hw * 1.14, -hh * 0.14);
      hp.quadraticCurveTo(hw * 1.32, hh * 0.58, hw * 1.02, hh * 1.06);
      hp.quadraticCurveTo(hw * 0.45, hh * 1.16, 0, hh * 1.04);
      hp.quadraticCurveTo(-hw * 0.45, hh * 1.16, -hw * 1.02, hh * 1.06);
      hp.quadraticCurveTo(-hw * 1.32, hh * 0.58, -hw * 1.14, -hh * 0.14);
    } else if (style === "salt_pepper_swept_back") {
      hp.moveTo(-hw * 1.04, -hh * 0.08);
      hp.quadraticCurveTo(-hw * 1.06, -hh * 1.12, 0, -hh * 1.18);
      hp.quadraticCurveTo(hw * 1.06, -hh * 1.12, hw * 1.04, -hh * 0.08);
      hp.quadraticCurveTo(hw * 0.92, hh * 0.60, hw * 0.54, hh * 0.72);
      hp.lineTo(-hw * 0.54, hh * 0.72);
      hp.quadraticCurveTo(-hw * 0.92, hh * 0.60, -hw * 1.04, -hh * 0.08);
    } else {
      hp.moveTo(-hw * 1.06, -hh * 0.12);
      hp.quadraticCurveTo(-hw * 1.12, -hh * 1.16, 0, -hh * 1.22);
      hp.quadraticCurveTo(hw * 1.12, -hh * 1.16, hw * 1.06, -hh * 0.12);
      hp.quadraticCurveTo(hw * 0.94, hh * 0.62, hw * 0.52, hh * 0.74);
      hp.quadraticCurveTo(0, hh * 0.84, -hw * 0.52, hh * 0.74);
      hp.quadraticCurveTo(-hw * 0.94, hh * 0.62, -hw * 1.06, -hh * 0.12);
    }
    hp.closePath();
    ctx.fillStyle = P.hair;
    ctx.fill(hp);
    ctx.save(); ctx.clip(hp);
    ctx.strokeStyle = P.hair_highlight; ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(-hw * 0.42, -hh * 0.96); ctx.quadraticCurveTo(-hw * 0.18, -hh * 0.3, -hw * 0.24, hh * 0.50);
    ctx.moveTo(hw * 0.18, -hh * 1.02); ctx.quadraticCurveTo(hw * 0.34, -hh * 0.3, hw * 0.28, hh * 0.50);
    ctx.stroke();
    ctx.restore();
    ctx.strokeStyle = P.ink; ctx.lineWidth = inkW; ctx.stroke(hp);
    return;
  }

  if (style === "wavy_chestnut_bob") {
    hp.moveTo(-hw * 1.08, -hh * 0.06);
    hp.quadraticCurveTo(-hw * 1.12, -hh * 1.12, -hw * 0.18, -hh * 1.22);
    hp.quadraticCurveTo(hw * 0.82, -hh * 1.26, hw * 1.12, -hh * 0.22);
    // Side-swept wave leaving eyes & brows clearly readable
    hp.quadraticCurveTo(hw * 0.92, -hh * 0.46, hw * 0.56, -hh * 0.58);
    hp.quadraticCurveTo(hw * 0.14, -hh * 0.74, -hw * 0.36, -hh * 0.54);
    hp.quadraticCurveTo(-hw * 0.78, -hh * 0.38, -hw * 1.08, -hh * 0.06);
  } else if (style === "salt_pepper_swept_back") {
    // Slightly receding mature hairline swept neatly back
    hp.moveTo(-hw * 1.02, -hh * 0.14);
    hp.quadraticCurveTo(-hw * 1.06, -hh * 1.08, -hw * 0.10, -hh * 1.18);
    hp.quadraticCurveTo(hw * 0.92, -hh * 1.18, hw * 1.02, -hh * 0.14);
    hp.quadraticCurveTo(hw * 0.76, -hh * 0.52, hw * 0.52, -hh * 0.68);
    hp.quadraticCurveTo(0, -hh * 0.82, -hw * 0.54, -hh * 0.66);
    hp.quadraticCurveTo(-hw * 0.78, -hh * 0.52, -hw * 1.02, -hh * 0.14);
  } else {
    // Aras: signature tousled side-part dark hair with forehead tuft
    hp.moveTo(-hw * 1.04, -hh * 0.14);
    hp.quadraticCurveTo(-hw * 1.18, -hh * 0.92, -hw * 0.40, -hh * 1.26);
    hp.quadraticCurveTo(hw * 0.36, -hh * 1.38, hw * 0.96, -hh * 0.94);
    hp.quadraticCurveTo(hw * 1.20, -hh * 0.64, hw * 1.06, -hh * 0.24);
    hp.quadraticCurveTo(hw * 0.82, -hh * 0.58, hw * 0.50, -hh * 0.42);
    hp.quadraticCurveTo(hw * 0.30, -hh * 0.22, hw * 0.16, -hh * 0.48);
    hp.quadraticCurveTo(-hw * 0.22, -hh * 0.58, -hw * 0.56, -hh * 0.38);
    hp.quadraticCurveTo(-hw * 0.80, -hh * 0.40, -hw * 1.04, -hh * 0.14);
  }
  hp.closePath();

  ctx.fillStyle = P.hair;
  ctx.fill(hp);
  ctx.save(); ctx.clip(hp);
  // Warm crown sheen
  ctx.strokeStyle = P.rim_warm; ctx.globalAlpha = 0.46; ctx.lineWidth = 5.5;
  ctx.beginPath(); ctx.moveTo(-hw * 1.0, -hh * 0.34); ctx.quadraticCurveTo(-hw * 0.82, -hh * 1.06, -hw * 0.16, -hh * 1.22); ctx.stroke();
  // Strands / silver flecks for Demir
  ctx.globalAlpha = 1.0; ctx.strokeStyle = P.hair_highlight; ctx.lineWidth = style === "salt_pepper_swept_back" ? 3.2 : 2.3;
  ctx.beginPath();
  ctx.moveTo(-hw * 0.54, -hh * 1.06); ctx.quadraticCurveTo(-hw * 0.12, -hh * 0.84, hw * 0.24, -hh * 0.56);
  ctx.moveTo(-hw * 0.08, -hh * 1.18); ctx.quadraticCurveTo(hw * 0.34, -hh * 0.92, hw * 0.56, -hh * 0.56);
  if (style === "salt_pepper_swept_back") {
    ctx.moveTo(-hw * 0.88, -hh * 0.54); ctx.lineTo(-hw * 0.44, -hh * 0.98);
    ctx.moveTo(hw * 0.42, -hh * 1.02); ctx.lineTo(hw * 0.86, -hh * 0.52);
  }
  ctx.stroke();
  ctx.restore();
  ctx.strokeStyle = P.ink; ctx.lineWidth = inkW; ctx.stroke(hp);
}

function getExprParams(expr) {
  switch (expr) {
    case "happy":      return { browTilt: -0.06, browY: -4,  eyeH: 0.80, pupilScale: 1.04, mouth: "soft_smile",    cheekLift: true };
    case "sad":        return { browTilt: -0.34, browY: -2,  eyeH: 0.62, pupilScale: 0.94, mouth: "sad",           gazeOff: [0.0, 0.38] };
    case "surprised":  return { browTilt: 0.0,   browY: -12, eyeH: 1.24, pupilScale: 0.84, mouth: "parted_small",  gazeOff: [0.0, -0.10] };
    case "scared":     return { browTilt: -0.36, browY: -7,  eyeH: 1.18, pupilScale: 0.48, mouth: "scared_grimace",shadowBand: 0.34, tenseEyes: true };
    case "suspicious": return { browTilt: 0.28,  browY: 3,   eyeH: 0.50, pupilScale: 0.90, mouth: "slant_flat",    gazeOff: [0.60, 0.06], asymBrow: true };
    case "angry":      return { browTilt: 0.48,  browY: 5,   eyeH: 0.68, pupilScale: 0.82, mouth: "firm_frown",    shadowBand: 0.24 };
    case "uneasy":     return { browTilt: -0.22, browY: -4,  eyeH: 0.96, pupilScale: 0.70, mouth: "uneasy_wave",   gazeOff: [-0.56, 0.14], shadowBand: 0.16, tenseEyes: true };
    case "thoughtful": return { browTilt: 0.06,  browY: -2,  eyeH: 0.68, pupilScale: 0.96, mouth: "thought_line",  gazeOff: [0.48, -0.45], asymBrowSoft: true };
    default:           return { browTilt: 0.0,   browY: 0,   eyeH: 0.88, pupilScale: 0.96, mouth: "neutral" };
  }
}

function drawFaceFeatures(ctx, hw, hh, app, expr, P, opts = {}) {
  const ep = getExprParams(expr);
  const angle = opts.angle || "front";
  const gazeX = clamp((opts.gazeX ?? (ep.gazeOff ? ep.gazeOff[0] : 0)), -1, 1);
  const gazeY = clamp((opts.gazeY ?? (ep.gazeOff ? ep.gazeOff[1] : 0)), -1, 1);
  const blink = clamp(opts.blink || 0, 0, 1);
  const mouthOpen = clamp(opts.mouthOpen || 0, 0, 1);

  // Subtle shift for 3/4 or side angle
  const fx = angle === "side" ? hw * 0.42 : angle === "three_quarter" ? hw * 0.16 : 0;

  // Age lines (dignified, understated — NEVER cartoonish!)
  if (app.age_lines === "mature_forehead_and_under_eye") {
    ctx.strokeStyle = "rgba(68,52,44,0.34)";
    ctx.lineWidth = 1.9;
    ctx.beginPath();
    ctx.moveTo(fx - hw * 0.36, -hh * 0.56); ctx.quadraticCurveTo(fx, -hh * 0.60, fx + hw * 0.36, -hh * 0.56);
    ctx.moveTo(fx - hw * 0.28, -hh * 0.46); ctx.quadraticCurveTo(fx, -hh * 0.49, fx + hw * 0.28, -hh * 0.46);
    ctx.stroke();
  }

  // Trimmed salt-and-pepper beard for Demir
  if (app.facial_hair === "trimmed_salt_pepper_beard") {
    const bp = new Path2D();
    bp.moveTo(-hw * 0.88, hh * 0.18);
    bp.quadraticCurveTo(-hw * 0.90, hh * 0.78, -hw * 0.46, hh * 0.96);
    bp.quadraticCurveTo(0, hh * 1.06, hw * 0.46, hh * 0.96);
    bp.quadraticCurveTo(hw * 0.90, hh * 0.78, hw * 0.88, hh * 0.18);
    bp.quadraticCurveTo(hw * 0.60, hh * 0.56, fx + hw * 0.22, hh * 0.46);
    bp.quadraticCurveTo(fx, hh * 0.42, fx - hw * 0.22, hh * 0.46);
    bp.quadraticCurveTo(-hw * 0.60, hh * 0.56, -hw * 0.88, hh * 0.18);
    bp.closePath();
    ctx.save(); ctx.globalAlpha = 0.84; ctx.fillStyle = "#4A4B50"; ctx.fill(bp);
    // Subtle silver beard flecks
    ctx.strokeStyle = "rgba(210,214,220,0.28)"; ctx.lineWidth = 2.0;
    ctx.beginPath();
    ctx.moveTo(fx - hw * 0.24, hh * 0.74); ctx.lineTo(fx - hw * 0.18, hh * 0.90);
    ctx.moveTo(fx + hw * 0.18, hh * 0.76); ctx.lineTo(fx + hw * 0.24, hh * 0.90);
    ctx.stroke();
    ctx.restore();
  }

  // Eyes (two for front/3-4, one for strict side profile)
  const eyePairs = angle === "side" ? [[hw * 0.36, -hh * 0.06, hw * 0.18]] : [[fx - hw * 0.36, -hh * 0.06, hw * 0.21], [fx + hw * 0.34, -hh * 0.06, angle === "three_quarter" ? hw * 0.18 : hw * 0.21]];
  for (let i = 0; i < eyePairs.length; i++) {
    const [ex, ey, ew] = eyePairs[i];
    const eh = ew * 0.88 * ep.eyeH * (1 - blink * 0.88);
    // Upper eyelid crease
    ctx.strokeStyle = "rgba(32,24,24,0.40)"; ctx.lineWidth = 1.8;
    ctx.beginPath(); ctx.moveTo(ex - ew * 0.88, ey - ew * 0.95); ctx.quadraticCurveTo(ex, ey - ew * 1.24, ex + ew * 0.88, ey - ew * 0.90); ctx.stroke();

    if (blink > 0.75) {
      ctx.strokeStyle = P.ink; ctx.lineWidth = 3.4;
      ctx.beginPath(); ctx.moveTo(ex - ew, ey); ctx.quadraticCurveTo(ex, ey + 4, ex + ew, ey); ctx.stroke();
    } else {
      ctx.fillStyle = "#EAE4DC"; ctx.strokeStyle = P.ink; ctx.lineWidth = 2.3;
      ctx.beginPath(); ctx.ellipse(ex, ey, ew, Math.max(2, eh), 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#18151A";
      const pr = ew * 0.42 * ep.pupilScale;
      ctx.beginPath(); ctx.ellipse(ex + gazeX * ew * 0.34, ey + gazeY * eh * 0.24, pr, Math.min(eh * 0.88, pr * 1.08), 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = P.rim_cool; ctx.globalAlpha = 0.86;
      ctx.beginPath(); ctx.arc(ex + gazeX * ew * 0.34 + 1.8, ey + gazeY * eh * 0.24 - 1.8, 1.8, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1.0;
      ctx.strokeStyle = P.ink; ctx.lineWidth = 3.8;
      ctx.beginPath(); ctx.moveTo(ex - ew, ey - eh * 0.14); ctx.quadraticCurveTo(ex, ey - eh * 1.12, ex + ew, ey - eh * 0.16); ctx.stroke();
    }

    if (app.age_lines !== "minimal" || ep.tenseEyes) {
      ctx.strokeStyle = (app.age_lines === "mature_forehead_and_under_eye" || ep.tenseEyes) ? "rgba(62,46,40,0.52)" : "rgba(62,46,40,0.34)";
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(ex, ey + 3, ew * 0.90, Math.PI * 0.24, Math.PI * 0.78); ctx.stroke();
    }
    if (ep.cheekLift) {
      ctx.strokeStyle = "rgba(86,64,54,0.30)";
      ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.arc(ex, ey + ew * 0.95, ew * 0.72, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
    }

    // Eyebrows (inner edges drop for angry/suspicious, rise for sad/scared; asymmetric for suspicious/thoughtful!)
    const sideSign = i === 0 ? -1 : 1;
    let browTilt = ep.browTilt;
    let extraY = 0;
    if (ep.asymBrow && i === 1) { browTilt = -0.18; extraY = -8; } // one raised skeptical brow!
    if (ep.asymBrowSoft && i === 1) { browTilt = -0.12; extraY = -5; }
    const tilt = (angle === "side" ? 1 : -sideSign) * browTilt * 15;
    ctx.strokeStyle = P.brow;
    ctx.lineWidth = app.hair_style === "wavy_chestnut_bob" ? 3.8 : 4.8;
    const by = ey - ew * 1.28 + ep.browY + extraY;
    ctx.beginPath();
    ctx.moveTo(ex - ew * 1.05, by - tilt * 0.45);
    ctx.quadraticCurveTo(ex, by - 4, ex + ew * 1.05, by + tilt * 0.55);
    ctx.stroke();
  }

  // Nose bridge & tip
  ctx.strokeStyle = P.ink; ctx.lineWidth = 2.4;
  if (angle === "side") {
    ctx.beginPath(); ctx.moveTo(hw * 0.78, -hh * 0.08); ctx.lineTo(hw * 0.98, hh * 0.24); ctx.lineTo(hw * 0.74, hh * 0.30); ctx.stroke();
  } else {
    ctx.beginPath(); ctx.moveTo(fx + hw * 0.06, -hh * 0.04); ctx.quadraticCurveTo(fx + hw * 0.14, hh * 0.20, fx + hw * 0.04, hh * 0.30); ctx.quadraticCurveTo(fx - hw * 0.03, hh * 0.33, fx - hw * 0.08, hh * 0.29); ctx.stroke();
  }

  // Mouth (mature, restrained — distinct shapes for every emotion, ZERO comic giant "O" mouth!)
  const my = hh * 0.58;
  const mw = angle === "side" ? hw * 0.22 : hw * 0.28;
  ctx.strokeStyle = P.ink; ctx.lineWidth = 2.5;
  if (mouthOpen > 0.18 || ep.mouth === "parted_small") {
    const oh = mouthOpen > 0.18 ? 3 + mouthOpen * 6.5 : 4.8;
    ctx.fillStyle = "#3B2428";
    ctx.beginPath(); ctx.ellipse(fx, my, mw * 0.78, oh, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  } else if (ep.mouth === "scared_grimace") {
    ctx.fillStyle = "#3B2428";
    ctx.beginPath();
    ctx.roundRect(fx - mw * 0.95, my - 3.8, mw * 1.90, 7.6, 4);
    ctx.fill(); ctx.stroke();
    ctx.strokeStyle = "rgba(235,228,220,0.45)"; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(fx - mw * 0.75, my); ctx.lineTo(fx + mw * 0.75, my); ctx.stroke();
  } else if (ep.mouth === "uneasy_wave") {
    ctx.beginPath();
    ctx.moveTo(fx - mw * 0.92, my + 1);
    ctx.quadraticCurveTo(fx - mw * 0.45, my - 3.5, fx, my + 1);
    ctx.quadraticCurveTo(fx + mw * 0.45, my + 4.5, fx + mw * 0.92, my - 1);
    ctx.stroke();
  } else if (ep.mouth === "soft_smile") {
    ctx.beginPath(); ctx.moveTo(fx - mw * 1.05, my - 2); ctx.quadraticCurveTo(fx, my + 10, fx + mw * 1.05, my - 3); ctx.stroke();
  } else if (ep.mouth === "sad") {
    ctx.beginPath(); ctx.moveTo(fx - mw * 0.95, my + 6); ctx.quadraticCurveTo(fx, my - 7, fx + mw * 0.95, my + 6); ctx.stroke();
  } else if (ep.mouth === "firm_frown") {
    ctx.beginPath(); ctx.moveTo(fx - mw * 1.02, my + 4); ctx.quadraticCurveTo(fx, my - 4, fx + mw * 1.02, my + 4); ctx.stroke();
  } else if (ep.mouth === "slant_flat") {
    ctx.beginPath(); ctx.moveTo(fx - mw * 0.92, my + 3); ctx.lineTo(fx + mw * 0.92, my - 4); ctx.stroke();
  } else if (ep.mouth === "thought_line") {
    ctx.beginPath(); ctx.moveTo(fx - mw * 0.50, my + 1); ctx.quadraticCurveTo(fx + mw * 0.05, my - 2, fx + mw * 0.70, my); ctx.stroke();
  } else {
    ctx.beginPath(); ctx.moveTo(fx - mw * 0.88, my); ctx.lineTo(fx + mw * 0.88, my); ctx.stroke();
  }
}

export function drawCastCharacter(ctx, charData, opts = {}) {
  const { proportions: PR, appearance: AP } = charData;
  const P = AP.palette;
  const ax = opts.x ?? PR.anchor_x;
  const ay = opts.y ?? PR.anchor_y;
  const scale = opts.scale ?? 1.0;
  const angle = opts.angle || "front"; // front | three_quarter | side | back
  const expr = opts.emotion || "neutral";
  const pose = opts.pose || "standing"; // standing | seated | walking | talking | listening | reaching | startled
  const walkPhase = opts.walkPhase ?? 0.35;
  const breath = opts.breath ?? 0;
  const headTiltDeg = opts.headTiltDeg ?? (pose === "listening" ? 5 : pose === "startled" ? -4 : 0);
  const inkW = 3.2;

  const shW = angle === "side" ? PR.shoulder_half_w * 0.56 : angle === "three_quarter" ? PR.shoulder_half_w * 0.92 : PR.shoulder_half_w;
  const L1 = PR.upper_arm_len;
  const L2 = PR.forearm_len;
  const torsoTop = PR.torso_top_y + breath * 2.5;
  const torsoBot = PR.torso_bot_y;

  // Pose-specific body offsets & arm targets
  const seatDrop = pose === "seated" ? 105 : 0;
  const leanDeg = pose === "startled" ? -4.5 : pose === "listening" ? 3.5 : pose === "reaching" ? 5.0 : PR.posture_lean_deg;
  const bobY = pose === "walking" ? -Math.abs(Math.sin(walkPhase * Math.PI * 2)) * 8 : 0;

  ctx.save();
  ctx.translate(ax, ay + bobY);
  ctx.scale(scale, scale);

  // ── 1. Legs ──
  const hipY = -torsoBot + seatDrop * 0.45;
  if (pose === "seated") {
    drawLimbSeg(ctx, -shW * 0.36, hipY, -shW * 0.46, -110, 38, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, -shW * 0.46, -110, -shW * 0.44, -22, 34, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, shW * 0.36, hipY, shW * 0.46, -110, 38, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, shW * 0.46, -110, shW * 0.44, -22, 34, P.pants, "#0E1015", P.ink, inkW);
  } else if (pose === "walking") {
    const sw = Math.sin(walkPhase * Math.PI * 2) * (angle === "side" ? 58 : 26);
    drawLimbSeg(ctx, -shW * 0.30, hipY, -shW * 0.30 - sw * 0.6, -145, 38, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, -shW * 0.30 - sw * 0.6, -145, -shW * 0.30 - sw, -22, 34, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, shW * 0.30, hipY, shW * 0.30 + sw * 0.6, -145, 38, P.pants, "#0E1015", P.ink, inkW);
    drawLimbSeg(ctx, shW * 0.30 + sw * 0.6, -145, shW * 0.30 + sw, -22, 34, P.pants, "#0E1015", P.ink, inkW);
  } else {
    const spread = pose === "startled" ? 1.18 : 1.0;
    const lx = angle === "side" ? -8 : -shW * 0.38 * spread;
    const rx = angle === "side" ? 10 : shW * 0.38 * spread;
    drawLimbSeg(ctx, lx, hipY, lx, -22, 38, P.pants, "#0E1015", P.ink, inkW, P.rim_warm, angle === "side" ? 0 : -1);
    drawLimbSeg(ctx, rx, hipY, rx, -22, 38, P.pants, "#0E1015", P.ink, inkW, P.rim_cool, angle === "side" ? 0 : 1);
  }
  // Grounded shoes
  const footCoords = pose === "walking"
    ? [[-shW * 0.30 - Math.sin(walkPhase * Math.PI * 2) * (angle === "side" ? 58 : 26), -16], [shW * 0.30 + Math.sin(walkPhase * Math.PI * 2) * (angle === "side" ? 58 : 26), -16]]
    : angle === "side" ? [[0, -16]] : [[-shW * 0.40, -16], [shW * 0.40, -16]];
  for (const [fx, fy] of footCoords) {
    ctx.fillStyle = P.shoes; ctx.strokeStyle = P.ink; ctx.lineWidth = inkW * 0.85;
    ctx.beginPath(); ctx.ellipse(fx + (angle === "side" ? 12 : 0), fy, 28, 13, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  }

  // Apply gentle torso lean
  ctx.save();
  ctx.translate(0, seatDrop * 0.45);
  ctx.rotate(leanDeg * (Math.PI / 180) * 0.45);

  const lShX = angle === "side" ? 0 : -shW * 0.84;
  const rShX = angle === "side" ? 0 : shW * 0.84;
  const shY = -torsoTop + 28;

  // Arm IK targets (exact equal L1/L2 on BOTH arms — relaxed natural hang!)
  let lTgt = [lShX - 10, shY + (L1 + L2) * 0.975];
  let rTgt = [rShX + 10, shY + (L1 + L2) * 0.975];
  if (pose === "seated") {
    lTgt = [lShX - 8, shY + (L1 + L2) * 0.88]; rTgt = [rShX + 8, shY + (L1 + L2) * 0.88];
  } else if (pose === "walking") {
    const sw = Math.sin(walkPhase * Math.PI * 2) * 44;
    lTgt = [lShX - 6 + (angle === "side" ? sw : 0), shY + (L1 + L2) * 0.95];
    rTgt = [rShX + 6 - (angle === "side" ? sw : 0), shY + (L1 + L2) * 0.95];
  } else if (pose === "talking") {
    lTgt = [lShX - 8, shY + (L1 + L2) * 0.94];
    rTgt = [rShX + 38, shY + (L1 + L2) * 0.62];
  } else if (pose === "listening") {
    lTgt = [lShX - 4, shY + (L1 + L2) * 0.96];
    rTgt = [rShX + 32, shY + (L1 + L2) * 0.72];
  } else if (pose === "reaching") {
    lTgt = [lShX - 10, shY + (L1 + L2) * 0.95];
    rTgt = [rShX + (L1 + L2) * 0.72, shY + 26];
  } else if (pose === "startled") {
    lTgt = [lShX - 44, shY + (L1 + L2) * 0.66];
    rTgt = [rShX + 44, shY + (L1 + L2) * 0.66];
  }

  const lArm = solve2Bone(lShX, shY, lTgt[0], lTgt[1], L1, L2, 1);
  const rArm = solve2Bone(rShX, shY, rTgt[0], rTgt[1], L1, L2, -1);

  // Back arm drawn behind torso (for non-side views; side view draws near arm ON TOP of torso below!)
  if (angle !== "back" && angle !== "side") {
    drawLimbSeg(ctx, rShX, shY, rArm.ex, rArm.ey, 36, P.outer, P.outer_shadow, P.ink, inkW, P.rim_cool, 1);
    drawLimbSeg(ctx, rArm.ex, rArm.ey, rArm.wx, rArm.wy, 32, P.outer, P.outer_shadow, P.ink, inkW, P.rim_cool, 1);
    drawHand(ctx, rArm.wx, rArm.wy, rArm.handAng, P, inkW, PR.build === "slender_composed" ? 0.88 : PR.build === "broad_heavy_technician" ? 1.06 : 0.96, 1);
  }

  // ── 2. Torso (Path2D clipped — ZERO stray ink lines!) ──
  const tp = new Path2D();
  tp.moveTo(-shW * 1.04, -torsoTop + 56);
  tp.quadraticCurveTo(-shW, -torsoTop + 8, -shW * 0.42, -torsoTop);
  tp.lineTo(shW * 0.42, -torsoTop);
  tp.quadraticCurveTo(shW, -torsoTop + 8, shW * 1.04, -torsoTop + 56);
  tp.lineTo(shW * 0.92, -torsoBot);
  tp.lineTo(-shW * 0.92, -torsoBot);
  tp.closePath();

  ctx.fillStyle = P.outer;
  ctx.fill(tp);
  ctx.save(); ctx.clip(tp);

  if (angle !== "back") {
    // Inner shirt column (hidden cleanly on back view!)
    ctx.fillStyle = P.inner;
    const iw = shW * (angle === "side" ? 0.32 : 0.36);
    const ix = angle === "three_quarter" ? shW * 0.12 : 0;
    ctx.fillRect(ix - iw, -torsoTop, iw * 2, torsoTop - torsoBot);
    ctx.strokeStyle = P.ink; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.moveTo(ix - iw, -torsoTop); ctx.lineTo(ix - iw, -torsoBot); ctx.moveTo(ix + iw, -torsoTop); ctx.lineTo(ix + iw, -torsoBot); ctx.stroke();
    if (AP.chest_pocket && angle !== "side") {
      ctx.fillStyle = P.outer_shadow; ctx.globalAlpha = 0.42;
      ctx.fillRect(-shW * 0.78, -torsoTop + 88, 38, 42);
      ctx.globalAlpha = 1.0; ctx.strokeStyle = P.ink; ctx.lineWidth = 2.2;
      ctx.strokeRect(-shW * 0.78, -torsoTop + 88, 38, 42);
      ctx.beginPath(); ctx.moveTo(-shW * 0.78, -torsoTop + 102); ctx.lineTo(-shW * 0.78 + 38, -torsoTop + 102); ctx.stroke();
    }
  } else {
    // Clean back seam + shoulder yoke shadow (no copied front buttons!)
    ctx.fillStyle = P.outer_shadow; ctx.globalAlpha = 0.25;
    ctx.fillRect(-shW * 1.1, -torsoTop, shW * 2.2, 54);
    ctx.globalAlpha = 0.35; ctx.strokeStyle = P.ink; ctx.lineWidth = 2.2;
    ctx.beginPath(); ctx.moveTo(0, -torsoTop); ctx.lineTo(0, -torsoBot); ctx.stroke();
    ctx.globalAlpha = 1.0;
  }

  // Painterly hatching & dual rim lighting inside torso clip
  ctx.strokeStyle = "rgba(10,12,18,0.16)"; ctx.lineWidth = 1.5;
  for (let hx = 14; hx < shW * 1.1; hx += 9) { ctx.beginPath(); ctx.moveTo(hx, -torsoTop); ctx.lineTo(hx - 14, -torsoBot); ctx.stroke(); }
  const tg = ctx.createLinearGradient(-shW, 0, shW, 0);
  tg.addColorStop(0.0, "rgba(244,190,106,0.28)");
  tg.addColorStop(0.45, "rgba(0,0,0,0)");
  tg.addColorStop(1.0, "rgba(134,226,205,0.22)");
  ctx.fillStyle = tg; ctx.fillRect(-shW * 1.2, -torsoTop, shW * 2.4, torsoTop - torsoBot);
  ctx.restore();
  ctx.strokeStyle = P.ink; ctx.lineWidth = inkW; ctx.stroke(tp);

  // Back view clean collar & nape strip
  if (angle === "back") {
    ctx.fillStyle = P.skin_shadow; ctx.strokeStyle = P.ink; ctx.lineWidth = 2.4;
    ctx.beginPath(); ctx.rect(-18, -torsoTop - 22, 36, 26); ctx.fill(); ctx.stroke();
    ctx.fillStyle = P.outer;
    ctx.beginPath(); ctx.roundRect(-shW * 0.42, -torsoTop - 10, shW * 0.84, 20, 6); ctx.fill(); ctx.stroke();
  }

  // Front/left arm (drawn ON TOP of torso, including clean near arm in side profile!)
  drawLimbSeg(ctx, lShX, shY, lArm.ex, lArm.ey, 36, P.outer, P.outer_shadow, P.ink, inkW, P.rim_warm, -1);
  drawLimbSeg(ctx, lArm.ex, lArm.ey, lArm.wx, lArm.wy, 32, P.outer, P.outer_shadow, P.ink, inkW, P.rim_warm, -1);
  drawHand(ctx, lArm.wx, lArm.wy, lArm.handAng, P, inkW, PR.build === "slender_composed" ? 0.88 : PR.build === "broad_heavy_technician" ? 1.06 : 0.96, angle === "side" ? 1 : -1);
  if (angle === "back") {
    drawLimbSeg(ctx, rShX, shY, rArm.ex, rArm.ey, 36, P.outer, P.outer_shadow, P.ink, inkW, P.rim_cool, 1);
    drawLimbSeg(ctx, rArm.ex, rArm.ey, rArm.wx, rArm.wy, 32, P.outer, P.outer_shadow, P.ink, inkW, P.rim_cool, 1);
    drawHand(ctx, rArm.wx, rArm.wy, rArm.handAng, P, inkW, PR.build === "slender_composed" ? 0.88 : PR.build === "broad_heavy_technician" ? 1.06 : 0.96, 1);
  }

  // ── 3. Head ──
  const hw = PR.head_w;
  const hh = PR.head_h;
  ctx.save();
  ctx.translate(angle === "three_quarter" ? 6 : 0, -torsoTop - hh * 0.88);
  ctx.rotate(headTiltDeg * (Math.PI / 180));

  drawHairBack(ctx, hw, hh, AP.hair_style, P, inkW);

  // Ears
  const ears = angle === "side" ? [[-hw * 0.42, 6]] : angle === "three_quarter" ? [[-hw * 0.96, 6]] : [[-hw * 0.96, 6], [hw * 0.96, 6]];
  for (const [ex, ey] of ears) {
    ctx.fillStyle = P.skin; ctx.strokeStyle = P.ink; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.ellipse(ex, ey, 12, 18, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  }

  if (angle !== "back") {
    const fp = buildFacePath(hw, hh, PR.jaw_style);
    ctx.fillStyle = P.skin; ctx.fill(fp);
    ctx.save(); ctx.clip(fp);
    const fg = ctx.createLinearGradient(-hw, -hh * 0.2, hw, hh * 0.4);
    fg.addColorStop(0.0, "rgba(248,200,122,0.30)");
    fg.addColorStop(0.45, "rgba(0,0,0,0)");
    fg.addColorStop(1.0, "rgba(18,24,34,0.28)");
    ctx.fillStyle = fg; ctx.fillRect(-hw * 1.2, -hh * 1.2, hw * 2.4, hh * 2.4);
    const ep = getExprParams(expr);
    if (ep.shadowBand) {
      const sg = ctx.createLinearGradient(0, -hh * 0.8, 0, 0);
      sg.addColorStop(0, `rgba(10,12,20,${ep.shadowBand})`);
      sg.addColorStop(1, "rgba(10,12,20,0)");
      ctx.fillStyle = sg; ctx.fillRect(-hw * 1.2, -hh, hw * 2.4, hh);
    }
    ctx.restore();
    ctx.strokeStyle = P.ink; ctx.lineWidth = inkW; ctx.stroke(fp);
    drawFaceFeatures(ctx, hw, hh, AP, expr, P, opts);
  }

  drawHairFront(ctx, hw, hh, AP.hair_style, P, inkW, angle);

  ctx.restore(); // head
  ctx.restore(); // torso lean
  ctx.restore(); // root
}
