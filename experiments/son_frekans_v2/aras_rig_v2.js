/*
 * Aras 2D Character Rig — Iteration 2 (Signature Hybrid Style)
 * Keeps Aras's exact identity (hair tuft, olive utility jacket, dark inner tee,
 * alert uneasy 3/4-right listening pose) while replacing simple round-vector forms
 * with sculpted jawline, cheekbone/nose planes, eyelid creases, layered hair locks,
 * jacket stitching/folds, and a separate foreground right-hand helper.
 *
 * Pure Canvas2D — zero external AI image generators.
 */
export function drawArasV2(ctx, sheet, cfg) {
  const { width: W, height: H } = ctx.canvas;
  const P = cfg.palette;
  const ax = sheet.proportions.anchor_x; // 360
  const ay = sheet.proportions.anchor_y; // 930

  ctx.clearRect(0, 0, W, H);

  const inkW = 3.2;
  const inkCol = P.ink;

  ctx.save();
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  const drawSleevedSegment = (x1, y1, x2, y2, thickness, fillCol, shadowCol, rimCol, rimSide = 0) => {
    // Tapered organic ink outline
    ctx.strokeStyle = inkCol;
    ctx.lineWidth = thickness + inkW * 2;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

    ctx.strokeStyle = fillCol;
    ctx.lineWidth = thickness;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();

    // Subtle underside fold shadow
    ctx.save();
    ctx.strokeStyle = shadowCol;
    ctx.globalAlpha = 0.42;
    ctx.lineWidth = thickness * 0.36;
    ctx.beginPath();
    ctx.moveTo(x1 + 3, y1 + thickness * 0.24);
    ctx.lineTo(x2 + 3, y2 + thickness * 0.22);
    ctx.stroke();
    ctx.restore();

    if (rimCol && rimSide !== 0) {
      ctx.save();
      ctx.strokeStyle = rimCol;
      ctx.globalAlpha = 0.56;
      ctx.lineWidth = 4.2;
      const off = (thickness / 2 - 2.5) * rimSide;
      ctx.beginPath(); ctx.moveTo(x1 + off, y1); ctx.lineTo(x2 + off, y2); ctx.stroke();
      ctx.restore();
    }
  };

  // Slight attentive forward lean
  ctx.translate(ax, ay);
  ctx.rotate((sheet.shared_pose.torso_lean_deg || 3.5) * (Math.PI / 180) * 0.45);
  ctx.translate(-ax, -ay);

  // ── 1. Grounded Legs (mostly concealed behind desk) ──
  drawSleevedSegment(ax - 34, ay - 290, ax - 38, ay - 28, 42, P.pants, "#0E1015", P.rim_warm, -1);
  drawSleevedSegment(ax + 30, ay - 290, ax + 36, ay - 28, 42, P.pants, "#0E1015", P.rim_cool, 1);

  // ── 2. Right Upper Arm & Forearm (EXACT length match to left ref: 103.2px upper / 63.8px forearm, reaching radio top!) ──
  drawSleevedSegment(ax + 58, ay - 526, ax + 132, ay - 454, 42, P.jacket, P.jacket_shadow, P.rim_cool, 1);
  drawSleevedSegment(ax + 132, ay - 454, ax + 186, ay - 488, 36, P.jacket, P.jacket_shadow, P.rim_cool, 1);

  // ── 3. Torso (Structured Utility Jacket over Dark Slate Tee) ──
  const torsoPath = new Path2D();
  torsoPath.moveTo(ax - 88, ay - 498);
  torsoPath.quadraticCurveTo(ax - 84, ay - 548, ax - 34, ay - 556);
  torsoPath.lineTo(ax + 44, ay - 556);
  torsoPath.quadraticCurveTo(ax + 86, ay - 548, ax + 82, ay - 494);
  torsoPath.lineTo(ax + 74, ay - 270);
  torsoPath.lineTo(ax - 74, ay - 270);
  torsoPath.closePath();

  ctx.save();
  ctx.fillStyle = P.jacket;
  ctx.fill(torsoPath);

  ctx.save();
  ctx.clip(torsoPath);

  // Inner dark slate shirt
  ctx.fillStyle = P.inner_tee;
  ctx.beginPath();
  ctx.moveTo(ax - 12, ay - 556);
  ctx.lineTo(ax + 44, ay - 556);
  ctx.lineTo(ax + 38, ay - 270);
  ctx.lineTo(ax - 8, ay - 270);
  ctx.closePath();
  ctx.fill();

  // Jacket lapel panels & subtle stitching
  ctx.strokeStyle = inkCol; ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.moveTo(ax - 12, ay - 556); ctx.lineTo(ax - 8, ay - 270);
  ctx.moveTo(ax + 44, ay - 556); ctx.lineTo(ax + 38, ay - 270);
  ctx.stroke();

  // Utility chest pocket + flap + matte button
  ctx.fillStyle = P.jacket_shadow;
  ctx.globalAlpha = 0.45;
  ctx.fillRect(ax - 66, ay - 462, 42, 48);
  ctx.globalAlpha = 1.0;
  ctx.strokeStyle = inkCol; ctx.lineWidth = 2.2;
  ctx.strokeRect(ax - 66, ay - 462, 42, 48);
  ctx.beginPath(); ctx.moveTo(ax - 66, ay - 446); ctx.lineTo(ax - 24, ay - 446); ctx.stroke();
  ctx.fillStyle = "#1E2226";
  ctx.beginPath(); ctx.arc(ax - 45, ay - 452, 3.5, 0, Math.PI * 2); ctx.fill();

  // Subtle fabric fold lines across chest/ribs
  ctx.strokeStyle = "rgba(10,12,16,0.34)";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(ax - 74, ay - 392); ctx.quadraticCurveTo(ax - 40, ay - 384, ax - 14, ay - 396);
  ctx.moveTo(ax + 44, ay - 404); ctx.quadraticCurveTo(ax + 60, ay - 392, ax + 76, ay - 400);
  ctx.stroke();

  // Painterly charcoal hatching shadow on far right torso side (Angel's Egg DNA)
  ctx.strokeStyle = "rgba(10,12,18,0.20)";
  ctx.lineWidth = 1.6;
  for (let hx = 10; hx < 86; hx += 8) {
    ctx.beginPath(); ctx.moveTo(ax + hx, ay - 556); ctx.lineTo(ax + hx - 14, ay - 270); ctx.stroke();
  }

  // Dual-temperature directional light wrap (warm amber lamp left / cool mint radio right)
  const tg = ctx.createLinearGradient(ax - 88, ay - 470, ax + 82, ay - 450);
  tg.addColorStop(0.0, "rgba(244,190,106,0.32)");
  tg.addColorStop(0.36, "rgba(244,190,106,0.0)");
  tg.addColorStop(0.72, "rgba(12,18,26,0.34)");
  tg.addColorStop(1.0, "rgba(134,226,205,0.28)");
  ctx.fillStyle = tg;
  ctx.fillRect(ax - 90, ay - 560, 180, 300);

  // Warm rim highlight along left shoulder & sleeve seam
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = 0.68;
  ctx.lineWidth = 5.5;
  ctx.beginPath();
  ctx.moveTo(ax - 84, ay - 498);
  ctx.quadraticCurveTo(ax - 80, ay - 544, ax - 36, ay - 552);
  ctx.stroke();

  // Cool rim along right collar edge
  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = 0.44;
  ctx.lineWidth = 3.8;
  ctx.beginPath();
  ctx.moveTo(ax + 78, ay - 504);
  ctx.lineTo(ax + 72, ay - 300);
  ctx.stroke();

  ctx.restore();
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke(torsoPath);
  ctx.restore();

  // Standing structured jacket collar
  ctx.fillStyle = P.jacket;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.moveTo(ax - 44, ay - 552); ctx.lineTo(ax - 12, ay - 522); ctx.lineTo(ax - 10, ay - 564); ctx.lineTo(ax - 40, ay - 566); ctx.closePath();
  ctx.fill(); ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(ax + 62, ay - 552); ctx.lineTo(ax + 40, ay - 522); ctx.lineTo(ax + 34, ay - 564); ctx.lineTo(ax + 58, ay - 566); ctx.closePath();
  ctx.fill(); ctx.stroke();

  // ── 4. Left Arm & Hand (exact 1:1 match in size & proportions to right arm/hand, resting on desk) ──
  drawSleevedSegment(ax - 68, ay - 518, ax - 98, ay - 418, 42, P.jacket, P.jacket_shadow, P.rim_warm, -1);
  drawSleevedSegment(ax - 98, ay - 418, ax - 60, ay - 366, 36, P.jacket, P.jacket_shadow, P.rim_warm, -1);
  // Left hand matching right hand's exact relaxed rounded silhouette and ~92x37 px screen size!
  ctx.save();
  ctx.translate(ax - 60, ay - 364);
  ctx.rotate(0.06);
  ctx.scale(0.73, 0.68);
  const leftHandPath = new Path2D();
  leftHandPath.moveTo(0, -14);
  leftHandPath.quadraticCurveTo(20, -24, 44, -22);   // gentle thumb rise
  leftHandPath.quadraticCurveTo(60, -22, 72, -14);   // top knuckle curve
  leftHandPath.quadraticCurveTo(96, -10, 102, 2);    // smooth fingertips
  leftHandPath.quadraticCurveTo(104, 15, 88, 20);    // lower rounded fingers
  leftHandPath.quadraticCurveTo(62, 26, 32, 24);     // palm base
  leftHandPath.quadraticCurveTo(6, 22, 0, 10);       // rounded wrist meeting sleeve
  leftHandPath.closePath();

  ctx.fillStyle = P.skin;
  ctx.fill(leftHandPath);

  ctx.save();
  ctx.clip(leftHandPath);
  // Warm lamp highlight on top/left matching scene lighting
  const lhg = ctx.createLinearGradient(0, -24, 96, 24);
  lhg.addColorStop(0.0, "rgba(248,200,122,0.30)");
  lhg.addColorStop(0.65, "rgba(18,22,28,0.08)");
  lhg.addColorStop(1.0, "rgba(18,22,28,0.16)");
  ctx.fillStyle = lhg;
  ctx.fillRect(-10, -34, 124, 72);
  ctx.restore();

  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 3.2;
  ctx.stroke(leftHandPath);

  // Two short, soft finger separation lines ONLY near the fingertips (matching right hand!)
  ctx.strokeStyle = "rgba(32,24,22,0.48)";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(70, -4); ctx.quadraticCurveTo(84, -2, 96, 1);
  ctx.moveTo(67, 8); ctx.quadraticCurveTo(80, 10, 90, 12);
  ctx.stroke();
  ctx.restore();

  // ── 5. Sculpted Head (ZERO balloon circle — defined jaw, brow, cheekbone!) ──
  ctx.save();
  ctx.translate(ax + 6, ay - 624);
  ctx.rotate((sheet.shared_pose.head_tilt_deg || 4.2) * (Math.PI / 180));

  // Ear with subtle inner helix
  ctx.fillStyle = P.skin;
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.ellipse(-66, 8, 14, 22, -0.14, 0, Math.PI * 2);
  ctx.fill(); ctx.stroke();
  ctx.strokeStyle = "rgba(92,70,58,0.55)"; ctx.lineWidth = 2.0;
  ctx.beginPath(); ctx.arc(-66, 8, 7, Math.PI * 0.6, Math.PI * 1.7); ctx.stroke();

  // Sculpted 3/4 face contour (jaw tapers down to defined chin on right!)
  const facePath = new Path2D();
  facePath.moveTo(-62, -26);
  facePath.quadraticCurveTo(-66, -78, -6, -86);
  facePath.quadraticCurveTo(48, -88, 66, -40);
  facePath.quadraticCurveTo(72, -12, 68, 18); // brow/cheek plane
  facePath.quadraticCurveTo(64, 52, 42, 74); // right jaw taper
  facePath.quadraticCurveTo(18, 88, -6, 78); // chin
  facePath.quadraticCurveTo(-46, 60, -60, 22); // left jaw
  facePath.closePath();
  ctx.fillStyle = P.skin;
  ctx.fill(facePath);

  ctx.save();
  ctx.clip(facePath);

  // Soft cheekbone & side-plane shading (Scavengers Reign + Angel's Egg)
  const fg = ctx.createLinearGradient(-68, -20, 72, 34);
  fg.addColorStop(0.0, "rgba(248,200,122,0.36)");
  fg.addColorStop(0.42, "rgba(248,200,122,0.0)");
  fg.addColorStop(0.68, "rgba(28,32,42,0.22)");
  fg.addColorStop(0.92, "rgba(20,26,36,0.42)");
  fg.addColorStop(1.0, "rgba(134,226,205,0.32)");
  ctx.fillStyle = fg;
  ctx.fillRect(-76, -96, 156, 192);

  // Subtle shadow cast under brow ridge and hair fringe
  const brg = ctx.createLinearGradient(0, -56, 0, -4);
  brg.addColorStop(0, "rgba(14,16,24,0.34)");
  brg.addColorStop(1, "rgba(14,16,24,0)");
  ctx.fillStyle = brg;
  ctx.fillRect(-76, -56, 156, 54);

  // Warm cheek/temple rim (lamp left) + cool jaw rim (radio right)
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = 0.72;
  ctx.lineWidth = 5.5;
  ctx.beginPath();
  ctx.moveTo(-60, 22); ctx.quadraticCurveTo(-64, -22, -52, -56);
  ctx.stroke();

  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = 0.48;
  ctx.lineWidth = 4.0;
  ctx.beginPath();
  ctx.moveTo(64, -18); ctx.quadraticCurveTo(68, 22, 44, 70);
  ctx.stroke();

  ctx.restore();
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke(facePath);

  // ── Subtle Nose Bridge Plane & Tip (no cartoon button!) ──
  ctx.save();
  ctx.fillStyle = "rgba(96,74,62,0.22)";
  ctx.beginPath();
  ctx.moveTo(22, -16);
  ctx.lineTo(31, 22);
  ctx.lineTo(18, 24);
  ctx.closePath();
  ctx.fill();
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(24, -12);
  ctx.quadraticCurveTo(34, 16, 26, 26);
  ctx.quadraticCurveTo(21, 29, 15, 25);
  ctx.stroke();
  ctx.restore();

  // ── Expressive Narrowed Alert Eyes (listening intently!) ──
  const drawEye = (ex, ey, ew, eh) => {
    // Upper eyelid shadow fold
    ctx.strokeStyle = "rgba(28,22,24,0.45)";
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    ctx.moveTo(ex - ew * 0.9, ey - eh * 1.15);
    ctx.quadraticCurveTo(ex, ey - eh * 1.65, ex + ew * 0.95, ey - eh * 1.05);
    ctx.stroke();

    // Sclera (slightly muted warm-ash so eyes never look cartoonishly neon white!)
    ctx.fillStyle = "#EAE4DC";
    ctx.strokeStyle = inkCol;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.ellipse(ex, ey, ew, eh * 0.86, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Focused dark iris + pupil looking right toward the radio dial
    ctx.fillStyle = "#18151A";
    ctx.beginPath();
    ctx.ellipse(ex + ew * 0.34, ey + 1.5, 6.2, 6.8, 0, 0, Math.PI * 2);
    ctx.fill();

    // Cool radio-dial glint inside iris
    ctx.fillStyle = P.rim_cool;
    ctx.globalAlpha = 0.9;
    ctx.beginPath();
    ctx.arc(ex + ew * 0.44, ey - 1.5, 2.0, 0, Math.PI * 2);
    ctx.fill();
    ctx.globalAlpha = 1.0;

    // Heavier crisp upper lash line for cinematic animation readability!
    ctx.strokeStyle = inkCol;
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.moveTo(ex - ew, ey - eh * 0.12);
    ctx.quadraticCurveTo(ex, ey - eh * 1.08, ex + ew, ey - eh * 0.18);
    ctx.stroke();

    // Subtle tired under-eye crease
    ctx.strokeStyle = "rgba(62,46,40,0.42)";
    ctx.lineWidth = 1.9;
    ctx.beginPath();
    ctx.arc(ex, ey + 3, ew * 0.92, Math.PI * 0.22, Math.PI * 0.78);
    ctx.stroke();
  };
  drawEye(-8, -4, 15, 14);
  drawEye(40, -5, 13, 13);

  // Subtle furrowed eyebrows (tense curiosity / quiet dread)
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 4.8;
  ctx.beginPath();
  ctx.moveTo(-28, -28);
  ctx.quadraticCurveTo(-8, -33, 9, -22);
  ctx.stroke();
  ctx.beginPath();
  ctx.moveTo(26, -23);
  ctx.quadraticCurveTo(42, -33, 56, -26);
  ctx.stroke();

  // Subtle tense slightly parted mouth + lower-lip shadow
  ctx.strokeStyle = inkCol;
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  ctx.moveTo(4, 48);
  ctx.quadraticCurveTo(21, 45, 36, 49);
  ctx.stroke();
  ctx.strokeStyle = "rgba(72,54,48,0.45)";
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  ctx.moveTo(14, 56);
  ctx.quadraticCurveTo(21, 58, 28, 56);
  ctx.stroke();

  // ── Layered Tousled Hair (Signature Aras silhouette, hand-drawn locks!) ──
  const hairPath = new Path2D();
  hairPath.moveTo(-66, -12);
  hairPath.quadraticCurveTo(-82, -70, -28, -104);
  hairPath.quadraticCurveTo(20, -120, 62, -88);
  hairPath.quadraticCurveTo(86, -64, 72, -26);
  // Swept forehead lock / tuft leaning right
  hairPath.quadraticCurveTo(56, -50, 38, -36);
  hairPath.quadraticCurveTo(26, -20, 14, -42);
  hairPath.quadraticCurveTo(-12, -52, -34, -32);
  hairPath.quadraticCurveTo(-50, -36, -66, -12);
  hairPath.closePath();

  ctx.save();
  ctx.fillStyle = P.hair;
  ctx.fill(hairPath);

  ctx.save();
  ctx.clip(hairPath);
  // Warm crown sheen from lamp
  ctx.strokeStyle = P.rim_warm;
  ctx.globalAlpha = 0.56;
  ctx.lineWidth = 6.0;
  ctx.beginPath();
  ctx.moveTo(-74, -26);
  ctx.quadraticCurveTo(-68, -86, -14, -104);
  ctx.stroke();

  // Subtle layered hair strand highlights
  ctx.strokeStyle = "rgba(140,170,196,0.16)";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(-36, -94); ctx.quadraticCurveTo(-8, -76, 16, -50);
  ctx.moveTo(-4, -104); ctx.quadraticCurveTo(24, -84, 42, -50);
  ctx.moveTo(28, -94); ctx.quadraticCurveTo(56, -72, 62, -34);
  ctx.stroke();

  // Cool backlight glint along back-right lock
  ctx.strokeStyle = P.rim_cool;
  ctx.globalAlpha = 0.34;
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(54, -86); ctx.quadraticCurveTo(78, -58, 70, -24);
  ctx.stroke();
  ctx.restore();

  ctx.strokeStyle = inkCol;
  ctx.lineWidth = inkW;
  ctx.stroke(hairPath);
  ctx.restore();

  ctx.restore(); // end head transform
  ctx.restore(); // end Aras transform
}

/**
 * Separate foreground right-hand canvas positioned cleanly IN FRONT of the radio bezel
 * so Aras's fingers hover close to the tuning dial with ZERO Z-clipping behind the 3D radio box.
 */
export function drawArasForegroundHand(ctx, cfg) {
  const P = cfg.palette;
  const W = ctx.canvas.width, H = ctx.canvas.height;
  ctx.clearRect(0, 0, W, H);
  ctx.save();
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Smooth, relaxed hand silhouette (rounded wrist, natural slight thumb + soft fingers — zero folded notch!)
  const handPath = new Path2D();
  handPath.moveTo(46, 68);
  handPath.quadraticCurveTo(68, 56, 94, 58);   // gentle thumb rise
  handPath.quadraticCurveTo(114, 58, 128, 66); // top knuckle curve
  handPath.quadraticCurveTo(156, 70, 162, 82); // smooth fingertips
  handPath.quadraticCurveTo(164, 96, 146, 102);// lower rounded fingers
  handPath.quadraticCurveTo(116, 112, 82, 110);// palm base
  handPath.quadraticCurveTo(54, 110, 46, 96);  // rounded wrist joining sleeve
  handPath.closePath();

  ctx.fillStyle = P.skin;
  ctx.fill(handPath);

  ctx.save();
  ctx.clip(handPath);
  // Subtle underside shadow & cool dial rim inside the hand contour
  const hg = ctx.createLinearGradient(50, 60, 158, 108);
  hg.addColorStop(0.0, "rgba(0,0,0,0)");
  hg.addColorStop(0.65, "rgba(18,22,28,0.12)");
  hg.addColorStop(1.0, "rgba(134,226,205,0.28)");
  ctx.fillStyle = hg;
  ctx.fillRect(0, 0, W, H);
  ctx.restore();

  ctx.strokeStyle = P.ink;
  ctx.lineWidth = 5.5;
  ctx.stroke(handPath);

  // Two short, soft finger separation lines ONLY near the fingertips (never across the palm!)
  ctx.strokeStyle = "rgba(32,24,22,0.48)";
  ctx.lineWidth = 2.8;
  ctx.beginPath();
  ctx.moveTo(126, 77); ctx.quadraticCurveTo(142, 79, 156, 82);
  ctx.moveTo(122, 91); ctx.quadraticCurveTo(136, 93, 148, 95);
  ctx.stroke();

  ctx.restore();
}
