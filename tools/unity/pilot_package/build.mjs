/* Paquete de Unity del piloto (v6 del cuerpo en adelante): lo monta en un proyecto de URP temporal, lo comprueba y lo exporta.
   Uso (desde la raíz del proyecto):   node tools/unity/pilot_package/build.mjs [--keep]
     Antes: bake_body.py, bake_helmet.py y rig_run.py -- --export, que dejan los FBX y las texturas en la carpeta de proyectos de Blender.
     --keep   no borra el proyecto temporal (para repetir más deprisa)
   Deja:  <proyectos>/SkyApex_Pilot.unitypackage   se importa en Unity con doble clic; todo va a Assets/SkyApex/…/Riders/Pilot
          tools/blender/output/pilot_body/unity_*.png   capturas hechas en Unity
   Rutas: «proyectos=» y «unity=» (Unity.exe, opcional) en tools/blender/local_paths.txt. */
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, '..', '..', '..'), keep = process.argv.includes('--keep');
const local = Object.fromEntries(fs.readFileSync(path.join(ROOT, 'tools/blender/local_paths.txt'), 'utf8').split(/\r?\n/).filter(l => /^\s*[a-z_]+\s*=/i.test(l)).map(l => [l.split('=')[0].trim(), l.slice(l.indexOf('=') + 1).trim()]));
const VERSION = '6000.3.28f1', SRC = local.proyectos, UNITY = local.unity || `D:\\Herramientas\\Unity\\Editor\\${VERSION}\\Editor\\Unity.exe`, T = path.join(SRC, 'unity_pilot_tmp'), A = path.join(T, 'Assets/SkyApex'), P = 'Riders/Pilot';
const put = (from, to) => { const f = path.join(A, to); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.copyFileSync(path.join(SRC, from), f); };
fs.rmSync(path.join(T, 'Assets'), { recursive: true, force: true });
put('pilot_body.fbx', `Models/${P}/Pilot.fbx`); put('pilot_helmet.fbx', `Models/${P}/PilotHelmet.fbx`); put('pilot_body_clips.fbx', `Animations/${P}/Pilot_Clips.fbx`);
for (const [dir, sets, pre] of [['pilot_body_textures', ['Coat', 'Gear', 'Metal', 'Head', 'Eyes'], 'Pilot_'], ['pilot_helmet_textures', ['Helmet_Leather', 'Helmet_Metal'], 'Pilot']])
  for (const s of sets) for (const k of ['BaseColor', 'Normal', 'MetallicSmoothness']) if (fs.existsSync(path.join(SRC, dir, `${s}_${k}.png`))) put(`${dir}/${s}_${k}.png`, `Textures/${P}/${pre}${s}_${k}.png`);
fs.mkdirSync(path.join(T, 'Packages'), { recursive: true }); fs.mkdirSync(path.join(T, 'ProjectSettings'), { recursive: true }); fs.mkdirSync(path.join(T, 'Assets/Editor'), { recursive: true });
fs.writeFileSync(path.join(T, 'Packages/manifest.json'), JSON.stringify({ dependencies: { 'com.unity.render-pipelines.universal': '17.3.0', 'com.unity.modules.animation': '1.0.0', 'com.unity.modules.imageconversion': '1.0.0' } }));
fs.writeFileSync(path.join(T, 'ProjectSettings/ProjectVersion.txt'), `m_EditorVersion: ${VERSION}\n`); fs.copyFileSync(path.join(HERE, 'PilotPackage.cs'), path.join(T, 'Assets/Editor/PilotPackage.cs'));
let bad = false;
for (const step of ['Setup', 'Build', 'Import', 'Verify']) {                                 // las dos últimas: se borra lo montado y se importa el paquete como lo haría cualquiera
  if (step === 'Import') for (const f of ['SkyApex', 'SkyApex.meta']) fs.rmSync(path.join(T, 'Assets', f), { recursive: true, force: true });
  console.log('Unity:', step); const log = path.join(T, step + '.log'), r = spawnSync(UNITY, ['-batchmode', '-quit', '-projectPath', T, ...(step === 'Import' ? ['-importPackage', path.join(T, 'SkyApex_Pilot.unitypackage')] : ['-executeMethod', 'PilotPackage.' + step]), '-logFile', log], { stdio: 'ignore' });
  const lines = fs.existsSync(log) ? fs.readFileSync(log, 'utf8').split(/\r?\n/).filter(l => /^RT |error CS|Rig Error|^\w*Exception|human bone/.test(l)) : []; console.log([...new Set(lines)].join('\n'));
  if (r.status !== 0) { console.error(`Unity ha salido con ${r.status}; registro en ${log}`); bad = true; break; }
}
if (!bad) {
  const out = path.join(SRC, 'SkyApex_Pilot.unitypackage'); fs.copyFileSync(path.join(T, 'SkyApex_Pilot.unitypackage'), out); const o = path.join(ROOT, 'tools/blender/output/pilot_body'); fs.mkdirSync(o, { recursive: true });
  for (const f of fs.readdirSync(path.join(T, 'Shots'))) fs.copyFileSync(path.join(T, 'Shots', f), path.join(o, 'unity_' + f));
  console.log('[OK]', out); if (!keep) fs.rmSync(T, { recursive: true, force: true });
}
process.exit(bad ? 1 : 0);
