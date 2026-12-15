#!/usr/bin/env python3
"""make_preview_animated_html.py — self-contained baium_awake_animated.html:
the retarget GLB + Phase 3C.1 corrected diffuses + the REAL anthalon animations
(fist_ba_spawn + dead_01) parsed from .caf and embedded as three.js clips.

Space mapping (empirically settled 2026-12-15 by comparing the caf t=0 quats
against anthalon's OWN rest pose: conjugated 35-46 deg vs direct 93-99 deg):
the .caf quats are absolute local rotations in CRY space (Z-up); the glb is
Y-up; q_glb = S^-1 * q_cry * S with S = RotX(+90), and positions
v_glb = (vx, vz, -vy). The in-game client binds the same quats directly onto
the .chr (cry space) — no conjugation there.

usage: python3 make_preview_animated_html.py
"""
import base64, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
THREE = "/home/archeage/.hermes/hermes-agent/node_modules/three"
ESBUILD = "/home/archeage/.hermes/hermes-agent/node_modules/.bin/esbuild"
GLB = os.path.normpath(os.path.join(HERE, "..", "donor", "baium_retarget.glb"))
TEX = {
    "t00": os.path.join(HERE, "phase3c1", "baium_awake_t00_df.png"),
    "t01": os.path.join(HERE, "phase3c1", "baium_awake_t01_df.png"),
}
ANIM = "/home/archeage/.hermes/cache/scratch/anim_tracks.json"
OUT = os.path.join(HERE, "baium_awake_animated.html")
TMP_JS = "/tmp/baium_anim_three_bundle.js"

entry = f"""
import * as THREE from '{THREE}/build/three.module.js';
import {{ GLTFLoader }} from '{THREE}/examples/jsm/loaders/GLTFLoader.js';
import {{ OrbitControls }} from '{THREE}/examples/jsm/controls/OrbitControls.js';
window.THREE = THREE; window.GLTFLoader = GLTFLoader; window.OrbitControls = OrbitControls;
"""
open("/tmp/baium_anim_entry.js", "w").write(entry)
r = subprocess.run([ESBUILD, "/tmp/baium_anim_entry.js", "--bundle", "--format=iife",
                    "--minify", f"--outfile={TMP_JS}", "--log-level=error"],
                   capture_output=True, text=True)
if r.returncode != 0:
    print("ESBUILD FAIL:", r.stderr[:2000]); sys.exit(1)
bundle = open(TMP_JS).read()
glb64 = base64.b64encode(open(GLB, "rb").read()).decode()
t00_64 = base64.b64encode(open(TEX["t00"], "rb").read()).decode()
t01_64 = base64.b64encode(open(TEX["t01"], "rb").read()).decode()
anim = json.load(open(ANIM))

html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Baium — AWAKENED · animated (anthalon spawn + death)</title>
<style>
  html,body{margin:0;height:100%;background:#141418;color:#cfcfd6;font:13px/1.5 system-ui,sans-serif;overflow:hidden}
  #hud{position:fixed;top:10px;left:12px;z-index:5;background:#0009;padding:10px 14px;border-radius:8px;max-width:420px}
  #hud b{color:#fff}
  #hud .k{color:#8ad}
  #ctl{position:fixed;bottom:12px;left:50%;transform:translateX(-50%);z-index:5;background:#000a;padding:8px 12px;border-radius:8px;display:flex;gap:8px;align-items:center}
  #ctl button{background:#2a2a33;color:#e8e8f0;border:1px solid #4a4a58;border-radius:6px;padding:6px 12px;font:12px system-ui;cursor:pointer}
  #ctl button:hover{background:#3a3a46}
  #ctl button.on{background:#5a3a2a;border-color:#8a5a3a}
  #bar{width:180px;height:6px;background:#2a2a33;border-radius:3px;overflow:hidden}
  #barf{height:100%;width:0;background:#c87a3a}
  #err{position:fixed;bottom:60px;left:12px;color:#f88;z-index:5;max-width:90vw;white-space:pre-wrap}
  canvas{display:block}
</style>
</head>
<body>
<div id="hud">
  <b>Baium — AWAKENED · animated</b><br>
  Real Lineage/ArcheAge animations from the client pak: <span class="k">fist_ba_spawn</span> (소환) +
  <span class="k">dead_01</span> (사망) — anthalon's set, crc32(bone-name) bound onto the
  Baium retarget skeleton (40 body bones; robe/tail/item bones are anthalon-only).<br>
  Phase 3C.1 corrected brown/bronze diffuses · .chr b162cfea (MeshSubsets stock-layout fix)<br>
  <span class="k">drag</span> rotate · <span class="k">wheel</span> zoom · <span class="k">S</span> skeleton · <span class="k">W</span> wireframe · <span class="k">R</span> reset
</div>
<div id="ctl">
  <button id="bSpawn">▶ Spawn</button>
  <button id="bSpawnL">⟳ Spawn loop</button>
  <button id="bDeath">▶ Death</button>
  <button id="bDeathL">⟳ Death loop</button>
  <button id="bStop">■ Stop</button>
  <div id="bar"><div id="barf"></div></div>
</div>
<div id="err"></div>
<script id="animdata" type="application/json">__ANIM__</script>
<script>__BUNDLE__</script>
<script>
(function(){
  const err = m => { document.getElementById('err').textContent = m; console.error(m); };
  window.addEventListener('error', e => err('ERROR: ' + e.message));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x1b1b20);
  const camera = new THREE.PerspectiveCamera(45, innerWidth/innerHeight, 0.01, 200);
  const renderer = new THREE.WebGLRenderer({antialias:true});
  renderer.setSize(innerWidth, innerHeight);
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  document.body.appendChild(renderer.domElement);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.autoRotate = true; controls.autoRotateSpeed = 0.8;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x333340, 1.5));
  const dir = new THREE.DirectionalLight(0xfff2e0, 1.5); dir.position.set(2,4,3); scene.add(dir);
  const dir2 = new THREE.DirectionalLight(0x8899ff, 0.45); dir2.position.set(-3,1,-2); scene.add(dir2);
  const grid = new THREE.GridHelper(12, 24, 0x444450, 0x2a2a33); grid.position.y = -2.95; scene.add(grid);

  const ANIM = JSON.parse(document.getElementById('animdata').textContent);
  const S  = new THREE.Quaternion(0.7071067811865476, 0, 0, 0.7071067811865476);
  const SI = S.clone().invert();
  const tmpQ = new THREE.Quaternion();
  // GLTFLoader sanitizes node names (PropertyBinding.sanitizeNodeName:
  // whitespace -> '_'); track names must match the SANITIZED bone names.
  const san = s => s.replace(/\s/g, '_');

  function buildClip(name, data){
    const tracks = [];
    const dur = data.duration;
    for (const [bone, keys] of Object.entries(data.tracks)){
      const times = keys.map(k => k[0]);
      const vals = [];
      for (const k of keys){
        // cry-space absolute local quat -> glb space: q' = S^-1 q S
        tmpQ.set(k[1], k[2], k[3], k[4]);
        const q = SI.clone().multiply(tmpQ).multiply(S);
        vals.push(q.x, q.y, q.z, q.w);
      }
      tracks.push(new THREE.QuaternionKeyframeTrack(san(bone) + '.quaternion', times, vals));
    }
    for (const [bone, keys] of Object.entries(data.pos_tracks || {})){
      const times = keys.map(k => k[0]);
      const vals = [];
      for (const k of keys){
        // cry (x,y,z) -> glb (x, z, -y)
        vals.push(k[1], k[3], -k[2]);
      }
      tracks.push(new THREE.VectorKeyframeTrack(san(bone) + '.position', times, vals));
    }
    return new THREE.AnimationClip(name, dur, tracks);
  }

  const b64 = "__GLB64__";
  const t00uri = "data:image/png;base64,__T00__";
  const t01uri = "data:image/png;base64,__T01__";
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  new GLTFLoader().parse(bin.buffer, '', async (gltf) => {
    scene.add(gltf.scene);
    const tl = new THREE.TextureLoader();
    const mk = uri => { const t = tl.load(uri); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; return t; };
    const tex00 = mk(t00uri), tex01 = mk(t01uri);
    let swapped = 0;
    gltf.scene.traverse(o => {
      if (o.isMesh){
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(mt => { if (!mt) return;
          mt.map = /t01/i.test(mt.name || '') ? tex01 : tex00; mt.needsUpdate = true; swapped++; });
      }
    });
    const clips = [];
    for (const name of Object.keys(ANIM)){
      try { clips.push(buildClip(name, ANIM[name])); }
      catch (e){ err('clip build failed for ' + name + ': ' + e.message); }
    }
    const mixer = new THREE.AnimationMixer(gltf.scene);
    const actions = {};
    for (const c of clips){
      const a = mixer.clipAction(c);
      actions[c.name] = a;
    }
    const barf = document.getElementById('barf');
    let current = null, looping = false;
    function stopAll(){
      for (const k in actions){ actions[k].stop(); actions[k].time = 0; actions[k].weight = 1; }
      current = null;
      document.querySelectorAll('#ctl button.on').forEach(b => b.classList.remove('on'));
    }
    function play(name, loop, btn){
      stopAll();
      const a = actions[name];
      if (!a) return;
      a.reset(); a.loop = loop ? THREE.LoopRepeat : THREE.LoopOnce;
      a.clampWhenFinished = !loop;
      a.play();
      current = name; looping = loop;
      if (btn) btn.classList.add('on');
    }
    document.getElementById('bSpawn').onclick  = () => play('spawn', false, document.getElementById('bSpawn'));
    document.getElementById('bSpawnL').onclick = () => play('spawn', true,  document.getElementById('bSpawnL'));
    document.getElementById('bDeath').onclick  = () => play('death', false, document.getElementById('bDeath'));
    document.getElementById('bDeathL').onclick = () => play('death', true,  document.getElementById('bDeathL'));
    document.getElementById('bStop').onclick   = () => stopAll();
    addEventListener('keydown', e => {
      if (e.code === 'Space'){ controls.autoRotate = !controls.autoRotate; e.preventDefault(); }
      if (e.key.toLowerCase() === 's'){ skelOn = !skelOn;
        meshes.forEach(m => { m.visible = !skelOn; });
        if (!scene.getObjectByName('__skel')){ const h = new THREE.SkeletonHelper(gltf.scene); h.name='__skel'; scene.add(h); }
        else scene.getObjectByName('__skel').visible = skelOn; }
      if (e.key.toLowerCase() === 'w'){ wireOn = !wireOn;
        meshes.forEach(m => { (Array.isArray(m.material)?m.material:[m.material]).forEach(mt => mt.wireframe = wireOn); }); }
    });
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const c = box.getCenter(new THREE.Vector3());
    const s = box.getSize(new THREE.Vector3());
    controls.target.copy(c);
    camera.position.set(c.x + s.x*1.6, c.y + s.y*0.30, c.z + s.z*2.6);
    controls.update();
    let skelOn = false, wireOn = false;
    const meshes = [];
    gltf.scene.traverse(o => { if (o.isMesh) meshes.push(o); });

    // motion probe: sample two bones' quaternions at t0 vs t1s
    const probeBones = Object.keys(ANIM.spawn.tracks);
    const boneObjs = {};
    for (const bn of probeBones){
      gltf.scene.traverse(o => { if (o.isBone && o.name === san(bn)) boneObjs[bn] = o; });
    }
    const q0snap = {};
    for (const bn in boneObjs) q0snap[bn] = boneObjs[bn].quaternion.toArray();

    window.__diag = {
      swapped, clips: clips.map(cl => ({name: cl.name, duration: cl.duration, tracks: cl.tracks.length})),
      bones: Object.keys(boneObjs).length,
    };
    const allBones = [];
    gltf.scene.traverse(o => { if (o.isBone) allBones.push(o.name); });
    window.__diag.allBoneCount = allBones.length;
    window.__diag.allBoneSample = allBones.slice(0, 12);
    window.__diag.hasPelvis = allBones.includes('Bip01 Pelvis');
    window.__diag.hasThigh = allBones.includes('Bip01 L Thigh');
    let frames = 0;
    const clock = new THREE.Clock();
    // autoplay spawn once on load
    play('spawn', false, document.getElementById('bSpawn'));
    (function loop(){
      requestAnimationFrame(loop);
      const dt = clock.getDelta();
      mixer.update(dt);
      if (current && actions[current]){
        const a = actions[current];
        const d = a.getClip().duration;
        barf.style.width = Math.min(100, (a.time / d) * 100) + '%';
      }
      controls.update();
      renderer.render(scene, camera);
      if (frames === 45){
        // ~1.5 s in: did the bones move?
        let moved = 0;
        for (const bn in boneObjs){
          const q = boneObjs[bn].quaternion;
          const q0 = q0snap[bn];
          const dot = Math.abs(q.x*q0[0] + q.y*q0[1] + q.z*q0[2] + q.w*q0[3]);
          if (dot < 0.999) moved++;
        }
        window.__diag.moved = moved;
        window.__diag.probeBones = probeBones;
      }
      if (++frames === 90) window.__READY = true;
    })();
  }, e => err('GLTF parse failed: ' + (e && e.message || e)));
  addEventListener('resize', () => {
    camera.aspect = innerWidth/innerHeight; camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });
})();
</script>
</body>
</html>
"""
html = html.replace("__BUNDLE__", bundle).replace("__GLB64__", glb64)
html = html.replace("__T00__", t00_64).replace("__T01__", t01_64)
html = html.replace("__ANIM__", json.dumps(anim))
open(OUT, "w").write(html)
print(f"PREVIEW_DONE {OUT} size={os.path.getsize(OUT)}")