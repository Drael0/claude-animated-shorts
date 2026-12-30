/*
 * Canonical Aras 2D Character Rig (for SON FREKANS style experiment)
 * Renders the EXACT same Aras identity, proportions, silhouette, and listening pose
 * across all three visual approaches (interface / scavengers_reign / angels_egg),
 * adapting only line weight, shading contrast, rim lighting, and painterly wash.
 *
 * Pure Canvas2D — zero external AI image generators.
 */
export function drawAras(ctx, sheet, cfg) {
  const { width: W, height: H } = ctx.canvas;
  const P = cfg.palette;
  const AD = cfg.art_direction;
  const style = cfg.style_id;
  const ax = sheet.proportions.anchor_x; // 360
  const ay = sheet.proportions.anchor_y; // 870

  ctx.clearRect(0, 0, W, H);

  const inkW = style === "interface" ? 3.2 : style === "scavengers_reign" ? 4.4 : 3.4;
  const inkCol = P.ink;

  ctx.save();
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Helper: draw sleeved limb segment (zero stick-limbs, fixed length)
  const drawLimb = (x1, y1, x2, y2, thickness, fillColor, rimColor = null, rimSide = 0) => {
    ctx.strokeStyle = inkCol;
    ctx.lineWidth = thickness + inkW * 2;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();

    ctx.strokeStyle = fillColor;
    ctx.lineWidth = thickness;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();

    if (rimColor && rimSide !== 0) {
      ctx.save();
      ctx.strokeStyle = rimColor;
      ctx.globalAlpha = style === "interface" ? 0.72 : style === "scavengers_reign" ? 0.55 : 0.42;
      ctx.lineWidth = style === "interface" ? 3.2 : 4.2;
      const off = (thickness / 2 - 1.5) * rimSide;
      ctx.beginPath();
      ctx.moveTo(x1 + off, y1);
      ctx.lineTo(x2 + off, y2);
      ctx.stroke();
      ctx.restore();
    }
  };

  // Slightly leaned forward attentive stance
  ctx.translate(ax, ay);
  ctx.rotate((sheet.shared_pose.torso_lean_deg || 3.0) * (Math.PI / 180) * 0.5);
  ctx.translate(-ax, -ay);

  // ── 1. Legs (mostly below desk, grounded for full-body continuity) ──
  drawLimb(ax - 34, ay - 275, ax - 38, ay - 26, 40, P.pants);
  drawLimb(ax + 28, ay - 275, ax + 34, ay - 26, 40, P.pants);
  // Shoes
  for (const sx of [ax - 38, ax + 34]) {
    ctx.fillStyle = inkCol;
    ctx.beginPath();
    ctx.ellipse(sx + 10, ay - 16, 32, 16, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  // ── 2. Back/Right Arm (reaching carefully near the vintage radio dial!) ──
  // Shoulder slightly forward toward right (+X)
  drawLimb(ax + 54, ay - 498, ax + 112, ay - 420, 36, P.jacket, P.rim_cool, 1);
  drawLimb(ax + 112, ay - 420, ax + 186, ay - 418, 32, P.jacket, P.rim_cool, 1);
  // Right hand (open/poised close to tuning dial)
  ctx.fillStyle = P.skin;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.beginPath();
  ctx.ellipse(ax + 206, ay - 420, 22, 15, -0.18, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  // Subtle curled finger accents
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW * 0.65;
  ctx.beginPath();
  ctx.moveTo(ax + 216, ay - 424);
  ctx.lineTo(ax + 228, ay - 419);
  ctx.moveTo(ax + 214, ay - 417);
  ctx.lineTo(ax + 226, ay - 412);
  ctx.stroke();

  // ── 3. Torso (Utility Overshirt / Jacket over Dark Tee, zero neck stub!) ──
  ctx.save();
  ctx.beginPath();
  ctx.roundRect(ax - 74, ay - 526, 144, 266, [34, 34, 16, 16]);
  ctx.fillStyle = P.jacket;
  ctx.fill();
  ctx.save();
  ctx.clip();

  // Inner dark shirt V/column
  ctx.fillStyle = P.inner_tee;
  ctx.beginPath();
  ctx.moveTo(ax - 12, ay - 526);
  ctx.lineTo(ax + 40, ay - 526);
  ctx.lineTo(ax + 34, ay - 260);
  ctx.lineTo(ax - 6, ay - 260);
  ctx.closePath();
  ctx.fill();

  // Jacket lapel seams
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW * 0.85;
  ctx.beginPath();
  ctx.moveTo(ax - 12, ay - 526);
  ctx.lineTo(ax - 6, ay - 260);
  ctx.moveTo(ax + 40, ay - 526);
  ctx.lineTo(ax + 34, ay - 260);
  ctx.stroke();

  // Richer pocket/seam detail for B (Scavengers Reign) & faint wash for C (Angel's Egg)
  if (style === "scavengers_reign") {
    ctx.strokeStyle = "rgba(18,16,22,0.55)";
    ctx.lineWidth = 2.6;
    ctx.strokeRect(ax - 58, ay - 448, 36, 40);
    ctx.beginPath();
    ctx.moveTo(ax - 58, ay - 436);
    ctx.lineTo(ax - 22, ay - 436);
    ctx.stroke();
    // Soft shadow folds
    ctx.fillStyle = "rgba(14,18,22,0.22)";
    ctx.fillRect(ax - 74, ay - 330, 144, 70);
  } else if (style === "angels_egg") {
    // Painterly charcoal vertical hatching shadow
    ctx.strokeStyle = "rgba(12,15,22,0.22)";
    ctx.lineWidth = 1.6;
    for (let hx = -70; hx < 40; hx += 9) {
      ctx.beginPath();
      ctx.moveTo(ax + hx, ay - 526);
      ctx.lineTo(ax + hx - 12, ay - 260);
      ctx.stroke();
    }
  }

  // Directional shadow across torso (lamp is on Aras's LEFT -> warm lit left, cooler shadow middle/right)
  const tg = ctx.createLinearGradient(ax - 76, ay - 460, ax + 70, ay - 460);
  if (style === "interface") {
    tg.addColorStop(0.0, "rgba(242,180,82,0.28)");
    tg.addColorStop(0.32, "rgba(242,180,82,0.0)");
    tg.addColorStop(0.55, "rgba(6,8,14,0.48)");
    tg.addColorStop(0.88, "rgba(6,8,14,0.58)");
    tg.addColorStop(1.0, "rgba(143,227,210,0.26)");
  } else if (style === "scavengers_reign") {
    tg.addColorStop(0.0, "rgba(248,194,96,0.26)");
    tg.addColorStop(0.40, "rgba(248,194,96,0.0)");
    tg.addColorStop(0.75, "rgba(12,20,28,0.28)");
    tg.addColorStop(1.0, "rgba(114,226,196,0.24)");
  } else {
    tg.addColorStop(0.0, "rgba(218,200,164,0.22)");
    tg.addColorStop(0.42, "rgba(0,0,0,0.0)");
    tg.addColorStop(0.80, "rgba(12,16,24,0.42)");
    tg.addColorStop(1.0, "rgba(168,192,214,0.20)");
  }
  ctx.fillStyle = tg;
  ctx.fillRect(ax - 74, ay - 526, 144, 266);

  // Left rim edge (warm lamp)
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = style === "interface" ? 0.82 : style === "scavengers_reign" ? 0.56 : 0.44;
  ctx.lineWidth = style === "interface" ? 4.5 : 5.5;
  ctx.beginPath();
  ctx.moveTo(ax - 72, ay - 510);
  ctx.lineTo(ax - 72, ay - 275);
  ctx.stroke();

  // Right rim edge (cool radio dial)
  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = style === "interface" ? 0.52 : 0.36;
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(ax + 68, ay - 510);
  ctx.lineTo(ax + 68, ay - 275);
  ctx.stroke();

  ctx.restore();
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke();
  ctx.restore();

  // Collar lines tucked cleanly behind chin
  ctx.fillStyle = P.jacket;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW * 0.85;
  ctx.beginPath();
  ctx.moveTo(ax - 38, ay - 526);
  ctx.lineTo(ax - 12, ay - 494);
  ctx.lineTo(ax - 8, ay - 526);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(ax + 62, ay - 526);
  ctx.lineTo(ax + 38, ay - 494);
  ctx.lineTo(ax + 32, ay - 526);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // ── 4. Front/Left Arm (resting firmly down on the desk edge!) ──
  drawLimb(ax - 60, ay - 498, ax - 84, ay - 404, 38, P.jacket, P.rim_warm, -1);
  drawLimb(ax - 84, ay - 404, ax - 42, ay - 354, 34, P.jacket, P.rim_warm, -1);
  // Left hand flat on desk edge
  ctx.fillStyle = P.skin;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.beginPath();
  ctx.ellipse(ax - 24, ay - 352, 23, 13, 0.12, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // ── 5. Head (sits directly on collar — ZERO protruding neck stub!) ──
  ctx.save();
  ctx.translate(ax + 4, ay - 588);
  ctx.rotate((sheet.shared_pose.head_tilt_deg || 4.5) * (Math.PI / 180));

  // Ear (left side visible in three-quarter right)
  ctx.fillStyle = P.skin;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.beginPath();
  ctx.ellipse(-74, 8, 16, 22, -0.1, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Face silhouette
  ctx.beginPath();
  ctx.ellipse(0, 0, 74, 86, 0, 0, Math.PI * 2);
  ctx.fillStyle = P.skin;
  ctx.fill();

  ctx.save();
  ctx.clip();

  // Directional face lighting (warm lamp on left, dramatic falloff to shadow, cool dial kiss on right jaw)
  const fg = ctx.createLinearGradient(-76, -24, 76, 30);
  if (style === "interface") {
    fg.addColorStop(0.0, "rgba(248,196,104,0.34)");
    fg.addColorStop(0.38, "rgba(248,196,104,0.0)");
    fg.addColorStop(0.58, "rgba(8,12,20,0.46)");
    fg.addColorStop(0.90, "rgba(8,12,20,0.52)");
    fg.addColorStop(1.0, "rgba(143,227,210,0.34)");
  } else if (style === "scavengers_reign") {
    fg.addColorStop(0.0, "rgba(250,200,112,0.28)");
    fg.addColorStop(0.45, "rgba(250,200,112,0.0)");
    fg.addColorStop(0.76, "rgba(18,26,34,0.26)");
    fg.addColorStop(1.0, "rgba(114,226,196,0.26)");
  } else {
    fg.addColorStop(0.0, "rgba(222,208,176,0.26)");
    fg.addColorStop(0.44, "rgba(0,0,0,0.0)");
    fg.addColorStop(0.78, "rgba(14,18,28,0.44)");
    fg.addColorStop(1.0, "rgba(168,192,214,0.26)");
  }
  ctx.fillStyle = fg;
  ctx.fillRect(-82, -92, 164, 184);

  // Subtle upper-face shadow band under hair (uneasy/atmospheric tension!)
  const bg = ctx.createLinearGradient(0, -56, 0, -2);
  bg.addColorStop(0, style === "interface" ? "rgba(8,10,16,0.42)" : "rgba(10,12,20,0.30)");
  bg.addColorStop(1, "rgba(10,12,20,0)");
  ctx.fillStyle = bg;
  ctx.fillRect(-82, -56, 164, 54);

  // Warm rim arc on left cheek, cool rim arc on right cheek
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = style === "interface" ? 0.85 : style === "scavengers_reign" ? 0.52 : 0.45;
  ctx.lineWidth = style === "interface" ? 5.5 : 6.0;
  ctx.beginPath();
  ctx.arc(0, 0, 72, Math.PI * 0.72, Math.PI * 1.24);
  ctx.stroke();

  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = style === "interface" ? 0.58 : 0.42;
  ctx.lineWidth = 4.2;
  ctx.beginPath();
  ctx.arc(0, 0, 72, -Math.PI * 0.14, Math.PI * 0.34);
  ctx.stroke();

  ctx.restore();
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke();

  // ── Eyes (shifted right in 3/4 view, locked onto the radio dial!) ──
  const drawEye = (ex, ey, ew, eh) => {
    ctx.fillStyle = style === "angels_egg" ? "#E2E4E6" : "#F3EFE8";
    ctx.strokeStyle = inkCol;
    ctx.lineWidth = inkW * 0.78;
    ctx.beginPath();
    ctx.ellipse(ex, ey, ew, eh, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    // Focused smaller pupil looking right & slightly down toward radio
    ctx.fillStyle = inkCol;
    ctx.beginPath();
    ctx.arc(ex + ew * 0.36, ey + eh * 0.14, style === "interface" ? 5.2 : 5.6, 0, Math.PI * 2);
    ctx.fill();
    // Tiny dial catchlight
    ctx.fillStyle = P.rim_cool;
    ctx.globalAlpha = 0.85;
    ctx.beginPath();
    ctx.arc(ex + ew * 0.45, ey + eh * 0.02, 1.9, 0, Math.PI * 2);
    ctx.fill();
    ctx.globalAlpha = 1.0;
  };
  drawEye(-8, -4, 15, 19);
  drawEye(38, -4, 13, 18);

  // Subtle under-eye tension lines (uneasy listening!)
  ctx.strokeStyle = style === "interface" ? "rgba(18,16,22,0.34)" : "rgba(22,18,24,0.42)";
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  ctx.arc(-8, 4, 15, Math.PI * 0.24, Math.PI * 0.78);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(38, 4, 13, Math.PI * 0.24, Math.PI * 0.78);
  ctx.stroke();

  // Expressive slightly furrowed alert eyebrows
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = style === "interface" ? 4.4 : 5.2;
  ctx.beginPath();
  ctx.moveTo(-26, -30);
  ctx.quadraticCurveTo(-8, -36, 8, -28);
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(22, -28);
  ctx.quadraticCurveTo(38, -35, 52, -29);
  ctx.stroke();

  // Subtle nose tick (clean 3/4 character anchor)
  if (style !== "interface") {
    ctx.strokeStyle = "rgba(24,18,20,0.45)";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(19, 14);
    ctx.lineTo(23, 24);
    ctx.lineTo(18, 26);
    ctx.stroke();
  }

  // Mouth: quiet, tense, slightly parted (NOT a comic "O" mouth!)
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW * 0.85;
  ctx.beginPath();
  ctx.moveTo(2, 46);
  ctx.quadraticCurveTo(18, 43, 31, 47);
  ctx.stroke();

  // ── Hair (Signature Aras dark tousled side-parted hair with forehead tuft!) ──
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(-76, -16);
  ctx.quadraticCurveTo(-88, -76, -24, -104);
  ctx.quadraticCurveTo(28, -118, 66, -82);
  ctx.quadraticCurveTo(86, -58, 76, -26);
  // Distinct forehead tuft leaning right
  ctx.quadraticCurveTo(54, -44, 30, -34);
  ctx.quadraticCurveTo(18, -22, 10, -36);
  ctx.quadraticCurveTo(-18, -42, -52, -32);
  ctx.quadraticCurveTo(-68, -28, -76, -16);
  ctx.closePath();
  ctx.fillStyle = P.hair;
  ctx.fill();

  // Rim light along hair crown & side
  ctx.save();
  ctx.clip();
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = style === "interface" ? 0.65 : 0.42;
  ctx.lineWidth = 5.0;
  ctx.beginPath();
  ctx.moveTo(-80, -32);
  ctx.quadraticCurveTo(-72, -88, -12, -102);
  ctx.stroke();

  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = style === "interface" ? 0.40 : 0.25;
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(54, -84);
  ctx.quadraticCurveTo(80, -56, 72, -22);
  ctx.stroke();
  // Hair strand texture for Scavengers Reign & Angel's Egg
  if (style === "scavengers_reign" || style === "angels_egg") {
    ctx.strokeStyle = "rgba(255,255,255,0.08)";
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    ctx.moveTo(-40, -88);
    ctx.quadraticCurveTo(-10, -76, 12, -50);
    ctx.moveTo(-12, -96);
    ctx.quadraticCurveTo(18, -78, 38, -46);
    ctx.stroke();
  }
  ctx.restore();

  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke();
  ctx.restore();

  ctx.restore(); // end head transform
  ctx.restore(); // end Aras transform
}
