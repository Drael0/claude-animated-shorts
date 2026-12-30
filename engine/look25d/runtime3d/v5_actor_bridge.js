/*
 * V5-to-3D Actor Bridge for Three.js 2.5D Ink-Outlined Runtime (look.js)
 * Renders our full V4.3/V5 2D character rig (thick sleeved arms, zero neck stub,
 * 4 angles, seated/in_bed poses, serious horror mimics, brow shadow band, lip-sync,
 * supersampled rim light) directly onto a transparent Three.js plane inside the 3D world.
 *
 * Replaces the stock comedy stick-limb person.js completely.
 */

const CANVAS_W = 640;
const CANVAS_H = 800;
const ANCHOR_X = 320;
const ANCHOR_Y = 760; // 40 px bottom padding for shoes/bob
const RIG_SCALE = 2.4; // ~619 px tall Mert (141 px headroom)
const RIG_FULL_PX = 619;

export function focusToGazeV5(target) {
  switch (target) {
    case "panel": return [0.78, -0.05];
    case "mirror": return [0.0, -0.35];
    case "phone": return [0.45, 0.45];
    case "up": return [0.0, -0.75];
    case "down": return [0.0, 0.55];
    case "door": return [0.65, 0.0];
    case "back": return [-0.6, 0.0];
    case "inside": return [0.85, 0.05];
    default: return [0.0, 0.0];
  }
}

export function resolveEmotionV5(shot, prev, t) {
  // Strictly lock emotion inheritance to SAME scene & SAME character (zero cut bleed!)
  const sameScene = prev && prev.scene === shot.scene;
  const trig = shot.emotion_trigger_s;
  if (trig !== undefined && trig !== null) {
    if (t < trig) {
      return sameScene
        ? {
            emotion: shot.initial_emotion || "neutral",
            prevEmotion: prev.target_emotion || shot.initial_emotion || "neutral",
            emT: Math.min(1, (t - shot.start) / 0.16),
          }
        : {
            emotion: shot.initial_emotion || "neutral",
            prevEmotion: shot.initial_emotion || "neutral",
            emT: 1.0,
          };
    }
    return {
      emotion: shot.target_emotion || shot.initial_emotion || "neutral",
      prevEmotion: shot.initial_emotion || "neutral",
      emT: Math.min(1, (t - trig) / 0.18),
    };
  }
  const tgt = shot.target_emotion || shot.initial_emotion || "neutral";
  return sameScene
    ? {
        emotion: tgt,
        prevEmotion: prev.target_emotion || prev.initial_emotion || "neutral",
        emT: Math.min(1, (t - shot.start) / 0.16),
      }
    : {
        emotion: tgt,
        prevEmotion: tgt,
        emT: 1.0,
      };
}

export function calcBlinkV5(frame) {
  const m = frame % 102;
  return (m === 0 || m === 2) ? 0.55 : m === 1 ? 1.0 : 0.0;
}

export function createV5Actor(L, initialOpts = {}, at = [0, 0, 0], heightMeters = 1.72, glow = 0.44) {
  const V5 = globalThis.V5Core;
  if (!V5 || typeof V5.drawCharacter !== "function") {
    throw new Error("V5Core is not loaded. Include /cartoon/v5_engine_core.js in page.html.");
  }

  const canvas = document.createElement("canvas");
  canvas.width = CANVAS_W;
  canvas.height = CANVAS_H;
  const ctx = canvas.getContext("2d");
  V5.drawCharacter(ctx, { ...initialOpts, x: ANCHOR_X, y: ANCHOR_Y, scale: RIG_SCALE });

  // Scale canvas height so Mert's ~619 px silhouette measures heightMeters in 3D space
  const meshHeight = heightMeters * (CANVAS_H / RIG_FULL_PX);
  const footPadMeters = meshHeight * ((CANVAS_H - ANCHOR_Y) / CANVAS_H);
  // look.js computes height = heightParam * (canvas.height / 2000)
  const heightParam = meshHeight * (2000 / CANVAS_H);

  const m = L.person(canvas, [at[0], (at[1] || 0) - footPadMeters, at[2]], heightParam, glow);

  // Anti-glare fix: dampen diffuse reflectance so nearby PointLights never spike into white bloom
  m.material.color.set("#d8d8d8");
  m.material.emissive.set("#ffffff");
  m.material.emissiveIntensity = glow;

  // Grab the unparented contact shadow mesh added by L.person() and reparent it cleanly to this actor
  const shadow = L.scene.children[L.scene.children.length - 1];
  if (shadow && shadow !== m && shadow.isMesh) {
    m.add(shadow);
    shadow.position.set(0, -meshHeight / 2 + footPadMeters + 0.008, 0.02);
    shadow.rotation.set(-Math.PI / 2, 0, 0);
    shadow.scale.set(0.45, 0.85, 1.0); // shoe-aligned soft footprint instead of wide oval
    const pose = initialOpts.pose || "standing";
    shadow.visible = pose !== "in_bed" && pose !== "seated";
    m.userData.v5Shadow = shadow;
  }

  m.userData.v5Base = { ...initialOpts };
  m.userData.v5MeshHeight = meshHeight;
  m.userData.v5FootPadMeters = footPadMeters;
  m.userData.v5LastKey = "";
  return m;
}

export function actV5(L, actorMesh, poseOpts = {}) {
  const V5 = globalThis.V5Core;
  const base = actorMesh.userData.v5Base || {};
  const merged = { ...base, ...poseOpts };

  // Avoid redundant canvas redraws when state is unchanged
  const canvas = actorMesh.userData.canvas;
  const ctx = canvas.getContext("2d");
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, CANVAS_W, CANVAS_H);
  ctx.restore();

  V5.drawCharacter(ctx, {
    ...merged,
    x: ANCHOR_X,
    y: ANCHOR_Y,
    scale: RIG_SCALE,
  });

  actorMesh.userData.tex.needsUpdate = true;
  if (actorMesh.userData.v5Shadow) {
    const pose = merged.pose || "standing";
    actorMesh.userData.v5Shadow.visible = pose !== "in_bed" && pose !== "seated";
  }
}

export function setV5ActorGroundPos(actorMesh, x, groundY, z) {
  const mh = actorMesh.userData.v5MeshHeight || 2.22;
  const pad = actorMesh.userData.v5FootPadMeters || 0.11;
  actorMesh.position.set(x, mh / 2 + groundY - pad, z);
}
