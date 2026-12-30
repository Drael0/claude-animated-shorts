/*
 * Bir Kat Yukarı — V5 Core Rig Engine (Episode 2+)
 * Reuses & locks ALL V1-V4.3 standards:
 *  - ZERO neck box/stub across ALL angles (front, 3/4, side, back)
 *  - Symmetric `( )` elbow bends, strict 1.0x constant arm length (NO akimbo / rubber limb)
 *  - `in_bed`: relaxed arms along sides, `sleep` outfit
 *  - `seated`: bent knees + forearms on armrestTopY
 *  - `back`: solid full hair circle + small ears + solid jacket back + collar turn
 *  - `uncanny_smile` / `terrified` / `waking_dazed` + emotion-aware lip-sync (NO comic "O" mouth)
 *  - Supersampled rim-light offscreen buffers (`_charBuf`, `_rimBuf`)
 *  - Turkish safe uppercase `.toLocaleUpperCase("tr-TR")` in `drawCleanCaption` (`i->İ`, `ı->I`)
 *  - Character appearance overrides (supports caretaker / vintage photo figures cleanly!)
 */
(function (global) {
  "use strict";

  const PALETTE = {
    ink: "#211824",
    skin: "#F0DAC0",
    skinShade: "#D8BC9E",
    hair: "#4A3224",
    hairDark: "#362217",
    jacket: "#2D6B75",
    jacketDark: "#1E4D55",
    jacketHi: "#3E848F",
    sleepTop: "#6F7F90",
    sleepDark: "#536272",
    sleepCollar: "#A0AEBC",
    tee: "#F3F1EA",
    pants: "#2C303D",
    shoe: "#1F1B22",
    warmLight: "#D9B45B",
    warmGlow: "#F3DC96",
    coldLight: "#6ACAE0",
    redGlow: "#FF4A3D",
    btnYellow: "#E5D9B6",
    panelMetal: "#C7A65E",
    // Caretaker (apartman görevlisi) palette
    ctVest: "#5A554A",
    ctVestDark: "#433F36",
    ctVestHi: "#706A5C",
    ctShirt: "#B9B2A2",
    ctHair: "#6E6A66",
    ctSkin: "#E0C3A4",
    ctPants: "#303136",
  };

  let _grainCanvas = null;
  function getGrainCanvas() {
    if (_grainCanvas) return _grainCanvas;
    const c = document.createElement("canvas");
    c.width = 180; c.height = 180;
    const g = c.getContext("2d");
    const img = g.createImageData(180, 180);
    let seed = 1337;
    const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
    for (let i = 0; i < img.data.length; i += 4) {
      const v = Math.floor(rand() * 255);
      img.data[i] = v; img.data[i + 1] = v; img.data[i + 2] = v; img.data[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    _grainCanvas = c;
    return c;
  }

  function roundedRectPath(ctx, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }

  const lerp = (a, b, t) => a + (b - a) * t;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  const EMOTIONS = {
    waking_dazed:  { browLiftL: 1.2,  browLiftR: 0.4,  browTiltL: -0.05, browTiltR: 0.04,  eyeScale: 0.62, pupilScale: 0.90, mouthCurve: -0.08, mouthOpen: 0.0,  tension: 0.0,  uncanny: 0.0, shadowBand: 0.0,  stress: 0.45 },
    calm:          { browLiftL: 0.8,  browLiftR: 0.8,  browTiltL: 0.02,  browTiltR: -0.02, eyeScale: 0.90, pupilScale: 1.00, mouthCurve: 0.0,   mouthOpen: 0.0,  tension: 0.0,  uncanny: 0.0, shadowBand: 0.0,  stress: 0.0  },
    neutral:       { browLiftL: 0.0,  browLiftR: 0.0,  browTiltL: 0.02,  browTiltR: -0.02, eyeScale: 1.00, pupilScale: 1.00, mouthCurve: 0.0,   mouthOpen: 0.0,  tension: 0.0,  uncanny: 0.0, shadowBand: 0.0,  stress: 0.0  },
    uncanny_smile: { browLiftL: -0.8, browLiftR: -0.8, browTiltL: -0.06, browTiltR: 0.06,  eyeScale: 1.08, pupilScale: 0.66, mouthCurve: 0.0,   mouthOpen: 0.0,  tension: 0.65, uncanny: 1.0, shadowBand: 0.34, stress: 0.30 },
    uneasy:        { browLiftL: -1.5, browLiftR: 3.0,  browTiltL: -0.10, browTiltR: -0.18, eyeScale: 0.96, pupilScale: 0.88, mouthCurve: -0.22, mouthOpen: 0.0,  tension: 0.30, uncanny: 0.0, shadowBand: 0.0,  stress: 0.20 },
    startled:      { browLiftL: 5.8,  browLiftR: 5.8,  browTiltL: -0.20, browTiltR: 0.20,  eyeScale: 1.22, pupilScale: 0.72, mouthCurve: -0.28, mouthOpen: 0.14, tension: 0.65, uncanny: 0.0, shadowBand: 0.0,  stress: 0.35 },
    terrified:     { browLiftL: 7.5,  browLiftR: 8.0,  browTiltL: -0.34, browTiltR: 0.34,  eyeScale: 1.32, pupilScale: 0.56, mouthCurve: -0.45, mouthOpen: 0.24, tension: 1.0,  uncanny: 0.0, shadowBand: 0.30, stress: 0.75 },
  };

  function lerpEmotion(fromName, toName, t) {
    const a = EMOTIONS[fromName] || EMOTIONS.neutral;
    const b = EMOTIONS[toName] || EMOTIONS.neutral;
    const e = 1 - Math.pow(1 - clamp(t, 0, 1), 3);
    const out = {};
    for (const k of Object.keys(a)) out[k] = lerp(a[k], b[k], e);
    return out;
  }

  function getWalkPose(phase) {
    const p = ((phase % 1) + 1) % 1;
    const a = p * Math.PI * 2;
    return {
      legSwing: Math.sin(a),
      bodyBob: -Math.abs(Math.sin(a)) * 4.8 + 2.0,
      armRad: -Math.sin(a) * (18 * Math.PI / 180),
      shoulderTilt: Math.sin(a) * 0.04,
      kneeL: Math.max(0, Math.cos(a)) * 8.5,
      kneeR: Math.max(0, -Math.cos(a)) * 8.5,
    };
  }

  function drawContactShadow(ctx, x, y, scale, opacity = 0.38) {
    ctx.save();
    for (const dx of [-14 * scale, 14 * scale]) {
      const rx = 18 * scale, ry = 5.5 * scale;
      const g = ctx.createRadialGradient(x + dx, y, 1, x + dx, y, rx);
      g.addColorStop(0, `rgba(14, 10, 20, ${opacity})`);
      g.addColorStop(0.6, `rgba(14, 10, 20, ${opacity * 0.5})`);
      g.addColorStop(1, "rgba(14, 10, 20, 0)");
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.ellipse(x + dx, y, rx, ry, 0, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  function drawSleevedArm(ctx, sx, sy, tx, ty, elbowSign, sleeveColor, sleeveDark, skinColor, isBack = false) {
    const L1 = 40, L2 = 38;
    const dx = tx - sx, dy = ty - sy;
    const maxD = L1 + L2 - 1.0;
    const d = clamp(Math.hypot(dx, dy), 16, maxD);
    const baseAng = Math.atan2(dy, dx);
    const cosA = clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1);
    const bendMag = clamp(Math.acos(cosA), 0.0, 0.12);
    const ex = sx + Math.cos(baseAng + bendMag * elbowSign) * L1;
    const ey = sy + Math.sin(baseAng + bendMag * elbowSign) * L1;
    const hx = sx + Math.cos(baseAng) * d;
    const hy = sy + Math.sin(baseAng) * d;

    ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 17.0;
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.lineTo(hx, hy); ctx.stroke();
    ctx.strokeStyle = isBack ? sleeveDark : sleeveColor; ctx.lineWidth = 11.0;
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.lineTo(hx, hy); ctx.stroke();
    ctx.fillStyle = skinColor; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.arc(hx, hy, 6.0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    return { hx, hy };
  }

  function drawPhoneInHand(ctx, hx, hy, facing = 1, glowColor = "#9BEBFF") {
    ctx.save(); ctx.translate(hx + facing * 3, hy - 8); ctx.rotate(facing * 0.14);
    roundedRectPath(ctx, -7, -13, 14, 24, 3);
    ctx.fillStyle = "#1B1E28"; ctx.fill(); ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2; ctx.stroke();
    ctx.fillStyle = glowColor; ctx.fillRect(-5, -10, 10, 17);
    ctx.restore();
  }

  function _drawCharacterGeometry(ctx, opts) {
    const {
      x = 0, y = 0, scale = 1.0,
      angle = "front", facing = 1,
      pose = "standing", // standing | walk | seated | in_bed
      outfit = "jacket", // jacket | sleep | vest | sweater
      emotion = "neutral", prevEmotion = null, emotionT = 1.0,
      blink = 0, gazeX = 0, gazeY = 0, breath = 0,
      walkPhase = null,
      heldProp = null,
      phoneGlow = "#9BEBFF",
      lipAmp = 0,
      headTilt = 0,
      armrestLocalY = null,
      // Optional identity overrides (for caretaker / vintage group figures)
      skinColor = null,
      hairColor = null,
      topColor = null,
      topDark = null,
      topHi = null,
      innerColor = null,
      pantsColor = null,
      mustache = false,
      hairStyle = "swept", // swept | parted
      handReachRight = null, // optional normalized short reach (strictly <= 1.0x!)
    } = opts;

    const isVest = outfit === "vest";
    const isSleep = outfit === "sleep";
    const skinCol = skinColor || (isVest ? PALETTE.ctSkin : PALETTE.skin);
    const hairCol = hairColor || (isVest ? PALETTE.ctHair : PALETTE.hair);
    const sleeveCol = topColor || (isSleep ? PALETTE.sleepTop : isVest ? PALETTE.ctShirt : PALETTE.jacket);
    const sleeveDark = topDark || (isSleep ? PALETTE.sleepDark : isVest ? "#918B7D" : PALETTE.jacketDark);
    const torsoCol = topColor || (isSleep ? PALETTE.sleepTop : isVest ? PALETTE.ctVest : PALETTE.jacket);
    const torsoDark = topDark || (isSleep ? PALETTE.sleepDark : isVest ? PALETTE.ctVestDark : PALETTE.jacketDark);
    const torsoHi = topHi || (isVest ? PALETTE.ctVestHi : PALETTE.jacketHi);
    const teeCol = innerColor || (isVest ? PALETTE.ctShirt : PALETTE.tee);
    const pantsCol = pantsColor || (isVest ? PALETTE.ctPants : PALETTE.pants);

    const em = prevEmotion ? lerpEmotion(prevEmotion, emotion, emotionT) : (EMOTIONS[emotion] || EMOTIONS.neutral);
    const wp = walkPhase !== null ? getWalkPose(walkPhase) : null;
    const bob = wp ? wp.bodyBob : breath * 1.1;
    const inkW = 3.2;

    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);

    const hipY = pose === "seated" ? -64 : pose === "in_bed" ? -60 : -74 + bob;
    const torsoH = pose === "in_bed" ? 78 : 92;
    const torsoTopY = hipY - torsoH;
    const torsoW = angle === "side" ? 50 : angle === "three_quarter" ? 66 : pose === "in_bed" ? 78 : 74;
    const headRX = angle === "side" ? 41 : 47;
    const headRY = 46;
    const headCX = angle === "side" ? facing * (0.08 * torsoW) : 0;
    const headCY = torsoTopY - (pose === "in_bed" ? 30 : 38);
    const effHeadTilt = headTilt !== 0 ? headTilt : (pose === "in_bed" ? -0.05 : 0);
    const hw = torsoW / 2, hh = torsoH / 2;
    const shoulderY = torsoTopY + (pose === "in_bed" ? 20 : 18) + (wp ? wp.shoulderTilt * 14 : 0);

    // ─── LEGS & SHOES ───
    if (pose === "in_bed") {
      // Hidden under L5 curved blanket
    } else if (pose === "seated") {
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      for (const side of [-1, 1]) {
        const hx = side * 16, kneeX = side * 26, kneeY = hipY + 14;
        ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 15;
        ctx.beginPath(); ctx.moveTo(hx, hipY); ctx.lineTo(kneeX, kneeY); ctx.lineTo(kneeX, -5); ctx.stroke();
        ctx.strokeStyle = pantsCol; ctx.lineWidth = 8.5;
        ctx.beginPath(); ctx.moveTo(hx, hipY); ctx.lineTo(kneeX, kneeY); ctx.lineTo(kneeX, -5); ctx.stroke();
        ctx.fillStyle = PALETTE.shoe; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.ellipse(kneeX + side * 4, -3.5, 13, 5.8, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
    } else {
      ctx.lineCap = "round";
      const legSpread = angle === "side" ? 5 : 15;
      const lSwing = wp ? wp.legSwing * 18 : 0, rSwing = wp ? -wp.legSwing * 18 : 0;
      const lLift = wp ? wp.kneeL : 0, rLift = wp ? wp.kneeR : 0;
      const drawLeg = (hx, fx, fy, dark) => {
        ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 13.5;
        ctx.beginPath(); ctx.moveTo(hx, hipY - 4); ctx.quadraticCurveTo((hx + fx) / 2 + (angle === "side" ? facing * 3 : 0), (hipY + fy) / 2 - (fy < 0 ? 4 : 0), fx, fy - 4); ctx.stroke();
        ctx.strokeStyle = dark ? "#222531" : pantsCol; ctx.lineWidth = 7.5;
        ctx.beginPath(); ctx.moveTo(hx, hipY - 4); ctx.quadraticCurveTo((hx + fx) / 2 + (angle === "side" ? facing * 3 : 0), (hipY + fy) / 2 - (fy < 0 ? 4 : 0), fx, fy - 4); ctx.stroke();
        ctx.fillStyle = PALETTE.shoe; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.6;
        const dir = angle === "back" ? 0 : angle === "front" ? (hx < 0 ? -4 : 4) : facing * 8;
        ctx.beginPath(); ctx.ellipse(fx + dir * 0.6, fy - 3.5, 11.5, 5.5, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      };
      drawLeg(-legSpread, -legSpread + lSwing, -lLift, false);
      drawLeg(legSpread, legSpread + rSwing, -rLift, angle === "side");
    }

    // ─── BACK / LEFT ARM ───
    const armLenSide = 60;
    const armTargetFromSwing = (angRad) => ({ x: Math.sin(angRad) * armLenSide, y: shoulderY + Math.cos(angRad) * armLenSide });
    const leftHoldPhone = heldProp === "phone" && angle !== "back" && angle !== "side";

    if (angle === "side") {
      const bt = wp ? armTargetFromSwing(-wp.armRad) : { x: 8, y: shoulderY + armLenSide };
      drawSleevedArm(ctx, 0, shoulderY, bt.x, bt.y, facing * 0.25, sleeveCol, sleeveDark, skinCol, true);
    } else if (pose === "in_bed") {
      drawSleevedArm(ctx, -hw * 0.78, shoulderY + 6, -hw - 10, shoulderY + 46, +0.4, sleeveCol, sleeveDark, skinCol, false);
    } else if (angle === "front" || angle === "back") {
      const lt = pose === "seated"
        ? { x: -hw - 22, y: armrestLocalY !== null ? armrestLocalY : shoulderY + 38 }
        : leftHoldPhone
        ? { x: -hw - 24, y: shoulderY + 26 }
        : { x: -hw - 12, y: shoulderY + 60 };
      const lh = drawSleevedArm(ctx, -hw * 0.84, shoulderY, lt.x, lt.y, +1, sleeveCol, sleeveDark, skinCol, false);
      if (leftHoldPhone) drawPhoneInHand(ctx, lh.hx, lh.hy, -1, phoneGlow);
    }

    // ─── TORSO ───
    ctx.save();
    ctx.translate(0, torsoTopY + hh);
    if (wp) ctx.rotate(wp.shoulderTilt * 0.45);
    const drawTorsoPath = () => {
      ctx.beginPath();
      ctx.moveTo(-hw * 0.80, -hh + 6);
      ctx.quadraticCurveTo(0, -hh - 5, hw * 0.80, -hh + 6);
      ctx.quadraticCurveTo(hw * 1.05, 0, hw * 0.78, hh - 6);
      ctx.quadraticCurveTo(0, hh + 6, -hw * 0.78, hh - 6);
      ctx.quadraticCurveTo(-hw * 1.05, 0, -hw * 0.80, -hh + 6);
      ctx.closePath();
    };
    if (angle === "back") {
      drawTorsoPath(); ctx.fillStyle = torsoDark; ctx.fill();
      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW; ctx.stroke();
      ctx.fillStyle = isSleep ? PALETTE.sleepCollar : torsoCol; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(-16, -hh + 2); ctx.quadraticCurveTo(0, -hh - 4, 16, -hh + 2); ctx.lineTo(14, -hh + 11); ctx.quadraticCurveTo(0, -hh + 7, -14, -hh + 11); ctx.closePath(); ctx.fill(); ctx.stroke();
    } else if (isSleep || outfit === "sweater") {
      drawTorsoPath(); ctx.fillStyle = torsoCol; ctx.fill();
      ctx.fillStyle = isSleep ? PALETTE.sleepCollar : torsoDark;
      ctx.beginPath(); ctx.ellipse(0, -hh + 8, 16, 7, 0, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.2; ctx.stroke();
      drawTorsoPath(); ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW; ctx.stroke();
    } else {
      drawTorsoPath(); ctx.fillStyle = torsoCol; ctx.fill();
      ctx.save(); ctx.clip();
      const teeCX = angle === "side" ? facing * hw * 0.44 : angle === "three_quarter" ? facing * hw * 0.22 : 0;
      const teeW = angle === "side" ? 13 : angle === "three_quarter" ? 20 : 22;
      ctx.fillStyle = teeCol; ctx.fillRect(teeCX - teeW / 2, -hh - 4, teeW, torsoH + 10);
      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.2;
      ctx.beginPath(); ctx.moveTo(teeCX - teeW / 2, -hh + 4); ctx.lineTo(teeCX - teeW / 2, hh + 2); ctx.moveTo(teeCX + teeW / 2, -hh + 4); ctx.lineTo(teeCX + teeW / 2, hh + 2); ctx.stroke();
      if (angle !== "side") {
        ctx.fillStyle = torsoHi;
        for (const s of [-1, 1]) {
          ctx.beginPath(); ctx.moveTo(teeCX + s * (teeW / 2 + 2), -hh + 1); ctx.lineTo(teeCX + s * (teeW / 2 + 14), -hh + 12); ctx.lineTo(teeCX + s * (teeW / 2 + 5), -hh + 28); ctx.lineTo(teeCX + s * (teeW / 2), -hh + 16); ctx.closePath(); ctx.fill(); ctx.stroke();
        }
      }
      ctx.restore();
      drawTorsoPath(); ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW; ctx.stroke();
    }
    ctx.restore();

    // ─── RIGHT ARM (SYMMETRIC `( )`, strictly <= 1.0x!) ───
    if (angle === "side") {
      const ft = wp ? armTargetFromSwing(wp.armRad) : { x: -4, y: shoulderY + armLenSide };
      drawSleevedArm(ctx, 0, shoulderY, ft.x, ft.y, -facing * 0.25, sleeveCol, sleeveDark, skinCol, false);
    } else if (angle === "three_quarter") {
      drawSleevedArm(ctx, -facing * hw * 0.72, shoulderY, -facing * (hw + 12), shoulderY + 58, +facing, sleeveCol, sleeveDark, skinCol, false);
      const rt = handReachRight ? handReachRight : { x: facing * (hw + 12), y: shoulderY + 58 };
      const rh = drawSleevedArm(ctx, facing * hw * 0.62, shoulderY, rt.x, rt.y, -facing, sleeveCol, sleeveDark, skinCol, false);
      if (heldProp === "phone" && !leftHoldPhone) drawPhoneInHand(ctx, rh.hx, rh.hy, facing, phoneGlow);
    } else if (pose === "in_bed") {
      const rt = heldProp === "phone" ? { x: hw + 12, y: shoulderY + 22 } : { x: hw + 10, y: shoulderY + 46 };
      const rh = drawSleevedArm(ctx, hw * 0.78, shoulderY + 6, rt.x, rt.y, -0.4, sleeveCol, sleeveDark, skinCol, false);
      if (heldProp === "phone") drawPhoneInHand(ctx, rh.hx, rh.hy, 1, phoneGlow);
    } else {
      const rt = handReachRight ? handReachRight : (pose === "seated"
        ? { x: hw + 22, y: armrestLocalY !== null ? armrestLocalY : shoulderY + 38 }
        : { x: hw + 12, y: shoulderY + 60 });
      drawSleevedArm(ctx, hw * 0.84, shoulderY, rt.x, rt.y, -1, sleeveCol, sleeveDark, skinCol, false);
    }

    // ─── HEAD (NO neck stub on ANY angle!) ───
    ctx.save();
    ctx.translate(headCX, headCY);
    ctx.rotate(effHeadTilt + (wp ? wp.shoulderTilt * 0.22 : 0));

    // Ears
    ctx.fillStyle = skinCol; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.8;
    if (angle === "front" || angle === "back") { for (const s of [-1, 1]) { ctx.beginPath(); ctx.arc(s * (headRX - 1), 6, 8.2, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); } }
    else if (angle === "three_quarter") { ctx.beginPath(); ctx.arc(-facing * (headRX - 3), 6, 8.2, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
    else { ctx.beginPath(); ctx.arc(-facing * 6, 8, 7.8, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }

    if (angle === "back") {
      ctx.beginPath(); ctx.ellipse(0, 0, headRX, headRY, 0, 0, Math.PI * 2);
      ctx.fillStyle = hairCol; ctx.fill();
      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW; ctx.stroke();
    } else {
      ctx.beginPath(); ctx.ellipse(0, 0, headRX, headRY, 0, 0, Math.PI * 2);
      ctx.fillStyle = skinCol; ctx.fill();

      // Head-clipped multiply brow shadow band
      if (em.shadowBand > 0.04) {
        ctx.save();
        ctx.clip();
        ctx.globalCompositeOperation = "multiply";
        const sg = ctx.createLinearGradient(0, -headRY, 0, 12);
        sg.addColorStop(0, `rgba(18, 22, 38, ${em.shadowBand})`);
        sg.addColorStop(0.85, `rgba(18, 22, 38, ${em.shadowBand * 0.72})`);
        sg.addColorStop(1, "rgba(18, 22, 38, 0)");
        ctx.fillStyle = sg;
        ctx.fillRect(-headRX - 4, -headRY - 4, headRX * 2 + 8, headRY + 20);
        ctx.restore();
      }

      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW;
      ctx.beginPath(); ctx.ellipse(0, 0, headRX, headRY, 0, 0, Math.PI * 2); ctx.stroke();

      // Hair
      ctx.fillStyle = hairCol; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = inkW;
      ctx.beginPath();
      if (hairStyle === "parted") {
        // Neat side-parted hair for caretaker / period figures
        ctx.moveTo(-headRX * 0.96, -4);
        ctx.quadraticCurveTo(-headRX * 1.0, -headRY * 1.0, 0, -headRY * 1.02);
        ctx.quadraticCurveTo(headRX * 1.0, -headRY * 0.98, headRX * 0.96, -6);
        ctx.quadraticCurveTo(headRX * 0.45, -24, -headRX * 0.25, -26);
        ctx.quadraticCurveTo(-headRX * 0.72, -16, -headRX * 0.96, -4);
        ctx.closePath();
      } else if (angle === "side") {
        ctx.moveTo(-facing * headRX * 0.96, 6); ctx.quadraticCurveTo(-facing * headRX * 1.04, -headRY * 1.04, 0, -headRY * 1.02);
        ctx.quadraticCurveTo(facing * headRX * 1.08, -headRY * 0.95, facing * (headRX + 8), -26);
        ctx.quadraticCurveTo(facing * headRX * 0.35, -18, -facing * 2, -22); ctx.quadraticCurveTo(-facing * 12, -16, -facing * 18, 8); ctx.closePath();
      } else {
        const shift = angle === "three_quarter" ? facing * 5 : 0;
        ctx.moveTo(-headRX * 0.96, -8); ctx.quadraticCurveTo(-headRX * 1.02, -headRY * 1.02, shift, -headRY * 1.06);
        ctx.quadraticCurveTo(headRX * 0.86, -headRY * 1.06, headRX * 1.12, -31);
        ctx.quadraticCurveTo(headRX * 0.88, -14, headRX * 0.60, -18); ctx.quadraticCurveTo(shift + 4, -22, -headRX * 0.72, -14);
        ctx.quadraticCurveTo(-headRX * 0.90, -14, -headRX * 0.96, -8); ctx.closePath();
      }
      ctx.fill(); ctx.stroke();

      const faceCX = angle === "side" ? facing * 17 : angle === "three_quarter" ? facing * 11 : 0;
      const eyeSpacing = angle === "side" ? 0 : angle === "three_quarter" ? 13 : 15;
      const eyeY = 2, gX = clamp(gazeX, -1, 1) * 3.5, gY = clamp(gazeY, -1, 1) * 2.2;
      const eyeH = Math.max(1.2, 8.2 * em.eyeScale * (1 - blink));
      const eyeW = 5.6;

      const drawEye = (ex) => {
        if (blink > 0.72) {
          ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.6;
          ctx.beginPath(); ctx.moveTo(ex - 6, eyeY); ctx.quadraticCurveTo(ex, eyeY + 2, ex + 6, eyeY); ctx.stroke(); return;
        }
        if (em.tension > 0.45) {
          ctx.fillStyle = "#F4F0E8"; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.2;
          ctx.beginPath(); ctx.ellipse(ex, eyeY, eyeW + 2.0, eyeH + 1.4, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          ctx.fillStyle = PALETTE.ink;
          ctx.beginPath(); ctx.arc(ex + gX, eyeY + gY, Math.max(1.8, 3.6 * em.pupilScale), 0, Math.PI * 2); ctx.fill();
        } else {
          ctx.fillStyle = PALETTE.ink;
          ctx.beginPath(); ctx.ellipse(ex + gX * 0.75, eyeY + gY * 0.65, eyeW * 0.92, eyeH * 0.92, 0, 0, Math.PI * 2); ctx.fill();
        }
        if (em.stress > 0.15 && angle !== "side") {
          ctx.strokeStyle = `rgba(38, 28, 34, ${em.stress * 0.42})`; ctx.lineWidth = 1.6;
          ctx.beginPath(); ctx.moveTo(ex - 5, eyeY + eyeH + 3.5); ctx.quadraticCurveTo(ex, eyeY + eyeH + 5.2, ex + 5, eyeY + eyeH + 3.5); ctx.stroke();
        }
      };
      if (angle === "side") drawEye(faceCX + facing * 4);
      else { drawEye(faceCX - eyeSpacing); drawEye(faceCX + eyeSpacing); }

      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 3.0; ctx.lineCap = "round";
      const by = -10.5;
      if (angle === "side") {
        ctx.beginPath(); ctx.moveTo(faceCX - 4, by - em.browLiftL * 0.5); ctx.quadraticCurveTo(faceCX + facing * 4, by - 3.5 - em.browLiftL * 0.5, faceCX + facing * 12, by - em.browLiftR * 0.4); ctx.stroke();
      } else {
        ctx.beginPath(); ctx.moveTo(faceCX - eyeSpacing - 9, by - em.browLiftL * 0.55 + em.browTiltL * 8); ctx.quadraticCurveTo(faceCX - eyeSpacing, by - 3.6 - em.browLiftL * 0.65, faceCX - eyeSpacing + 9, by - em.browLiftL * 0.55 - em.browTiltL * 8); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(faceCX + eyeSpacing - 9, by - em.browLiftR * 0.55 - em.browTiltR * 8); ctx.quadraticCurveTo(faceCX + eyeSpacing, by - 3.6 - em.browLiftR * 0.65, faceCX + eyeSpacing + 9, by - em.browLiftR * 0.55 + em.browTiltR * 8); ctx.stroke();
      }

      // Optional caretaker mustache (sits cleanly above mouth)
      if (mustache && angle !== "back") {
        ctx.fillStyle = hairCol; ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.moveTo(faceCX - 13, 15.5);
        ctx.quadraticCurveTo(faceCX, 10.5, faceCX + 13, 15.5);
        ctx.quadraticCurveTo(faceCX + 5, 19.0, faceCX, 16.5);
        ctx.quadraticCurveTo(faceCX - 5, 19.0, faceCX - 13, 15.5);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }

      // Emotion-aware lip-sync (NO comic big round "O" mouth!)
      const my = mustache ? 24.5 : 22.5;
      ctx.strokeStyle = PALETTE.ink; ctx.lineWidth = 2.4;
      if (em.uncanny > 0.25) {
        const w = lerp(11, 17, em.uncanny);
        const drop = lerp(1, 6.2, em.uncanny);
        if (lipAmp > 0.36) {
          ctx.fillStyle = "#3A1C20";
          ctx.beginPath(); ctx.moveTo(faceCX - w, my - 1.5); ctx.quadraticCurveTo(faceCX, my + drop + 4.8, faceCX + w, my - 1.5); ctx.quadraticCurveTo(faceCX, my + drop - 1.8, faceCX - w, my - 1.5); ctx.closePath(); ctx.fill(); ctx.stroke();
        } else if (lipAmp > 0.16) {
          ctx.fillStyle = "#3A1C20";
          ctx.beginPath(); ctx.moveTo(faceCX - w, my - 1.5); ctx.quadraticCurveTo(faceCX, my + drop + 2.5, faceCX + w, my - 1.5); ctx.quadraticCurveTo(faceCX, my + drop - 0.6, faceCX - w, my - 1.5); ctx.closePath(); ctx.fill(); ctx.stroke();
        } else {
          ctx.beginPath(); ctx.moveTo(faceCX - w, my - 1.5); ctx.quadraticCurveTo(faceCX, my + drop, faceCX + w, my - 1.5); ctx.stroke();
        }
      } else if (lipAmp > 0.08) {
        if (lipAmp > 0.40) {
          ctx.fillStyle = "#3E1E22";
          ctx.beginPath(); ctx.ellipse(faceCX, my + 1, 9.4, 3.1, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        } else if (lipAmp > 0.18) {
          ctx.fillStyle = "#3E1E22";
          ctx.beginPath(); ctx.ellipse(faceCX, my + 0.5, 8.6, 1.8, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        } else {
          ctx.beginPath(); ctx.moveTo(faceCX - 9.2, my); ctx.lineTo(faceCX + 9.2, my); ctx.stroke();
        }
      } else if (em.mouthOpen > 0.14) {
        ctx.fillStyle = "#3A1C20";
        const mw = angle === "side" ? 6.5 : 9.2;
        ctx.beginPath(); ctx.ellipse(faceCX, my + 1.2, mw, 2.8, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      } else {
        const curve = em.mouthCurve * 6.5;
        ctx.beginPath(); ctx.moveTo(faceCX - 9.5, my - curve * 0.2); ctx.quadraticCurveTo(faceCX, my + curve, faceCX + 9.5, my - curve * 0.2); ctx.stroke();
      }
    }
    ctx.restore();
    ctx.restore();
  }

  let _charBuf = null;
  let _rimBuf = null;
  function drawCharacter(ctx, opts) {
    const rimSide = opts.rimSide || 0;
    if (rimSide === 0) { _drawCharacterGeometry(ctx, opts); return; }
    const sc = opts.scale || 1;
    const m = ctx.getTransform ? ctx.getTransform() : { a: 1, b: 0 };
    const zoomScale = Math.hypot(m.a, m.b) || 1;
    const ss = Math.max(1.5, Math.min(3.0, zoomScale * 1.15));
    const logW = Math.max(360, Math.ceil(320 * sc));
    const logH = Math.max(420, Math.ceil(340 * sc));
    const physW = Math.ceil(logW * ss);
    const physH = Math.ceil(logH * ss);
    if (!_charBuf || _charBuf.width < physW || _charBuf.height < physH) {
      _charBuf = document.createElement("canvas");
      _charBuf.width = Math.max(physW, 720);
      _charBuf.height = Math.max(physH, 840);
    }
    if (!_rimBuf || _rimBuf.width !== _charBuf.width || _rimBuf.height !== _charBuf.height) {
      _rimBuf = document.createElement("canvas");
      _rimBuf.width = _charBuf.width;
      _rimBuf.height = _charBuf.height;
    }
    const mc = _charBuf.getContext("2d");
    mc.save(); mc.setTransform(1, 0, 0, 1, 0, 0); mc.clearRect(0, 0, _charBuf.width, _charBuf.height); mc.scale(ss, ss);
    const ax = logW / 2, ay = logH - 28;
    _drawCharacterGeometry(mc, { ...opts, x: ax, y: ay });
    mc.restore();

    const rc = _rimBuf.getContext("2d");
    rc.save(); rc.setTransform(1, 0, 0, 1, 0, 0); rc.clearRect(0, 0, _rimBuf.width, _rimBuf.height);
    rc.globalCompositeOperation = "source-over"; rc.drawImage(_charBuf, 0, 0);
    rc.globalCompositeOperation = "source-in"; rc.fillStyle = opts.rimColor || PALETTE.coldLight; rc.fillRect(0, 0, _rimBuf.width, _rimBuf.height);
    rc.globalCompositeOperation = "destination-out"; rc.drawImage(_charBuf, -rimSide * (opts.rimWidth || 3.2) * ss, 0);
    rc.restore();

    mc.save(); mc.setTransform(1, 0, 0, 1, 0, 0); mc.globalCompositeOperation = "source-atop";
    mc.globalAlpha = opts.rimAlpha !== undefined ? opts.rimAlpha : 0.42; mc.drawImage(_rimBuf, 0, 0);
    mc.restore();

    ctx.drawImage(_charBuf, 0, 0, physW, physH, opts.x - ax, opts.y - ay, logW, logH);
  }

  function drawAtmosphere(ctx, w, h, frame, opts = {}) {
    const { grainOpacity = 0.042, vignetteOpacity = 0.30, dustCones = [], dustCount = 7, flicker = 0, eerieMood = false } = opts;
    for (const cone of dustCones) {
      ctx.save(); ctx.beginPath(); ctx.rect(cone.x, cone.y, cone.w, cone.h); ctx.clip();
      for (let i = 0; i < Math.min(8, Math.max(5, dustCount)); i++) {
        const seed = i * 97.13;
        const px = cone.x + ((Math.sin(seed + frame * 0.011) * 0.5 + 0.5) * cone.w);
        const py = cone.y + ((seed * 0.37 + frame * 0.18) % cone.h);
        ctx.fillStyle = cone.color || "rgba(243,220,150,0.28)";
        ctx.globalAlpha = 0.22 + 0.14 * Math.sin(frame * 0.05 + i);
        ctx.beginPath(); ctx.arc(px, py, 1.1 + (i % 3) * 0.55, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }
    if (eerieMood) {
      const eg = ctx.createRadialGradient(w * 0.5, h * 0.38, w * 0.22, w * 0.5, h * 0.48, h * 0.68);
      eg.addColorStop(0, "rgba(0,0,0,0)"); eg.addColorStop(1, "rgba(10,8,14,0.38)");
      ctx.fillStyle = eg; ctx.fillRect(0, 0, w, h);
    } else if (vignetteOpacity > 0) {
      const vg = ctx.createRadialGradient(w / 2, h * 0.46, Math.min(w, h) * 0.36, w / 2, h * 0.5, Math.max(w, h) * 0.72);
      vg.addColorStop(0, "rgba(12,10,18,0)"); vg.addColorStop(1, `rgba(12,10,18,${vignetteOpacity})`);
      ctx.fillStyle = vg; ctx.fillRect(0, 0, w, h);
    }
    if (grainOpacity > 0) {
      const g = getGrainCanvas();
      ctx.save(); ctx.globalAlpha = grainOpacity; ctx.globalCompositeOperation = "overlay";
      const ox = (frame * 37) % 180, oy = (frame * 53) % 180;
      for (let gx = -ox; gx < w; gx += 180) for (let gy = -oy; gy < h; gy += 180) ctx.drawImage(g, gx, gy);
      ctx.restore();
    }
    if (flicker > 0.01) { ctx.fillStyle = `rgba(12,10,18,${Math.min(0.42, flicker * 0.42)})`; ctx.fillRect(0, 0, w, h); }
  }

  // Strict Turkish safe uppercase (i -> İ, ı -> I) + explicit textAlign = "left"
  function trUpper(s) {
    return String(s || "").toLocaleUpperCase("tr-TR");
  }

  function drawCleanCaption(ctx, w, h, cap, currentTime) {
    if (!cap || !cap.words || !cap.words.length) return;
    const words = cap.words;
    let fontSize = Math.round(w * 0.056);
    ctx.save(); ctx.font = `900 ${fontSize}px "DejaVu Sans", sans-serif`; ctx.textAlign = "left"; ctx.textBaseline = "middle";
    let spaceW = ctx.measureText(" ").width;
    let widths = words.map((wd) => ctx.measureText(trUpper(wd.word)).width);
    let totalW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, words.length - 1);
    const safeW = w * 0.84;
    let lines = [];
    if (totalW <= safeW || words.length <= 2) {
      lines = [{ items: words.map((wd, i) => ({ ...wd, mw: widths[i] })), lw: totalW }];
    } else {
      const mid = Math.ceil(words.length / 2);
      const l1 = words.slice(0, mid).map((wd, i) => ({ ...wd, mw: widths[i] }));
      const l2 = words.slice(mid).map((wd, i) => ({ ...wd, mw: widths[mid + i] }));
      lines = [
        { items: l1, lw: l1.reduce((s, a) => s + a.mw, 0) + spaceW * (l1.length - 1) },
        { items: l2, lw: l2.reduce((s, a) => s + a.mw, 0) + spaceW * (l2.length - 1) },
      ];
    }
    const maxLW = Math.max(...lines.map((l) => l.lw));
    if (maxLW > safeW) {
      fontSize = Math.max(18, Math.floor(fontSize * (safeW / maxLW)));
      ctx.font = `900 ${fontSize}px "DejaVu Sans", sans-serif`;
      spaceW = ctx.measureText(" ").width;
      lines = lines.map((l) => {
        const items = l.items.map((it) => ({ ...it, mw: ctx.measureText(trUpper(it.word)).width }));
        return { items, lw: items.reduce((s, a) => s + a.mw, 0) + spaceW * (items.length - 1) };
      });
    }
    const baseY = h * 0.78, lineH = fontSize * 1.24, startY = baseY - ((lines.length - 1) * lineH) / 2;
    lines.forEach((line, li) => {
      let cx = (w - line.lw) / 2, cy = startY + li * lineH;
      for (const wd of line.items) {
        const txt = trUpper(wd.word);
        const isActive = currentTime >= wd.start && currentTime <= wd.end + 0.04;
        let fill = "#FFFFFF";
        if (wd.highlight === "red" && (isActive || cap.speaker !== "narrator")) fill = "#FF5A4E";
        else if (isActive) fill = wd.highlight === "cyan" ? PALETTE.coldLight : "#FFE082";
        else if (wd.highlight === "red") fill = "#FFB0A8";
        ctx.shadowColor = "rgba(0,0,0,0.85)"; ctx.shadowBlur = 10; ctx.shadowOffsetY = 3;
        ctx.lineJoin = "round"; ctx.lineWidth = 6.2; ctx.strokeStyle = "rgba(14,12,20,0.96)";
        ctx.strokeText(txt, cx, cy);
        ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
        ctx.fillStyle = fill; ctx.fillText(txt, cx, cy);
        cx += wd.mw + spaceW;
      }
    });
    ctx.restore();
  }

  global.V5Core = {
    PALETTE,
    drawMert: drawCharacter,
    drawCharacter,
    drawContactShadow,
    drawAtmosphere,
    drawCleanCaption,
    roundedRectPath,
    trUpper,
  };
})(window);
