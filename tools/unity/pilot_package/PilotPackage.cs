// Monta el piloto en un proyecto de Unity vacío (URP) y lo exporta como paquete. Lo lanza build.mjs; no va al juego.
using System; using System.Collections.Generic; using System.IO; using System.Linq;
using UnityEditor; using UnityEditor.Animations; using UnityEditor.SceneManagement; using UnityEngine; using UnityEngine.Rendering; using UnityEngine.Rendering.Universal;

public static class PilotPackage {
  const string R = "Assets/SkyApex/", E = "Riders/Pilot/", Body = R + "Models/" + E + "Pilot.fbx", Helmet = R + "Models/" + E + "PilotHelmet.fbx", Clips = R + "Animations/" + E + "Pilot_Clips.fbx", Prefab = R + "Prefabs/Riders/Pilot.prefab";
  const float VisorOpen = -58;                                                              // giro en X de Visor_Pivot con la visera abierta
  static readonly System.Globalization.CultureInfo IC = System.Globalization.CultureInfo.InvariantCulture;
  static void L(string s) => Debug.LogFormat(LogType.Log, LogOption.NoStacktrace, null, "RT {0}", s);
  static string F(Vector3 v) => string.Format(IC, "({0:F3}, {1:F3}, {2:F3})", v.x, v.y, v.z);
  static T[] All<T>(string p) where T : UnityEngine.Object => AssetDatabase.LoadAllAssetsAtPath(p).OfType<T>().ToArray();
  static Color Lin(float r, float g, float b, float a = 1) { var c = new Color(r, g, b).gamma; c.a = a; return c; }      // colores de Blender (lineales)

  public static void Setup() {                                                              // primera pasada: URP y espacio lineal
    PlayerSettings.colorSpace = ColorSpace.Linear; var rd = ScriptableObject.CreateInstance<UniversalRendererData>(); Directory.CreateDirectory("Assets/Test"); AssetDatabase.CreateAsset(rd, "Assets/Test/Renderer.asset");
    var rp = UniversalRenderPipelineAsset.Create(rd); rp.msaaSampleCount = 4; rp.shadowDistance = 12; rp.supportsHDR = true; AssetDatabase.CreateAsset(rp, "Assets/Test/URP.asset"); GraphicsSettings.defaultRenderPipeline = rp; QualitySettings.renderPipeline = rp; AssetDatabase.SaveAssets(); L("URP listo");
  }

  public static void Build() {
    ShaderUtil.allowAsyncCompilation = false; Textures(); var mats = Materials(); var av = Models(mats); var ctrl = Controller(); MakePrefab(av, ctrl);
    AssetDatabase.SaveAssets(); Check(); Shots();
    AssetDatabase.ExportPackage(R.TrimEnd('/'), "SkyApex_Pilot.unitypackage", ExportPackageOptions.Recurse); L("paquete " + (new FileInfo("SkyApex_Pilot.unitypackage").Length / 1e6).ToString("F0", IC) + " MB");
    foreach (var f in Directory.GetFiles(R, "*", SearchOption.AllDirectories).Where(f => !f.EndsWith(".meta"))) L("archivo " + f.Replace('\\', '/'));
  }

  public static void Verify() {                                                             // con el paquete recién importado en un proyecto sin nada: que no falte ninguna referencia
    var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab)); var bad = 0; var an = go.GetComponent<Animator>();
    foreach (var r in go.GetComponentsInChildren<Renderer>()) foreach (var m in r.sharedMaterials) if (!m || m.shader.name != "Universal Render Pipeline/Lit" || (m.name.EndsWith("_Coat") && !m.GetTexture("_BumpMap"))) { bad++; L("FALTA " + r.name); }
    L($"paquete importado: prefab {go.name}, avatar {an.avatar && an.avatar.isValid}, clips del controlador {string.Join(",", an.runtimeAnimatorController.animationClips.Select(c => c.name).Distinct())}, piezas {go.GetComponentsInChildren<Renderer>().Length}, referencias que faltan {bad}, scripts que faltan {go.GetComponentsInChildren<Transform>(true).Sum(t => GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject))}");
  }

  static void Textures() {
    foreach (var f in Directory.GetFiles(R + "Textures/" + E, "*.png")) {
      var t = (TextureImporter)AssetImporter.GetAtPath(f.Replace('\\', '/')); var normal = f.EndsWith("_Normal.png"); t.textureType = normal ? TextureImporterType.NormalMap : TextureImporterType.Default; t.sRGBTexture = f.EndsWith("_BaseColor.png");
      t.alphaSource = f.EndsWith("_MetallicSmoothness.png") ? TextureImporterAlphaSource.FromInput : TextureImporterAlphaSource.None; t.alphaIsTransparency = false; t.maxTextureSize = 4096; t.mipmapEnabled = true; t.streamingMipmaps = true; t.anisoLevel = 4; t.textureCompression = TextureImporterCompression.CompressedHQ; t.SaveAndReimport(); }
  }

  static Dictionary<string, Material> Materials() {
    var sh = Shader.Find("Universal Render Pipeline/Lit"); var d = new Dictionary<string, Material>(); var dir = R + "Materials/" + E; Directory.CreateDirectory(dir); AssetDatabase.Refresh();
    Material Mk(string src, string name, Action<Material> set) { var m = new Material(sh); m.SetFloat("_Smoothness", 1); set(m); UnityEditor.Rendering.Universal.ShaderGUI.LitGUI.SetMaterialKeywords(m); BaseShaderGUI.SetupMaterialBlendMode(m); AssetDatabase.CreateAsset(m, dir + name + ".mat"); d[src] = m; return m; }
    void Tex(string src, string name) => Mk(src, name, m => { Texture2D T(string k) => AssetDatabase.LoadAssetAtPath<Texture2D>(R + "Textures/" + E + name + "_" + k + ".png");
      m.SetTexture("_BaseMap", T("BaseColor")); m.SetTexture("_MetallicGlossMap", T("MetallicSmoothness")); if (T("Normal")) m.SetTexture("_BumpMap", T("Normal")); if (!T("BaseColor") || !T("MetallicSmoothness")) L("FALTA textura de " + name); });
    void Flat(string src, string name, Color c, float smooth, bool glass = false) => Mk(src, name, m => { m.SetColor("_BaseColor", c); m.SetFloat("_Smoothness", smooth); if (glass) { m.SetFloat("_Surface", 1); m.SetFloat("_Blend", 0); m.SetFloat("_BlendModePreserveSpecular", 1); m.SetFloat("_ZWrite", 0); } });
    foreach (var s in new[] { "Coat", "Gear", "Metal", "Head", "Eyes" }) Tex(s + "_Baked", "Pilot_" + s);
    Tex("Helmet_Leather_Baked", "PilotHelmet_Leather"); Tex("Helmet_Metal_Baked", "PilotHelmet_Metal");
    Flat("Thread", "Pilot_Thread", Lin(0.30f, 0.22f, 0.13f), 0.3f); Flat("Glass", "PilotHelmet_Visor", Lin(0.62f, 0.78f, 0.84f, 0.10f), 0.95f, true); Flat("Glass_Gauge", "Pilot_GaugeGlass", Lin(0.92f, 0.92f, 0.90f, 0.08f), 0.95f, true);
    Flat("Glow_Amber", "PilotHelmet_Glow", Lin(1f, 0.5f, 0.1f), 0.7f); var g = d["Glow_Amber"]; g.EnableKeyword("_EMISSION"); g.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive; g.SetColor("_EmissionColor", new Color(1f, 0.42f, 0.05f) * 4f); EditorUtility.SetDirty(g);
    return d;
  }

  static void Remap(ModelImporter m, Dictionary<string, Material> mats) {
    m.materialImportMode = ModelImporterMaterialImportMode.ImportStandard; m.importCameras = m.importLights = m.importBlendShapes = false; m.importTangents = ModelImporterTangents.CalculateMikk; m.generateMeshLods = true; m.SaveAndReimport();      // Mesh LOD: de lejos, Unity dibuja menos triángulos por su cuenta
    foreach (var s in All<Material>(m.assetPath)) if (mats.TryGetValue(s.name.Split('.')[0], out var x)) m.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), s.name), x); else L("FALTA material " + s.name);
    m.SaveAndReimport();
  }
  static Avatar Models(Dictionary<string, Material> mats) {
    var m = (ModelImporter)AssetImporter.GetAtPath(Body); m.animationType = ModelImporterAnimationType.Human; m.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel; m.importAnimation = false; m.optimizeGameObjects = false; Remap(m, mats);
    var av = All<Avatar>(Body).FirstOrDefault(); L($"avatar {av && av.isValid} humano {av && av.isHuman} huesos {(av ? av.humanDescription.human.Length : 0)}: " + string.Join(" ", av.humanDescription.human.Where(h => h.humanName is "Neck" or "Head").Select(h => h.humanName + "=" + h.boneName)));
    var h = (ModelImporter)AssetImporter.GetAtPath(Helmet); h.animationType = ModelImporterAnimationType.Generic; h.avatarSetup = ModelImporterAvatarSetup.NoAvatar; h.optimizeGameObjects = false;      // con «None», Unity tira los huesos de los tubos
    h.importAnimation = false; h.preserveHierarchy = true; Remap(h, mats);                                             // mismo giro de ejes que el cuerpo y la raíz limpia
    var c = (ModelImporter)AssetImporter.GetAtPath(Clips); c.animationType = ModelImporterAnimationType.Human; c.avatarSetup = ModelImporterAvatarSetup.CopyFromOther; c.sourceAvatar = av; c.materialImportMode = ModelImporterMaterialImportMode.None; c.SaveAndReimport();
    var mask = new AvatarMask(); mask.AddTransformPath(AssetDatabase.LoadAssetAtPath<GameObject>(Clips).transform, true); for (int i = 0; i < mask.transformCount; i++) mask.SetTransformActive(i, true);      // sin esto, los faldones y las placas no se mueven
    var cl = c.defaultClipAnimations; foreach (var a in cl) { a.name = a.takeName.Split('|').Last(); a.loopTime = true; a.lockRootRotation = a.lockRootHeightY = a.lockRootPositionXZ = true; a.keepOriginalOrientation = a.keepOriginalPositionY = a.keepOriginalPositionXZ = true; a.ConfigureClipFromMask(mask); }
    c.clipAnimations = cl; c.SaveAndReimport(); return av;
  }

  static AnimatorController Controller() {
    var k = AnimatorController.CreateAnimatorControllerAtPath(R + "Animations/" + E + "Pilot.controller"); k.AddParameter("Speed", AnimatorControllerParameterType.Float); k.AddParameter("Riding", AnimatorControllerParameterType.Bool); k.AddParameter("LookAround", AnimatorControllerParameterType.Trigger);
    var C = All<AnimationClip>(Clips).Where(x => !x.name.StartsWith("__")).ToDictionary(x => x.name); var sm = k.layers[0].stateMachine;
    var mv = k.CreateBlendTreeInController("Locomotion", out var tree, 0); tree.blendParameter = "Speed"; tree.useAutomaticThresholds = false; tree.AddChild(C["idle"], 0); tree.AddChild(C["walk"], 1.4f); tree.AddChild(C["run"], 3.4f);      // m/s de cada ciclo
    AnimatorState St(string n, string c) { var s = sm.AddState(n); s.motion = C[c]; return s; } var rd = St("Ride", "ride"); var li = St("IdleLook", "idle_look"); var lr = St("RideLook", "ride_look"); sm.defaultState = mv;
    AnimatorStateTransition Tr(AnimatorState a, AnimatorState b, string p, AnimatorConditionMode m, float v = 0) { var t = a.AddTransition(b); t.hasExitTime = p == null; t.exitTime = 0.95f; t.hasFixedDuration = true; t.duration = 0.25f; if (p != null) t.AddCondition(m, v, p); return t; }
    Tr(mv, rd, "Riding", AnimatorConditionMode.If); Tr(rd, mv, "Riding", AnimatorConditionMode.IfNot); Tr(mv, li, "LookAround", AnimatorConditionMode.If).AddCondition(AnimatorConditionMode.Less, 0.1f, "Speed"); Tr(li, mv, null, default); Tr(li, mv, "Speed", AnimatorConditionMode.Greater, 0.1f); Tr(li, rd, "Riding", AnimatorConditionMode.If);
    Tr(rd, lr, "LookAround", AnimatorConditionMode.If); Tr(lr, rd, null, default); Tr(lr, mv, "Riding", AnimatorConditionMode.IfNot); return k;
  }

  static void MakePrefab(Avatar av, AnimatorController k) {
    var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Body)); go.name = "Pilot"; var an = go.GetComponent<Animator>(); if (!an) an = go.AddComponent<Animator>(); an.avatar = av; an.runtimeAnimatorController = k; an.applyRootMotion = false;
    var h = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Helmet)); h.name = "PilotHelmet"; foreach (var a in h.GetComponentsInChildren<Animator>()) UnityEngine.Object.DestroyImmediate(a); var rot = h.transform.rotation; h.transform.SetPositionAndRotation(new Vector3(0, 1.735f, 0.060f), rot); h.transform.SetParent(go.transform.GetComponentsInChildren<Transform>().First(t => t.name == "Helmet"), true);
    foreach (var r in go.GetComponentsInChildren<SkinnedMeshRenderer>()) r.updateWhenOffscreen = false;
    Directory.CreateDirectory(Path.GetDirectoryName(Prefab)); AssetDatabase.Refresh(); PrefabUtility.SaveAsPrefabAsset(go, Prefab); UnityEngine.Object.DestroyImmediate(go);
  }

  static Transform N(GameObject go, string n) => go.GetComponentsInChildren<Transform>(true).First(x => x.name == n);
  static void Check() {
    var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab)); int tot = 0;
    foreach (var r in go.GetComponentsInChildren<Renderer>()) { var me = r is SkinnedMeshRenderer s ? s.sharedMesh : r.GetComponent<MeshFilter>().sharedMesh; var lod = Enumerable.Range(0, me.lodCount).Select(k => Enumerable.Range(0, me.subMeshCount).Sum(q => (long)me.GetLod(q, k).indexCount) / 3).ToArray(); var n = (int)lod[0]; tot += n; L($"malla {r.name} {string.Join(">", lod)} tri, uv {me.uv.Length > 0}, materiales {string.Join(",", r.sharedMaterials.Select(x => x ? x.name : "NINGUNO"))}, caja {F(r.bounds.min)}{F(r.bounds.max)}, escala {F(r.transform.lossyScale)}"); }
    L("triángulos " + tot); foreach (var n in new[] { "PilotHelmet", "Visor_Pivot", "Gear_Pinion_L", "Hose_L_0", "Hose_L_6" }) L($"nodo {n} en {F(N(go, n).position)} giro {F(N(go, n).eulerAngles)}");
    string Tree(Transform t, int d) => new string('.', d * 2) + t.name + string.Concat(t.GetComponents<Component>().Skip(1).Select(c => " [" + c.GetType().Name + "]")) + "|" + string.Concat(t.Cast<Transform>().Select(c => Tree(c, d + 1)));
    foreach (var x in Tree(N(go, "PilotHelmet"), 0).Split('|')) L("árbol " + x);
    var hs = go.GetComponentsInChildren<SkinnedMeshRenderer>().First(x => x.name == "Helmet_Hoses"); var hm = new Mesh(); hs.BakeMesh(hm, true); var hv = hm.vertices.Select(v => hs.transform.TransformPoint(v)).ToArray();      // cada hueso, en el eje de su tubo (7,8 mm de radio)
    L("tubos, de cada hueso a la goma (mm): " + string.Join(" ", hs.bones.Select(b => (hv.Min(v => (v - b.position).magnitude) * 1000).ToString("F1", IC))));
    L("reposo Neck " + F(N(go, "Neck").position) + " Head " + F(N(go, "Head").position)); var hd = N(go, "Head"); var d0 = hd.InverseTransformPoint(N(go, "PilotHelmet").position);
    foreach (var c in All<AnimationClip>(Clips).Where(x => !x.name.StartsWith("__"))) { c.SampleAnimation(go, c.length / 3);
      L($"clip {c.name} {c.length.ToString("F2", IC)} s, humano {c.isHumanMotion}, bucle {c.isLooping}, Neck {F(N(go, "Neck").position)} Head {F(N(go, "Head").position)} Helmet {F(N(go, "Helmet").position)} LeftHand {F(N(go, "LeftHand").position)}, casco-cabeza {((hd.InverseTransformPoint(N(go, "PilotHelmet").position) - d0).magnitude * 1000).ToString("F2", IC)} mm"); }
    UnityEngine.Object.DestroyImmediate(go);
  }

  static void Shots() {
    EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single); var cam = Camera.main; cam.fieldOfView = 24; cam.nearClipPlane = 0.05f; var sun = UnityEngine.Object.FindFirstObjectByType<Light>(); sun.transform.rotation = Quaternion.Euler(38, 205, 0); sun.intensity = 2.2f; sun.shadows = LightShadows.Soft;
    RenderSettings.ambientMode = AmbientMode.Trilight; RenderSettings.ambientSkyColor = new Color(0.62f, 0.68f, 0.78f); RenderSettings.ambientEquatorColor = new Color(0.5f, 0.5f, 0.52f); RenderSettings.ambientGroundColor = new Color(0.28f, 0.26f, 0.24f); DynamicGI.UpdateEnvironment();
    var go = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab)); var C = All<AnimationClip>(Clips).Where(x => !x.name.StartsWith("__")).ToDictionary(x => x.name);
    var rt = new RenderTexture(720, 900, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB) { antiAliasing = 4 }; cam.targetTexture = rt; Directory.CreateDirectory("Shots"); int i = 0; var baked = new List<GameObject>(); var v0 = N(go, "Visor_Pivot").localRotation;
    void Shot(string clip, float t, Vector3 from, Vector3 at, float visor = 0) { if (clip != null) C[clip].SampleAnimation(go, C[clip].length * t); N(go, "Visor_Pivot").localRotation = v0 * Quaternion.Euler(VisorOpen * visor, 0, 0);
      foreach (var b in baked) UnityEngine.Object.DestroyImmediate(b); baked.Clear();                                             // fuera de Play, la piel no se refresca entre capturas: se congela en mallas sueltas
      foreach (var s in go.GetComponentsInChildren<SkinnedMeshRenderer>(true)) { s.enabled = false; var me = new Mesh(); s.BakeMesh(me, true); var o = new GameObject("baked", typeof(MeshFilter), typeof(MeshRenderer)); o.transform.SetPositionAndRotation(s.transform.position, s.transform.rotation); o.transform.localScale = s.transform.lossyScale; o.GetComponent<MeshFilter>().sharedMesh = me; o.GetComponent<MeshRenderer>().sharedMaterials = s.sharedMaterials; baked.Add(o); }
      cam.transform.position = from; cam.transform.LookAt(at); for (int k = 0; k < (i == 0 ? 3 : 1); k++) cam.Render(); RenderTexture.active = rt; var tx = new Texture2D(720, 900, TextureFormat.RGB24, false); tx.ReadPixels(new Rect(0, 0, 720, 900), 0, 0); File.WriteAllBytes($"Shots/{i++:00}_{clip ?? "rest"}.png", tx.EncodeToPNG()); }
    Shot("idle", 0, new Vector3(-1.9f, 1.5f, 4.6f), new Vector3(0, 0.98f, 0)); Shot("idle", 0, new Vector3(1.6f, 1.6f, -4.6f), new Vector3(0, 0.98f, 0)); Shot("ride", 0, new Vector3(-3.6f, 1.7f, 2.4f), new Vector3(0, 1.0f, 0)); Shot("idle", 0, new Vector3(-0.75f, 1.75f, 1.5f), new Vector3(0, 1.62f, 0));
    Shot("idle_look", 0.24f, new Vector3(-0.75f, 1.75f, 1.9f), new Vector3(0, 1.55f, 0)); Shot("idle_look", 0.53f, new Vector3(-0.75f, 1.75f, 1.9f), new Vector3(0, 1.55f, 0)); Shot("idle_look", 0.74f, new Vector3(-0.75f, 1.75f, 1.9f), new Vector3(0, 1.55f, 0)); Shot("idle", 0, new Vector3(-0.75f, 1.75f, 1.9f), new Vector3(0, 1.62f, 0), 1);
    L("vistas " + i);
  }
}
