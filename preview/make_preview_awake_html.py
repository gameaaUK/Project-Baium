#!/usr/bin/env python3
"""make_preview_awake_html.py — build a self-contained baium_awake_preview.html:
three.js + GLTFLoader + OrbitControls bundled by esbuild, the retarget GLB
embedded base64, and the PHASE 3C.1 CORRECTED awakened diffuses swapped in at
runtime (data URIs). Bind pose + a subtle procedural idle (spine/head/arm/chain
oscillation) so it reads as "working"; in-game animation comes via .cal/.dbh
(not present in this glb). No network needed to open it.

usage: python3 make_preview_awake_html.py
"""
import base64, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
THREE = "/home/archeage/.hermes/hermes-agent/node_modules/three"
ESBUILD = "/home/archeage/.hermes/hermes-agent/node_modules/.bin/esbuild"
GLB = os.path.join(HERE, "..", "donor", "baium_retarget.glb")
GLB = os.path.normpath(GLB)
TEX = {
    "t00": os.path.join(HERE, "phase3c1", "baium_awake_t00_df.png"),
    "t01": os.path.join(HERE, "phase3c1", "baium_awake_t01_df.png"),
}
OUT = os.path.join(HERE, "baium_awake_preview.html")
TMP_JS = "/tmp/baium_awake_three_bundle.js"

entry = f"""
import * as THREE from '{THREE}/build/three.module.js';
import {{ GLTFLoader }} from '{THREE}/examples/jsm/loaders/GLTFLoader.js';
import {{ OrbitControls }} from '{THREE}/examples/jsm/controls/OrbitControls.js';
window.THREE = THREE; window.GLTFLoader = GLTFLoader; window.OrbitControls = OrbitControls;
"""
open("/tmp/baium_awake_entry.js", "w").write(entry)
r = subprocess.run([ESBUILD, "/tmp/baium_awake_entry.js", "--bundle", "--format=iife",
                    "--minify", f"--outfile={TMP_JS}", "--log-level=error"],
                   capture_output=True, text=True)
if r.returncode != 0:
    print("ESBUILD FAIL:", r.stderr[:2000]); sys.exit(1)
bundle = open(TMP_JS).read()
glb64 = base64.b64encode(open(GLB, "rb").read()).decode()
t00_64 = base64.b64encode(open(TEX["t00"], "rb").read()).decode()
t01_64 = base64.b64encode(open(TEX["t01"], "rb").read()).decode()

html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Baium — AWAKENED (Phase 3C.1 corrected · v1.5.22 preview)</title>
<style>
  html,body{margin:0;height:100%;background:#141418;color:#cfcfd6;font:13px/1.5 system-ui,sans-serif;overflow:hidden}
  #hud{position:fixed;top:10px;left:12px;z-index:5;background:#0009;padding:10px 14px;border-radius:8px;max-width:380px}
  #hud b{color:#fff}
  #hud .k{color:#8ad}
  #err{position:fixed;bottom:10px;left:12px;color:#f88;z-index:5;max-width:90vw;white-space:pre-wrap}
  canvas{display:block}
</style>
</head>
<body>
<div id="hud">
  <b>Baium — AWAKENED</b><br>
  Phase 3C.1 corrected brown/bronze diffuses (no grey edge bands) ·
  .chr MeshSubsets stock-layout fix v1.5.22 (b162cfea)<br>
  <span class="k">preview</span>: bind pose + procedural idle — in-game animation
  comes via .cal/.dbh (not in this file)<br>
  <span class="k">drag</span> rotate · <span class="k">wheel</span> zoom · <span class="k">right-drag</span> pan<br>
  <span class="k">S</span> skeleton · <span class="k">W</span> wireframe · <span class="k">R</span> reset · <span class="k">space</span> auto-rotate
</div>
<div id="err"></div>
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
  controls.autoRotate = true; controls.autoRotateSpeed = 1.2;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x333340, 1.5));
  const dir = new THREE.DirectionalLight(0xfff2e0, 1.5); dir.position.set(2,4,3); scene.add(dir);
  const dir2 = new THREE.DirectionalLight(0x8899ff, 0.45); dir2.position.set(-3,1,-2); scene.add(dir2);
  const grid = new THREE.GridHelper(12, 24, 0x444450, 0x2a2a33); grid.position.y = -2.95; scene.add(grid);

  const b64 = "__GLB64__";
  const t00uri = "data:image/png;base64,__T00__";
  const t01uri = "data:image/png;base64,__T01__";
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  new GLTFLoader().parse(bin.buffer, '', async (gltf) => {
    scene.add(gltf.scene);
    // ---- swap baseColor -> the Phase 3C.1 corrected awakened diffuses ----
    const tl = new THREE.TextureLoader();
    const mk = uri => { const t = tl.load(uri); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; return t; };
    const tex00 = mk(t00uri), tex01 = mk(t01uri);
    let swapped = 0;
    gltf.scene.traverse(o => {
      if (o.isMesh) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(mt => {
          if (!mt) return;
          const isT01 = /t01/i.test(mt.name || '');
          mt.map = isT01 ? tex01 : tex00;
          mt.needsUpdate = true;
          swapped++;
        });
      }
    });
    // ---- subtle procedural idle (bind pose + breathing/sway) ----
    const bones = [];
    gltf.scene.traverse(o => { if (o.isBone) bones.push(o); });
    const rest = bones.map(b => b.quaternion.clone());
    const pick = re => bones.map((b,i) => [b, i]).filter(([b]) => re.test(b.name));
    const groups = {
      spine:  pick(/Spine/i),
      head:   pick(/Head/i),
      arms:   pick(/UpperArm|Forearm/i),
      legs:   pick(/Thigh|Calf/i),
      props:  pick(/Chain|EChain|gear|item hand/i),
    };
    const anim = [];
    const GOLD = 2.399963;
    for (const [key, list] of Object.entries(groups)) {
      list.forEach(([b, i], j) => {
        const ph = (i * GOLD) % (2 * Math.PI);
        let cfg;
        if (key === 'spine') cfg = {f: 0.22, a: [0.020, 0, 0.014], f2: 0.17};
        else if (key === 'head') cfg = {f: 0.19, a: [0.016, 0, 0.012], f2: 0.23};
        else if (key === 'arms') cfg = {f: 0.26, a: [0.024, 0, 0.045], f2: 0.21};
        else if (key === 'legs') cfg = {f: 0.20, a: [0.010, 0, 0.010], f2: 0.18};
        else cfg = {f: 0.50, a: [0.070, 0, 0.060], f2: 0.43};
        anim.push({b, qi: i, ph, cfg, key});
      });
    }
    console.log('idle bones:', anim.length, 'of', bones.length, '| materials swapped:', swapped);
    const box0 = new THREE.Box3().setFromObject(gltf.scene);
    window.__diag = { mats: [], swapped: swapped, idleBones: anim.length };
    gltf.scene.traverse(o => {
      if (o.isMesh) {
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(mt => {
          const im = mt && mt.map && mt.map.image;
          window.__diag.mats.push({
            name: mt.name || '', hasMap: !!(mt && mt.map),
            src: im && im.src ? im.src.slice(0, 24) : '',
            iw: im ? im.width : 0, ih: im ? im.height : 0,
          });
        });
      }
    });
    window.__diag.bbox = { min: box0.min.toArray(), max: box0.max.toArray() };
    window.__diag.camPos = camera.position.toArray();
    window.__diag.scene = gltf.scene.parent;
    window.__diag.camera = camera;
    window.__diag.controls = controls;
    window.__diag.THREE = THREE;
    window.__diag.uriLens = { t00: t00uri.length, t01: t01uri.length };
    window.__diag.imgTest = await new Promise(res => {
      const im = new Image();
      const to = setTimeout(() => res({ ok: -1 }), 8000);
      im.onload = () => { clearTimeout(to); res({ ok: 1, w: im.width, h: im.height }); };
      im.onerror = () => { clearTimeout(to); res({ ok: 0 }); };
      im.src = t00uri;
    });
    const eu = new THREE.Euler(), q = new THREE.Quaternion();
    let frames = 0;
    (function loop(){
      requestAnimationFrame(loop);
      const t = performance.now() / 1000;
      for (const A of anim) {
        const c = A.cfg, p = A.ph + (A.key === 'arms' ? 1.7 : 0);
        eu.set(c.a[0] * Math.sin(2*Math.PI*c.f*t + p), 0,
               c.a[2] * Math.sin(2*Math.PI*c.f2*t + p*1.3));
        q.setFromEuler(eu);
        A.b.quaternion.copy(rest[A.qi]).multiply(q);
      }
      controls.update();
      renderer.render(scene, camera);
      if (++frames === 3) window.__READY = true;
    })();
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const c = box.getCenter(new THREE.Vector3());
    const s = box.getSize(new THREE.Vector3());
    controls.target.copy(c);
    camera.position.set(c.x + s.x*1.6, c.y + s.y*0.30, c.z + s.z*2.6);
    controls.update();
    const home = camera.position.clone();
    let skeletonOn = false, wireOn = false;
    const meshes = [];
    gltf.scene.traverse(o => { if (o.isMesh) meshes.push(o); });
    addEventListener('keydown', e => {
      const k = e.key.toLowerCase();
      if (k === 's') { skeletonOn = !skeletonOn;
        meshes.forEach(m => { m.visible = !skeletonOn; });
        if (!scene.getObjectByName('__skel')) {
          const h = new THREE.SkeletonHelper(gltf.scene); h.name='__skel'; scene.add(h);
        } else scene.getObjectByName('__skel').visible = skeletonOn;
      }
      if (k === 'w') { wireOn = !wireOn;
        meshes.forEach(m => { (Array.isArray(m.material)?m.material:[m.material]).forEach(mt => mt.wireframe = wireOn); }); }
      if (k === 'r') { camera.position.copy(home); controls.target.copy(c); }
      if (e.code === 'Space') { controls.autoRotate = !controls.autoRotate; e.preventDefault(); }
    });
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
open(OUT, "w").write(html)
print(f"PREVIEW_DONE {OUT} size={os.path.getsize(OUT)}")