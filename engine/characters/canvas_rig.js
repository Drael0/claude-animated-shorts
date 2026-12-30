// Story-independent Canvas2D renderer consuming canonical RigPose JSON from engine/characters/rig.py
// Supports angles: "front", "three_quarter", "side", "back".
// Preserves single flat skin tone when style_tokens.face_mode === "flat", and clean back hair (no ear-eye artifact).

(function (global) {
  function drawBeanHead(g, cx, cy, w, h, ink, fill) {
    const hw = w * 0.5, hh = h * 0.5;
    g.beginPath();
    g.moveTo(cx - hw, cy - hh * 0.12);
    g.bezierCurveTo(cx - hw * 1.02, cy - hh * 1.02, cx + hw * 1.02, cy - hh * 1.04, cx + hw, cy - hh * 0.10);
    g.bezierCurveTo(cx + hw * 0.98, cy + hh * 0.72, cx + hw * 0.54, cy + hh * 1.0, cx, cy + hh * 1.0);
    g.bezierCurveTo(cx - hw * 0.54, cy + hh * 1.0, cx - hw * 0.98, cy + hh * 0.72, cx - hw, cy - hh * 0.12);
    g.closePath();
    if (fill) { g.fillStyle = fill; g.fill(); }
    g.strokeStyle = ink;
    g.lineWidth = Math.max(4, w * 0.048);
    g.lineJoin = "round";
    g.stroke();
  }

  function drawHairCap(g, cx, cy, w, h, angle, hairStyle, hairColor, ink) {
    const hw = w * 0.5, hh = h * 0.5;
    const lw = Math.max(4, w * 0.044);
    g.fillStyle = hairColor;
    g.strokeStyle = ink;
    g.lineWidth = lw;

    if (angle === "back") {
      // Full clean back-of-head hair silhouette with subtle nape contour (NO ear-eye ellipse)
      g.beginPath();
      g.moveTo(cx - hw * 1.02, cy - hh * 0.06);
      g.bezierCurveTo(cx - hw * 1.04, cy - hh * 1.04, cx + hw * 1.04, cy - hh * 1.04, cx + hw * 1.02, cy - hh * 0.06);
      g.bezierCurveTo(cx + hw * 1.0, cy + hh * 0.72, cx + hw * 0.54, cy + hh * 0.98, cx, cy + hh * 0.98);
      g.bezierCurveTo(cx - hw * 0.54, cy + hh * 0.98, cx - hw * 1.0, cy + hh * 0.72, cx - hw * 1.02, cy - hh * 0.06);
      g.closePath();
      g.fill(); g.stroke();
      // Keep cap visible from back angle for character consistency
      if (hairStyle === "grey_with_cap") {
        g.fillStyle = "#3d4654";
        g.beginPath();
        g.moveTo(cx - hw * 1.08, cy - hh * 0.28);
        g.quadraticCurveTo(cx, cy - hh * 1.24, cx + hw * 1.08, cy - hh * 0.28);
        g.lineTo(cx + hw * 1.02, cy + hh * 0.02);
        g.quadraticCurveTo(cx, cy - hh * 0.12, cx - hw * 1.02, cy + hh * 0.02);
        g.closePath(); g.fill(); g.stroke();
      } else {
        g.save();
        g.strokeStyle = "rgba(0,0,0,0.28)";
        g.lineWidth = lw * 0.5;
        g.beginPath();
        g.moveTo(cx - hw * 0.65, cy + hh * 0.45);
        g.quadraticCurveTo(cx, cy + hh * 0.62, cx + hw * 0.65, cy + hh * 0.42);
        g.stroke();
        g.restore();
      }
      return;
    }

    if (hairStyle === "grey_with_cap") {
      g.beginPath();
      g.moveTo(cx - hw * 1.0, cy - hh * 0.14);
      g.bezierCurveTo(cx - hw * 1.05, cy - hh * 0.95, cx + hw * 1.05, cy - hh * 0.95, cx + hw * 1.0, cy - hh * 0.14);
      g.quadraticCurveTo(cx, cy - hh * 0.46, cx - hw * 1.0, cy - hh * 0.14);
      g.closePath(); g.fill(); g.stroke();
      // Flat cap top
      g.fillStyle = "#3d4654";
      g.beginPath();
      g.moveTo(cx - hw * 1.08, cy - hh * 0.42);
      g.quadraticCurveTo(cx, cy - hh * 1.24, cx + hw * 1.08, cy - hh * 0.44);
      g.lineTo(cx + hw * 1.02, cy - hh * 0.22);
      g.quadraticCurveTo(cx, cy - hh * 0.36, cx - hw * 1.02, cy - hh * 0.22);
      g.closePath(); g.fill(); g.stroke();
      // Brim facing angle direction
      const dir = angle === "side" || angle === "three_quarter" ? 1 : -1;
      g.fillStyle = "#2b323d";
      g.beginPath();
      if (dir > 0) {
        g.moveTo(cx + hw * 0.10, cy - hh * 0.30);
        g.lineTo(cx + hw * 1.32, cy - hh * 0.22);
        g.lineTo(cx + hw * 1.18, cy - hh * 0.08);
        g.lineTo(cx + hw * 0.05, cy - hh * 0.16);
      } else {
        g.moveTo(cx - hw * 0.96, cy - hh * 0.28);
        g.lineTo(cx + hw * 0.96, cy - hh * 0.28);
        g.lineTo(cx + hw * 0.86, cy - hh * 0.11);
        g.lineTo(cx - hw * 0.86, cy - hh * 0.11);
      }
      g.closePath(); g.fill(); g.stroke();
      return;
    }

    // Default swoop hair consistent across front, 3/4, side
    const shift = angle === "side" ? hw * 0.22 : (angle === "three_quarter" ? hw * 0.12 : 0);
    g.beginPath();
    if (angle === "side") {
      g.moveTo(cx - hw * 0.96, cy + hh * 0.40);
      g.bezierCurveTo(cx - hw * 1.08, cy - hh * 0.85, cx - hw * 0.20, cy - hh * 1.16, cx + hw * 0.65, cy - hh * 1.02);
      g.lineTo(cx + hw * 1.18, cy - hh * 0.72);
      g.lineTo(cx + hw * 0.82, cy - hh * 0.46);
      g.quadraticCurveTo(cx - hw * 0.15, cy - hh * 0.62, cx - hw * 0.30, cy + hh * 0.36);
      g.closePath();
    } else {
      g.moveTo(cx - hw * 0.98, cy - hh * 0.12);
      g.bezierCurveTo(cx - hw * 1.06, cy - hh * 0.88, cx - hw * 0.50, cy - hh * 1.14, cx + hw * 0.20 + shift, cy - hh * 1.08);
      g.bezierCurveTo(cx + hw * 0.76, cy - hh * 1.04, cx + hw * 1.10, cy - hh * 0.80, cx + hw * 1.18, cy - hh * 0.68);
      g.bezierCurveTo(cx + hw * 1.08, cy - hh * 0.48, cx + hw * 0.98, cy - hh * 0.34, cx + hw * 0.94, cy - hh * 0.18);
      g.quadraticCurveTo(cx + shift * 0.5, cy - hh * 0.70, cx - hw * 0.78, cy - hh * 0.46);
      g.closePath();
    }
    g.fill(); g.stroke();
  }

  function drawFace(g, cx, cy, w, h, pose) {
    if (pose.angle === "back") return;
    const t = pose.style_tokens;
    const ink = t.ink_color || "#241726";
    const hw = w * 0.5, hh = h * 0.5;
    const expr = pose.expression || "neutral";
    const gx = (pose.gaze_x || 0) * (w * 0.08);
    const gy = (pose.gaze_y || 0) * (h * 0.06);

    const eyeOffsets = pose.angle === "side"
      ? [hw * 0.46]
      : pose.angle === "three_quarter"
        ? [-hw * 0.06, hw * 0.46]
        : [-hw * 0.26, hw * 0.26];

    const ey = cy + hh * 0.06 + gy;
    const lw = Math.max(3, w * 0.032);
    g.fillStyle = ink; g.strokeStyle = ink; g.lineCap = "round";

    for (const ox of eyeOffsets) {
      const ex = cx + ox + gx;
      if ((pose.blink || 0) > 0.5) {
        g.lineWidth = lw;
        g.beginPath(); g.moveTo(ex - w * 0.055, ey + 1); g.lineTo(ex + w * 0.055, ey + 1); g.stroke();
      } else if (expr === "shocked") {
        g.fillStyle = "#ffffff"; g.lineWidth = lw * 0.95;
        g.beginPath(); g.ellipse(ex, ey, w * 0.085, h * 0.095, 0, 0, Math.PI * 2); g.fill(); g.stroke();
        g.fillStyle = ink;
        g.beginPath(); g.arc(ex + gx * 0.15, ey, w * 0.025, 0, Math.PI * 2); g.fill();
      } else {
        g.fillStyle = ink;
        g.beginPath(); g.ellipse(ex, ey, w * 0.044, h * 0.072, 0, 0, Math.PI * 2); g.fill();
      }

      // Eyebrows
      g.lineWidth = lw * 0.95;
      const by = ey - h * 0.15;
      g.beginPath();
      if (expr === "shocked") {
        g.moveTo(ex - w * 0.085, by - h * 0.04);
        g.quadraticCurveTo(ex, by - h * 0.10, ex + w * 0.085, by - h * 0.04);
      } else if (expr === "curious" && ox >= 0) {
        g.moveTo(ex - w * 0.08, by - h * 0.02);
        g.quadraticCurveTo(ex, by - h * 0.09, ex + w * 0.08, by - h * 0.02);
      } else if (expr === "grave" || expr === "stern") {
        const slope = ox < 0 ? 1 : -1;
        g.moveTo(ex - w * 0.08, by - slope * h * 0.03);
        g.lineTo(ex + w * 0.08, by + slope * h * 0.03);
      } else {
        g.moveTo(ex - w * 0.08, by); g.lineTo(ex + w * 0.08, by);
      }
      g.stroke();
    }

    // Accessories: mustache
    const mx = pose.angle === "side" ? cx + hw * 0.56 : (pose.angle === "three_quarter" ? cx + hw * 0.24 : cx);
    if ((t.accessories || []).includes("mustache")) {
      g.fillStyle = "#8a8e94"; g.strokeStyle = ink; g.lineWidth = lw * 0.7;
      g.beginPath();
      g.moveTo(mx - w * 0.16, cy + hh * 0.44);
      g.quadraticCurveTo(mx, cy + hh * 0.28, mx + w * 0.16, cy + hh * 0.44);
      g.quadraticCurveTo(mx, cy + hh * 0.54, mx - w * 0.16, cy + hh * 0.44);
      g.closePath(); g.fill(); g.stroke();
    }

    // Mouth (viseme only when explicitly enabled & speaking!)
    const vis = pose.is_speaking ? (pose.mouth_viseme || "closed") : "closed";
    const my = cy + hh * 0.52;
    g.lineWidth = lw * 0.9;
    if (vis === "open_wide" || expr === "shocked") {
      g.fillStyle = "#5c2a30";
      g.beginPath(); g.ellipse(mx, my, w * 0.075, h * 0.055, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    } else if (vis === "open_round") {
      g.fillStyle = "#5c2a30";
      g.beginPath(); g.ellipse(mx, my, w * 0.048, h * 0.052, 0, 0, Math.PI * 2); g.fill(); g.stroke();
    } else if (vis === "wide_smile" || expr === "smile") {
      g.beginPath(); g.moveTo(mx - w * 0.12, my - h * 0.02); g.quadraticCurveTo(mx, my + h * 0.10, mx + w * 0.12, my - h * 0.02); g.stroke();
    } else if (expr === "uneasy" || expr === "grave") {
      g.beginPath(); g.moveTo(mx - w * 0.09, my + h * 0.03); g.quadraticCurveTo(mx, my - h * 0.04, mx + w * 0.09, my + h * 0.03); g.stroke();
    } else {
      g.beginPath(); g.moveTo(mx - w * 0.09, my); g.lineTo(mx + w * 0.09, my); g.stroke();
    }
  }

  function drawLimb(g, a, b, c, thickness, ink) {
    g.save();
    g.strokeStyle = ink;
    g.lineWidth = thickness;
    g.lineCap = "round";
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(a[0], a[1]);
    g.lineTo(b[0], b[1]);
    g.lineTo(c[0], c[1]);
    g.stroke();
    g.restore();
  }

  function drawTorso(g, pose) {
    const dim = pose.dimensions;
    const t = pose.style_tokens;
    const ink = t.ink_color || "#241726";
    const tt = pose.joints.torso_top;
    const pv = pose.joints.pelvis;
    const cx = (tt[0] + pv[0]) * 0.5;
    const cy = (tt[1] + pv[1]) * 0.5;
    const rx = (pose.angle === "side" ? dim.torso_width * 0.40 : dim.torso_width * 0.50);
    const ry = dim.torso_height * 0.54;

    g.save();
    g.translate(cx, cy);
    g.rotate(pose.torso_tilt_rad || 0);
    g.fillStyle = t.outfit_primary || "#2f5f6d";
    g.strokeStyle = ink;
    g.lineWidth = Math.max(4, dim.head_width * 0.045);
    g.beginPath(); g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2); g.fill(); g.stroke();

    if (pose.angle !== "back" && t.outfit_secondary) {
      g.save();
      g.beginPath(); g.ellipse(0, 0, rx - 3, ry - 3, 0, 0, Math.PI * 2); g.clip();
      const stripeX = pose.angle === "side" ? rx * 0.30 : (pose.angle === "three_quarter" ? rx * 0.16 : 0);
      const sw = pose.angle === "side" ? rx * 0.55 : rx * 0.42;
      g.fillStyle = t.outfit_secondary;
      g.fillRect(stripeX - sw * 0.5, -ry, sw, ry * 2);
      g.strokeStyle = ink; g.lineWidth = Math.max(3, dim.head_width * 0.025);
      g.strokeRect(stripeX - sw * 0.5, -ry - 4, sw, ry * 2 + 8);
      g.restore();
    }
    g.restore();
  }

  function drawHeldSocket(g, socket, ink) {
    if (!socket) return;
    const x = socket.x, y = socket.y;
    if (socket.kind === "phone") {
      g.save();
      g.translate(x, y);
      g.rotate(socket.rot || 0.08);
      g.fillStyle = "#181a24"; g.strokeStyle = ink; g.lineWidth = 4;
      g.beginPath(); g.roundRect(-24, -42, 48, 84, 8); g.fill(); g.stroke();
      g.fillStyle = "#3f6a99";
      g.fillRect(-18, -32, 36, 62);
      g.fillStyle = "#ffffff"; g.font = "bold 12px monospace"; g.textAlign = "center";
      g.fillText(socket.label || "02:13", 0, -2);
      g.restore();
    }
  }

  global.drawRigPose = function (g, pose, offsetX = 0, offsetY = 0, scale = 1) {
    const dim = pose.dimensions;
    const t = pose.style_tokens;
    const ink = t.ink_color || "#241726";
    const j = pose.joints;
    const lw = dim.limb_thickness;
    const footR = lw * 1.1;

    g.save();
    g.translate(offsetX, offsetY);
    g.scale(scale, scale);

    // Contact shadow
    if (!pose.is_sitting) {
      g.fillStyle = "rgba(28, 19, 34, 0.30)";
      g.beginPath(); g.ellipse(j.pelvis[0], dim.sole_y + 4, dim.torso_width * 0.62, 16, 0, 0, Math.PI * 2); g.fill();
    }

    const drawLegs = (which) => {
      if (which === "both" || which === "back") {
        drawLimb(g, j.hip_l, j.knee_l, j.foot_l, lw, ink);
        g.fillStyle = ink;
        g.beginPath(); g.ellipse(j.foot_l[0] + (pose.angle === "side" ? 12 : 4), j.foot_l[1] - 4, footR * 1.4, footR * 0.58, 0, 0, Math.PI * 2); g.fill();
      }
      if (which === "both" || which === "front") {
        drawLimb(g, j.hip_r, j.knee_r, j.foot_r, lw, ink);
        g.fillStyle = ink;
        g.beginPath(); g.ellipse(j.foot_r[0] + (pose.angle === "side" ? 12 : 6), j.foot_r[1] - 4, footR * 1.4, footR * 0.58, 0, 0, Math.PI * 2); g.fill();
      }
    };

    const drawArmSide = (side) => {
      const sh = side === "l" ? j.shoulder_l : j.shoulder_r;
      const el = side === "l" ? j.elbow_l : j.elbow_r;
      const ha = side === "l" ? j.hand_l : j.hand_r;
      drawLimb(g, sh, el, ha, lw * 0.88, ink);
      g.fillStyle = ink;
      g.beginPath(); g.arc(ha[0], ha[1], lw * 0.72, 0, Math.PI * 2); g.fill();
      if (pose.held_sockets && pose.held_sockets[side === "l" ? "handL" : "handR"]) {
        drawHeldSocket(g, { ...pose.held_sockets[side === "l" ? "handL" : "handR"], x: ha[0], y: ha[1] }, ink);
      }
    };

    const drawHeadGroup = () => {
      const hc = j.head_center;
      const hx = hc[0] + (pose.head_lag_x || 0);
      const hy = hc[1];
      g.save();
      g.translate(hx, hy);
      g.rotate(pose.head_tilt_rad || 0);
      const hw = pose.angle === "side" ? dim.head_width * 0.88 : dim.head_width;
      const hh = dim.head_height;
      drawBeanHead(g, 0, 0, hw, hh, ink, t.skin_color);
      drawHairCap(g, 0, 0, hw, hh, pose.angle, t.hair_style, t.hair_color, ink);
      drawFace(g, 0, 0, hw, hh, pose);
      g.restore();
    };

    for (const layer of pose.layer_order || ["legs", "torso", "arms", "head"]) {
      if (layer === "legs") drawLegs("both");
      else if (layer === "leg_back") drawLegs("back");
      else if (layer === "leg_front") drawLegs("front");
      else if (layer === "torso") drawTorso(g, pose);
      else if (layer === "arms" || layer === "arms_front") { drawArmSide("l"); drawArmSide("r"); }
      else if (layer === "arm_back") drawArmSide("l");
      else if (layer === "arm_front") drawArmSide("r");
      else if (layer === "head" || layer === "head_back") drawHeadGroup();
    }
    g.restore();
  };
})(window);
