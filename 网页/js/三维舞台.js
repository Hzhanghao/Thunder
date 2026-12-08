// 3D 舞台：一个 pane 一个透明背景的 three.js 场景
// 支持 .vrm（three-vrm）和 .glb（Ready Player Me 等标准人形模型）
// 关键约束：透明背景，不能出现任何"视频框/画布边框"

const IDLE_BONES = [
  'chest', 'Chest', 'Spine1', 'Spine', 'spine',
  'J_Bip_C_Chest', 'J_Bip_C_Spine',
];

// 肩部披肩跟随手臂：右肩布料原本挂在锁骨上，抬臂时不会跟着走。
// 复原方法：把这里改成 false（或运行时 stage.setShoulderClothFollow(false)），刷新即可回到原状。
const 肩部衣服跟随手臂 = true;

// 手部碰撞：动作播放中把靠后的手沿深度后移，避免前后重合穿模。关闭改成 false。
const 手部碰撞 = true;

export class Stage {
  constructor(paneEl, role = 'avatar') {
    this.pane = paneEl;
    this.role = role;
    this.canvas = paneEl.querySelector('canvas');
    this.hint = paneEl.querySelector('.pane-hint');
    this.loaded = false;
    this.mixer = null;
    this.vrm = null;
    this.disposables = [];
    this._raf = null;
    this._lastClip = null;
    this._droppedTracks = 0;
  }

  async init() {
    const THREE = await import('three');
    this.THREE = THREE;

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      alpha: true,
      antialias: true,
      preserveDrawingBuffer: false,
    });
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(30, 1, 0.01, 200);

    const hemi = new THREE.HemisphereLight(0xffffff, 0x3a4252, 2.2);
    const key = new THREE.DirectionalLight(0xffffff, 2.0);
    key.position.set(2, 4, 5);
    const fill = new THREE.DirectionalLight(0xbcd4ff, 0.9);
    fill.position.set(-3, 2, 2);
    const rim = new THREE.DirectionalLight(0xffffff, 1.1);
    rim.position.set(0, 2, -4);
    this.scene.add(hemi, key, fill, rim);

    this.clock = new THREE.Clock();

    // 视角控制：右键拖动旋转、滚轮缩放、中键平移
    try {
      const { OrbitControls } = await import('three/addons/controls/OrbitControls.js');
      const controls = new OrbitControls(this.camera, this.canvas);
      controls.enableDamping = true;
      controls.dampingFactor = 0.08;
      controls.mouseButtons = {
        LEFT: null,
        MIDDLE: THREE.MOUSE.PAN,
        RIGHT: THREE.MOUSE.ROTATE,
      };
      controls.enablePan = true;
      controls.rotateSpeed = -1; // 反向：鼠标/触控板的旋转方向跟游戏一致
      controls.enableZoom = false; // 滚轮/触控板由下面的自定义逻辑接管
      controls.minDistance = 0.15;
      controls.maxDistance = 40;
      this.controls = controls;
      this.canvas.addEventListener('contextmenu', (e) => e.preventDefault());

      // 触控板 / 鼠标滚轮：双指滑动旋转视角，捏合（Ctrl+滚轮）缩放
      let 累积 = { x: 0, y: 0 };
      let 待处理 = false;
      const 应用 = () => {
        待处理 = false;
        const c = this.controls;
        if (!c) return;
        const THREE = this.THREE;
        const offset = new THREE.Vector3().subVectors(this.camera.position, c.target);
        const sph = new THREE.Spherical().setFromVector3(offset);
        sph.theta += 累积.x * 0.0045;   // 方向反过来，贴合游戏手感
        sph.phi = Math.max(0.08, Math.min(Math.PI - 0.08, sph.phi + 累积.y * 0.0035));
        offset.setFromSpherical(sph);
        this.camera.position.copy(c.target).add(offset);
        this.camera.lookAt(c.target);
        c.update();
        累积 = { x: 0, y: 0 };
      };

      this.canvas.addEventListener('wheel', (e) => {
        e.preventDefault();
        if (!this.controls) return;
        // 触控板捏合：浏览器会带 ctrlKey，当成缩放
        if (e.ctrlKey) {
          const k = e.deltaY > 0 ? 1.06 : 0.94;
          const offset = new THREE.Vector3().subVectors(this.camera.position, this.controls.target);
          const len = Math.max(0.2, Math.min(40, offset.length() * k));
          offset.setLength(len);
          this.camera.position.copy(this.controls.target).add(offset);
          this.camera.lookAt(this.controls.target);
          this.controls.update();
          return;
        }
        累积.x += e.deltaX || 0;
        累积.y += e.deltaY || 0;
        if (!待处理) { 待处理 = true; requestAnimationFrame(应用); }
      }, { passive: false });
    } catch (e) {
      console.warn('[视角] 控制器加载失败：', e?.message || e);
    }

    this._observeResize();
    this._loop();
    return true;
  }

  _observeResize() {
    const resize = () => {
      const w = this.pane.clientWidth || 1;
      const h = this.pane.clientHeight || 1;
      this.renderer.setSize(w, h, false);
      this.camera.aspect = w / h;
      this.camera.updateProjectionMatrix();
    };
    resize();
    if ('ResizeObserver' in window) {
      new ResizeObserver(resize).observe(this.pane);
    } else {
      window.addEventListener('resize', resize);
    }
  }

  _loop() {
    const THREE = this.THREE;
    const tick = () => {
      this._raf = requestAnimationFrame(tick);
      const dt = this.clock.getDelta();
      const t = this.clock.elapsedTime;

      if (this.mixer) this.mixer.update(dt);
      if (this.mixer && this._signAction) this._resolveHandCollision(dt);
      if (this.controls) this.controls.update();

      // 手语动作播完了，自动回到待机（停止动作，避免残留在混合器里叠加）
      if (this._signAction && !this._signAction.isRunning()) {
        const finished = this._signAction;
        this._signAction = null;
        this._resetHandOffsets();
        try { finished.stop(); } catch { /* 已停止 */ }
        this._signActions?.delete(finished);
        this._startIdle();
      }

      // 很轻的呼吸感，避免站成一尊雕像
      if (this.loaded && this.idleBone) {
        this.idleBone.rotation.x = this.idleBase.x + Math.sin(t * 0.9) * 0.012;
      }

      // VRM 眨眼
      if (this.vrm && this.vrm.expressionManager) {
        const phase = t % 4.2;
        const v = phase < 0.13 ? Math.sin((phase / 0.13) * Math.PI) : 0;
        try {
          this.vrm.expressionManager.setValue('blink', v);
        } catch {
          /* 没有 blink 就忽略 */
        }
        this.vrm.update(dt);
      }

      this.renderer.render(this.scene, this.camera);
    };
    tick();
  }

  async loadModel(url) {
    const THREE = this.THREE;
    const isVRM = /\.vrm(\?|$)/i.test(url);
    const isFBX = /\.fbx(\?|$)/i.test(url);
    this.isFBX = isFBX;

    let model;
    let animations = [];

    if (isFBX) {
      // FBX：原神/MMD 导出的模型常见格式
      const { FBXLoader } = await import('three/addons/loaders/FBXLoader.js');
      const fbxLoader = new FBXLoader();
      // 让贴图按 fbx 所在目录去找
      const baseDir = url.slice(0, url.lastIndexOf('/') + 1);
      fbxLoader.setResourcePath(baseDir);
      const obj = await fbxLoader.loadAsync(url);
      model = obj;
      animations = obj.animations || [];
      await this._bindFBXTextures(model, baseDir);
      // 原神/MMD 模型是描边色阶材质，用普通灯照会过曝发白，这里换成卡通材质并压暗灯光
      this._toonify(model);
      const 合成数 = await this._applyLightmaps(model, baseDir);
      if (合成数) console.log('[avatar] Lightmap 合成材质数: ' + 合成数);
      this._dimLights();
    } else {
      const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
      const loader = new GLTFLoader();

      if (isVRM) {
        const { VRMLoaderPlugin, VRMUtils } = await import('@pixiv/three-vrm');
        loader.register((parser) => new VRMLoaderPlugin(parser));
        this._VRMUtils = VRMUtils;
      }

      const gltf = await loader.loadAsync(url);
      model = gltf.scene || gltf.scenes[0];
      animations = gltf.animations || [];

      if (isVRM && gltf.userData.vrm) {
        this.vrm = gltf.userData.vrm;
        try {
          this._VRMUtils?.rotateVRM0?.(this.vrm);
        } catch {
          /* VRM1 不需要旋转 */
        }
      }
    }

    if (!model) throw new Error('模型为空');

    model.traverse((o) => {
      if (o.isMesh || o.isSkinnedMesh) {
        o.frustumCulled = false;
        if (o.material) o.material.side = THREE.FrontSide;
      }
      if (o.isBone && !this.idleBone && IDLE_BONES.includes(o.name)) {
        this.idleBone = o;
        this.idleBase = { x: o.rotation.x, y: o.rotation.y, z: o.rotation.z };
      }
    });

    this.scene.add(model);
    this.model = model;
    this._ensureUniqueBoneNames();
    this._handOrig = null;
    this._bindShoulderCloth();
    this.mixer = new THREE.AnimationMixer(model);
    this.animations = animations;

    // 有自带待机动作就播它（比把 T-pose 硬掰成 A-pose 自然得多）
    this._buildAnimTargets();
    this._startIdle();
    this.mixer.update(0);
    try { this.vrm?.update(0); } catch { /* 非 VRM */ }

    if (this.role === 'hand') this._frameHand();
    else this._frame(model);

    // 记录"初始正常状态"，之后预览结束 / 点恢复都回到这里
    this._captureRestPose();

    this.loaded = true;
    if (this.hint) this.hint.classList.add('hidden');
    return true;
  }

  /** 起待机动作：优先找 Idle，没有自带动画才手动摆 A-pose */
  _startIdle() {
    if (!this.animations.length) {
      // 有初始姿势就恢复初始姿势；千万别在上一帧基础上再叠 A-pose（会越叠越歪）
      if (this._restoreRestPose()) return;
      this._aPose();
      return;
    }
    let i = this.animations.findIndex((a) => /idle|stand|wait|rest/i.test(a.name || ''));
    if (i < 0) i = 0;
    this.idleIndex = i;
    try {
      const a = this.mixer.clipAction(this.animations[i]);
      a.reset();
      a.setLoop(this.THREE.LoopRepeat, Infinity);
      a.play();
      this.idleAction = a;
    } catch {
      this._aPose();
    }
  }

  /** 在骨骼里找第一个名字匹配的节点 */
  _findBone(re) {
    let hit = null;
    this.model?.traverse((o) => {
      if (!hit && o.isBone && re.test(o.name)) hit = o;
    });
    return hit;
  }

  /** 把不同模型的骨骼命名统一成一种写法（Mixamo / VRM / VRoid 三套命名都能认） */
  _normBone(n) {
    let s = String(n)
      .toLowerCase()
      .replace(/^mixamorig[:_]?/, '')
      .replace(/^bip\d+_?/, '')   // Bip001_L_Hand
      .replace(/^j_bip_/, '')     // J_Bip_L_Hand
      .replace(/^l_/, 'left')
      .replace(/^r_/, 'right');
    return s.replace(/[_:\s]/g, '');
  }

  /** 按候选名字列表找骨骼，三家命名都能命中 */
  _findByNames(list) {
    const want = new Set(list.map((s) => this._normBone(s)));
    let hit = null;
    this.model?.traverse((o) => {
      if (!hit && o.isBone && want.has(this._normBone(o.name))) hit = o;
    });
    return hit;
  }

  /**
   * 原神模型专用：Diffuse 只有灰白底，真正的颜色在 Lightmap 里。
   * 这里把两张图在浏览器里"相乘"合成一张，颜色就能回来。
   */
  async _applyLightmaps(model, baseDir) {
    const THREE = this.THREE;
    let manifest = null;
    try {
      const r = await fetch(baseDir + encodeURIComponent('贴图清单.json'), { cache: 'no-store' });
      if (r.ok) manifest = await r.json();
    } catch { /* 没清单就跳过 */ }
    if (!manifest || !manifest['贴图']) return 0;

    const loader = new THREE.TextureLoader();
    const 载入 = (file) => new Promise((res) => {
      if (!file) return res(null);
      loader.load(encodeURI(baseDir + file), res, undefined, () => res(null));
    });

    const 光图映射 = [
      [/^Body01/i, 'Body01'], [/^Body/i, 'Body'],
      [/^Cloth/i, 'Dress'], [/^Dress/i, 'Dress'],
      [/^Bang|^Hair/i, 'Hair'], [/^Shell/i, 'Shell'],
      [/^Fur/i, 'Body01'],
    ];
    const 找光图 = (meshName) => {
      for (const [re, key] of 光图映射) if (re.test(meshName)) return key;
      return null;
    };
    const 找文件 = (key, 后缀) => {
      if (!key) return null;
      const 候选 = Object.keys(manifest['贴图']).find((k) => k === key + 后缀);
      return 候选 ? manifest['贴图'][候选] : null;
    };

    const 缓存 = new Map();
    const 合成 = async (漫反射, 光图) => {
      const 键 = 漫反射 + '|' + (光图 || '');
      if (缓存.has(键)) return 缓存.get(键);
      const [d, l] = await Promise.all([载入(漫反射), 载入(光图)]);
      if (!d || !d.image) return null;
      const c = document.createElement('canvas');
      c.width = d.image.width; c.height = d.image.height;
      const ctx = c.getContext('2d');
      ctx.drawImage(d.image, 0, 0, c.width, c.height);
      if (l && l.image) {
        ctx.globalCompositeOperation = 'multiply';
        ctx.drawImage(l.image, 0, 0, c.width, c.height);
        // 乘完之后往往偏暗，再叠回 35% 的漫反射提亮
        ctx.globalCompositeOperation = 'source-over';
        ctx.globalAlpha = 0.35;
        ctx.drawImage(d.image, 0, 0, c.width, c.height);
        ctx.globalAlpha = 1;
      }
      const tex = new THREE.CanvasTexture(c);
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.flipY = false;
      tex.needsUpdate = true;
      缓存.set(键, tex);
      return tex;
    };

    const 网格列表 = [];
    model.traverse((o) => { if (o.isMesh || o.isSkinnedMesh) 网格列表.push(o); });

    let 成功 = 0;
    for (const o of 网格列表) {
      const 名 = o.name || '';
      const key = 找光图(名);
      if (!key) continue;
      const 漫反射文件 = 找文件(key, '_Diffuse'); // 可能没有 _Diffuse 结尾的键
      const 光图文件 = 找文件(key, '_Lightmap');
      if (!光图文件) continue;
      const 漫反射键 = Object.keys(manifest['贴图']).find((k) => k === key && k.endsWith('_Diffuse'))
        || Object.keys(manifest['贴图']).find((k) => k.startsWith(key));
      const 漫反射 = 漫反射键 ? manifest['贴图'][漫反射键] : null;
      const tex = await 合成(漫反射, 光图文件);
      if (!tex) continue;
      const 旧 = Array.isArray(o.material) ? o.material[0] : o.material;
      const 新 = new THREE.MeshToonMaterial({
        map: tex,
        color: 0xffffff,
        side: THREE.DoubleSide,
        transparent: Boolean(旧?.transparent),
        alphaTest: 旧?.alphaTest || 0,
      });
      o.material = 新;
      成功++;
    }
    return 成功;
  }
  /** 把普通材质换成卡通材质（保住贴图颜色，不会被强光冲白） */
  _toonify(model) {
    const THREE = this.THREE;
    // 三阶色阶：让卡通明暗分层清楚，而不是一片灰
    if (!this._gradientMap) {
      const data = new Uint8Array([120, 205, 255]);
      const tex = new THREE.DataTexture(data, 3, 1, THREE.RedFormat);
      tex.needsUpdate = true;
      tex.magFilter = THREE.NearestFilter;
      tex.minFilter = THREE.NearestFilter;
      this._gradientMap = tex;
    }
    const 无光照部位 = /face|brow|pupil|eye|mouth|tongue|teeth/i;
    // 面纱/薄纱：原神靠贴图 alpha 做半透明，换材质时必须把"透明"补回来，否则会变成一层实心白壳
    const 透明纱布 = /gauze|veil|纱|lace/i;
    // 特效片：原神靠 shader 发光，退化成灰板会挡人，直接隐藏
    const 特效网格 = /effect|glow|flash|fade/i;

    model.traverse((o) => {
      if (!o.isMesh && !o.isSkinnedMesh) return;
      const 网格名 = String(o.name || '');
      if (特效网格.test(网格名)) {
        o.visible = false; // 特效片不参与显示
        return;
      }
      const 是纱布 = 透明纱布.test(网格名) || 透明纱布.test(String(o.material?.name || ''));
      const old = o.material;
      const list = Array.isArray(old) ? old : [old];
      const made = list.map((m) => {
        const hasMap = Boolean(m && m.map);
        const 贴图 = hasMap ? m.map : null;
        if (贴图) 贴图.colorSpace = THREE.SRGBColorSpace;
        const 名 = String(m?.name || '');
        const 共用 = {
          map: 贴图,
          // 纱布：强制半透明；其它保持原样
          transparent: 是纱布 ? true : Boolean(m?.transparent),
          opacity: 是纱布 ? 0.35 : (m?.opacity ?? 1),
          alphaTest: 是纱布 ? 0.05 : (m?.alphaTest || 0),
          side: THREE.DoubleSide,
          depthWrite: 是纱布 ? false : true,   // 纱布不写深度，才不会把里面挡住
          color: hasMap ? 0xffffff : (m?.color ? m.color.clone() : new THREE.Color(0xcccccc)),
        };
        // 脸/眼睛/眉毛：用无光照材质，保持贴图原色（否则会被灯光冲灰）
        if (无光照部位.test(名) && !是纱布) return new THREE.MeshBasicMaterial(共用);
        return new THREE.MeshToonMaterial({ ...共用, gradientMap: this._gradientMap });
      });
      o.material = Array.isArray(old) ? made : made[0];
    });
  }

  /** 压暗灯光（给描边/色阶类模型用） */
  _dimLights(factor = 0.45) {
    this.scene.traverse((o) => {
      if (o.isLight) o.intensity *= factor;
    });

  }

  /** FBX 模型贴图还原：读同目录的「贴图清单.json」，按材质名绑 Diffuse 贴图 */
  async _bindFBXTextures(model, baseDir) {
    const THREE = this.THREE;
    let manifest = null;
    try {
      const r = await fetch(baseDir + encodeURIComponent('贴图清单.json'), { cache: 'no-store' });
      if (r.ok) manifest = await r.json();
    } catch { /* 没有清单就用白模 */ }
    if (!manifest || !manifest['贴图']) return 0;

    const map = manifest['贴图'];
    const keys = Object.keys(map);
    const textureLoader = new THREE.TextureLoader();
    const cache = new Map();
    const mats = new Set();
    model.traverse((o) => {
      if (!o.isMesh && !o.isSkinnedMesh) return;
      const m = o.material;
      (Array.isArray(m) ? m : [m]).forEach((x) => x && mats.add(x));
    });

    let bound = 0;
    for (const mat of mats) {
      const token = String(mat.name || '').replace(/^.*Mat_/, '');
      if (!token) continue;
      const hitKey = keys.find((k) => k === token) || keys.find((k) => k.startsWith(token));
      if (!hitKey) continue;
      const file = map[hitKey];
      if (!cache.has(file)) {
        const tex = await new Promise((res) => {
          textureLoader.load(encodeURI(baseDir + file), res, undefined, () => res(null));
        });
        if (tex) {
          tex.colorSpace = THREE.SRGBColorSpace;
          tex.flipY = false;
          cache.set(file, tex);
        }
      }
      const tex = cache.get(file);
      if (!tex) continue;
      mat.map = tex;
      mat.transparent = false;
      mat.needsUpdate = true;
      if (mat.color) mat.color.setHex(0xffffff);
      bound++;
    }
    return bound;
  }

  /** 把视角控制器的旋转中心对准某点（构图变了要跟着变） */
  _setOrbitTarget(x, y, z) {
    if (!this.controls) return;
    this.controls.target.set(x, y, z);
    this.controls.update();
  }

  /** 建立"骨骼名 → 动画目标节点"映射
   *  VRM 必须在 Normalized_ 骨骼上做动画（否则会被 VRM 的约束覆盖回 T-pose），
   *  普通 GLB 直接用原骨骼名。
   */
  _buildAnimTargets() {
    this.animTargets = new Map();
    if (!this.vrm?.humanoid) return;
    const h = this.vrm.humanoid;
    const keys = h.humanBones ? Object.keys(h.humanBones) : [];
    for (const k of keys) {
      try {
        const raw = h.getRawBoneNode(k);
        const norm = h.getNormalizedBoneNode(k);
        if (raw && norm) this.animTargets.set(this._normBone(raw.name), norm.name);
      } catch { /* 个别骨骼可能没有 */ }
    }
  }

  /** 把数据里的骨骼名解析成模型里真实存在、且能被打关键帧的节点名 */
  _resolveNodeName(rawName) {
    const hit = this.animTargets?.get(this._normBone(rawName));
    return hit || rawName;
  }

  /** 骨骼重名会让"按名字取节点"取错，导致初始姿势判断错乱；这里把重名的改成 name_1 / name_2 */
  _ensureUniqueBoneNames() {
    const seen = new Map();
    this.model?.traverse((o) => {
      if (!o.isBone) return;
      const n = o.name;
      const c = seen.get(n) || 0;
      seen.set(n, c + 1);
      if (c > 0) o.name = `${n}_${c}`;
    });
  }
  /** 记录模型加载完成时的初始姿势（这就是"正常状态"，不是 0） */
  _captureRestPose() {
    this.restPose = new Map();
    this.model?.traverse((o) => {
      if (o.isBone) {
        this.restPose.set(o.name, [o.rotation.x, o.rotation.y, o.rotation.z]);
      }
    });
    return this.restPose.size;
  }

  /** 把模型恢复到记录的初始姿势（替代"归零"，归零会把模型扭歪） */
  _restoreRestPose(允许名单 = null) {
    if (!this.restPose || !this.model) return false;
    this.model.traverse((o) => {
      if (!o.isBone) return;
      if (允许名单 && !允许名单.has(o.name)) return; // 衣服/头发/挂饰的骨骼一律不碰
      const v = this.restPose.get(o.name);
      if (v) o.rotation.set(v[0], v[1], v[2]);
    });
    try { this.vrm?.update(0); } catch { /* 非 VRM */ }
    this.model.updateMatrixWorld(true);
    return true;
  }

  /** 把当前姿势记为新的"初始姿势"（用户自己摆的基础姿势） */
  _setCurrentAsRestPose() {
    this.restPose = new Map();
    this.model?.traverse((o) => {
      if (o.isBone) this.restPose.set(o.name, [o.rotation.x, o.rotation.y, o.rotation.z]);
    });
    return this.restPose.size;
  }

  /** 导出姿势对象（可存 localStorage；内部是弧度，导出成"度"） */
  _poseObject(允许名单 = null) {
    const o = {};
    this.restPose?.forEach((v, k) => {
      if (允许名单 && !允许名单.has(k)) return;
      o[k] = v.map((x) => +(x * 180 / Math.PI).toFixed(2));
    });
    return o;
  }

  /** 应用一个姿势对象（对象里存的是"度"），同时把它设为初始姿势 */
  _applyPoseObject(obj, 允许名单 = null) {
    if (!obj || !this.model) return false;
    let n = 0;
    const 有效 = {};
    const 转 = (d) => (d * Math.PI) / 180;
    this.model.traverse((o) => {
      if (!o.isBone) return;
      if (允许名单 && !允许名单.has(o.name)) return;
      const v = obj[o.name];
      if (!v) return;
      // 存档单位是"度"，这里必须转弧度，否则 25° 会被当成 25 弧度把模型炸开
      o.rotation.set(转(v[0]), 转(v[1]), 转(v[2]));
      const 弧度 = [o.rotation.x, o.rotation.y, o.rotation.z];
      有效[o.name] = 弧度;
      n++;
    });
    this.restPose = new Map(Object.entries(有效));
    try { this.vrm?.update(0); } catch { /* 非 VRM */ }
    this.model.updateMatrixWorld(true);
    return n > 0;
  }
  /** 恢复单根骨骼的初始角度 */
  _restoreBone(name) {
    const v = this.restPose?.get(name);
    if (!v || !this.model) return false;
    const b = this.model.getObjectByName(name);
    if (!b) return false;
    b.rotation.set(v[0], v[1], v[2]);
    return true;
  }
  /** 摆一个姿势：VRM 走 normalized 骨骼，普通模型走原骨骼 */
  _poseBy(key, axis, value) {
    let node = null;
    if (this.vrm?.humanoid) {
      try { node = this.vrm.humanoid.getNormalizedBoneNode(key); } catch { node = null; }
    }
    if (!node) node = this._findByNames([key]);
    if (!node) return false;
    node.rotation[axis] += value;
    return true;
  }

  /** 把 T-pose 放下来（VRM 没有待机动画时用它） */
  _aPose() {
    this._poseBy('leftUpperArm', 'z', -1.0);
    this._poseBy('rightUpperArm', 'z', 1.0);
    this._poseBy('leftLowerArm', 'x', -0.35);
    this._poseBy('rightLowerArm', 'x', -0.35);
    try { this.vrm?.update(0); } catch { /* 非 VRM */ }
    this.model?.updateMatrixWorld(true);
  }

  /** 手部特写：跟随某只手移动，始终把手放在画面中心 */
  followHand(side = 'R', { distance = 0.55, fov = 22 } = {}) {
    const THREE = this.THREE;
    if (!THREE) return false;
    cancelAnimationFrame(this._handFollowRaf);
    const p = new THREE.Vector3();
    const q = new THREE.Vector3();
    const handNames = side === 'R' ? ['RightHand', 'R_Hand'] : ['LeftHand', 'L_Hand'];
    const midNames = side === 'R' ? ['RightFinger21', 'R_Finger21'] : ['LeftFinger21', 'L_Finger21'];
    const dx = side === 'R' ? 0.12 : -0.12;
    const tick = () => {
      this._handFollowRaf = requestAnimationFrame(tick);
      const h = this._findByNames(handNames);
      if (!h) return;
      h.updateWorldMatrix(true, false);
      h.getWorldPosition(p);
      const f = this._findByNames(midNames);
      if (f) {
        f.updateWorldMatrix(true, false);
        f.getWorldPosition(q);
        p.add(q).multiplyScalar(0.5);
      }
      this.camera.fov = fov;
      this.camera.updateProjectionMatrix();
      this.camera.position.set(p.x + dx, p.y + 0.07, p.z + distance);
      this.camera.lookAt(p);
      if (this.controls) this.controls.target.copy(p);
    };
    tick();
    return true;
  }

  stopFollowHand() {
    cancelAnimationFrame(this._handFollowRaf);
    this._handFollowRaf = null;
  }

  /** 手部特写镜头：对准左手，用长焦拉远拍，避免相机塞进身体 */
  _frameHand(side = 'L') {
    const THREE = this.THREE;
    const hand = this._findByNames(side === 'R' ? ['RightHand', 'R_Hand'] : ['LeftHand', 'L_Hand']);
    if (!hand) {
      this._frame(this.model);
      return;
    }
    hand.updateWorldMatrix(true, false);
    const p = new THREE.Vector3();
    hand.getWorldPosition(p);
    const box = new THREE.Box3().setFromObject(this.model);
    const scale = Math.max(box.getSize(new THREE.Vector3()).y, 1);
    this.camera.fov = 12;
    this.camera.updateProjectionMatrix();
    this.camera.position.set(p.x, p.y + scale * 0.05, p.z + scale * 1.25);
    this.camera.lookAt(p.x, p.y, p.z);
    this._setOrbitTarget(p.x, p.y, p.z);
  }

  /**
   * 播一段"测试动作"：把左手五根手指按正弦开合。
   * 这不是模型自带动画，而是**用我们自己的 clip 数据结构生成**的，
   * 所以它一动，就证明 B 后面产出的手语动作数据能直接跑通。
   */
  playTestClip() {
    if (!this.mixer || !this.model) return false;
    const THREE = this.THREE;
    const names = [];
    this.model.traverse((o) => {
      if (!o.isBone) return;
      const n = this._normBone(o.name);
      if (/^(left|right)?(hand)?(index|middle|ring|little|pinky|thumb)/.test(n)) names.push(o.name);
    });
    if (!names.length) return false;
    const times = [0, 0.3, 0.6, 0.9, 1.2, 1.5, 1.8];
    const tracks = names.map((n) => {
      const isThumb = /thumb/i.test(n);
      const values = [];
      times.forEach((t, i) => {
        const ang = Math.sin((i / (times.length - 1)) * Math.PI * 2) * (isThumb ? 0.45 : 1.0);
        const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), ang);
        values.push(q.x, q.y, q.z, q.w);
      });
      return new THREE.QuaternionKeyframeTrack(`${this._resolveNodeName(n)}.quaternion`, times, values);
    });
    const clip = new THREE.AnimationClip('test-fingers', 1.8, tracks);
    this.mixer.stopAllAction();
    this.idleAction = null;
    const a = this.mixer.clipAction(clip);
    a.setLoop(THREE.LoopRepeat, Infinity);
    a.play();
    return names.length;
  }

  /** 复用另一个舞台已经加载好的模型（省一次下载和解析），用第二台相机拍手部特写 */
  async loadCloned(source, { autoPose = true, frameHand = false, handSide = 'L', hideClothes = false } = {}) {
    if (!source?.model) throw new Error('源模型不存在');
    const THREE = this.THREE;
    const { clone } = await import('three/addons/utils/SkeletonUtils.js');
    const model = clone(source.model);
    model.traverse((o) => {
      if (o.isMesh || o.isSkinnedMesh) o.frustumCulled = false;
    });
    this.scene.add(model);
    this.model = model;
    this._ensureUniqueBoneNames();
    this._handOrig = null;
    this._bindShoulderCloth();
    this.mixer = new THREE.AnimationMixer(model);
    this.animations = source.animations || [];
    if (source.isFBX) this._dimLights();
    if (autoPose) this._aPose();
    if (hideClothes) {
      model.traverse((o) => {
        if ((o.isMesh || o.isSkinnedMesh) && o.name !== 'Body') o.visible = false;
      });
    }

    if (frameHand) {
      this._frameHand(handSide);
      const label = this.pane.querySelector('.pane-label, .tag');
      if (label) label.textContent = `手部特写（同一模型的${handSide === 'R' ? '右' : '左'}手）`;
    } else {
      this._frame(model);
    }
    if (source.restPose) this.restPose = source.restPose;
    else this._captureRestPose();

    this.loaded = true;
    if (this.hint) this.hint.classList.add('hidden');
    return true;
  }

  /** 播放模型自带的动画（用于验证 3D 动作链路是否正常） */
  playBuiltin(index = 0) {
    if (!this.mixer || !this.animations?.length) return false;
    // 默认挑一个"动得明显"的动作，别用 Idle（看不出在动）
    let i = index;
    if (!index) {
      const k = this.animations.findIndex((a) => /walk|run|dance|jump/i.test(a.name || ''));
      if (k >= 0) i = k;
    }
    const anim = this.animations[i];
    if (!anim) return false;
    this.mixer.stopAllAction();
    this.idleAction = null;
    const action = this.mixer.clipAction(anim);
    action.reset();
    action.setLoop(this.THREE.LoopRepeat, Infinity);
    action.play();
    return anim.name || true;
  }

  _frame(model) {
    const THREE = this.THREE;
    const box = new THREE.Box3().setFromObject(model);
    if (box.isEmpty()) return;
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const h = Math.max(size.y, 0.001);

    if (this.role === 'avatar') {
      // 拍腰部以上到头顶，留一点边距，别把脑袋切了
      const targetY = box.min.y + h * 0.78;
      const dist = h * 1.28;
      this.camera.position.set(0, targetY + h * 0.03, dist);
      this.camera.lookAt(0, targetY, 0);
      this._setOrbitTarget(0, targetY, 0);
    } else {
      // 手模：整体装进画面
      const r = Math.max(size.x, size.y, size.z);
      const dist = r * 2.2;
      this.camera.position.set(center.x, center.y + r * 0.25, center.z + dist);
      this.camera.lookAt(center);
      this._setOrbitTarget(center.x, center.y, center.z);
    }
  }

  /** 把右肩披肩从锁骨改挂到右上臂：抬臂时布料跟着走。保持世界变换，静息外观不变。 */
  _bindShoulderCloth() {
    this._shoulderCloth = this._shoulderCloth || null;
    if (!肩部衣服跟随手臂 || !this.model) return false;
    const shawl = this.model.getObjectByName('Bone_ShawlA01_R');
    const arm = this.model.getObjectByName('Bip001_R_UpperArm');
    if (!shawl || !arm) return false;
    this._shoulderCloth = { bone: shawl, arm, parent: shawl.parent };
    if (shawl.parent === arm) return false;
    this.model.updateMatrixWorld(true);
    arm.attach(shawl);
    return true;
  }

  /** 开关肩部披肩是否跟随手臂；复原时传 false。 */
  setShoulderClothFollow(on) {
    const r = this._shoulderCloth;
    if (!r || !this.model) return false;
    const target = on ? r.arm : r.parent;
    if (r.bone.parent !== target) {
      this.model.updateMatrixWorld(true);
      target.attach(r.bone);
    }
    return true;
  }

  /** 清除手部/前臂的碰撞位移，回到骨骼原始位置。 */
  _resetHandOffsets() {
    const o = this._handOrig;
    if (!o || !this.model) return;
    const set = (name, v) => { const b = this.model.getObjectByName(name); if (b) b.position.copy(v); };
    set('Bip001_L_Hand', o.L);
    set('Bip001_R_Hand', o.R);
    set('Bip001_L_Forearm', o.FL);
    set('Bip001_R_Forearm', o.FR);
    o.pushL.set(0, 0, 0);
    o.pushR.set(0, 0, 0);
  }

  /** 手部碰撞：动作播放中把两只手当球体互相推开，避免前后重合穿模；首尾静息段不处理。 */
  _resolveHandCollision(dt) {
    if (!手部碰撞) return;
    const LH = this.model?.getObjectByName('Bip001_L_Hand');
    const RH = this.model?.getObjectByName('Bip001_R_Hand');
    const LFo = this.model?.getObjectByName('Bip001_L_Forearm');
    const RFo = this.model?.getObjectByName('Bip001_R_Forearm');
    if (!LH || !RH || !LFo || !RFo) return;
    const THREE = this.THREE;
    if (!this._handOrig) {
      this._handOrig = {
        L: LH.position.clone(), R: RH.position.clone(),
        FL: LFo.position.clone(), FR: RFo.position.clone(),
        pushL: new THREE.Vector3(), pushR: new THREE.Vector3(),
      };
    }
    const orig = this._handOrig;
    LH.position.copy(orig.L);
    RH.position.copy(orig.R);
    LFo.position.copy(orig.FL);
    RFo.position.copy(orig.FR);

    const act = this._signAction;
    const playing = !!(act && act.isRunning());
    const inMotion = playing && act.time > 0.08;

    const targetL = new THREE.Vector3();
    const targetR = new THREE.Vector3();
    if (inMotion) {
      const wp = (o) => { const v = new THREE.Vector3(); o.getWorldPosition(v); return v; };
      const points = (side) => {
        const hand = this.model.getObjectByName(`Bip001_${side}_Hand`);
        const fore = this.model.getObjectByName(`Bip001_${side}_Forearm`);
        const mid = this.model.getObjectByName(`Bip001_${side}_Finger2`);
        if (!hand) return [];
        const wrist = wp(hand);
        const elbow = fore ? wp(fore) : wrist;
        const palm = mid ? wrist.clone().lerp(wp(mid), 0.45) : wrist.clone();
        const out = [
          { p: wrist, r: 0.045 },                                  // 手腕
          { p: wrist.clone().lerp(elbow, 0.5), r: 0.045 },         // 前臂中段
          { p: elbow, r: 0.040 },                                  // 肘部
          { p: palm, r: 0.040 },                                   // 掌心
        ];
        for (const f of ['Finger22', 'Finger02']) {
          const b = this.model.getObjectByName(`Bip001_${side}_${f}`);
          if (b) out.push({ p: wp(b), r: 0.014 });               // 指尖
        }
        return out;
      };
      const ptsL = points('L'), ptsR = points('R');
      const sumL = new THREE.Vector3();
      const sumR = new THREE.Vector3();
      let any = false;
      for (const a of ptsL) {
        for (const b of ptsR) {
          const d = a.p.distanceTo(b.p);
          const ov = a.r + b.r - d;
          if (ov <= 0 || d < 1e-4) continue;
          any = true;
          const n = b.p.clone().sub(a.p).divideScalar(d); // 从左手点指向右手点
          sumL.addScaledVector(n, -ov * 0.5);
          sumR.addScaledVector(n, ov * 0.5);
        }
      }
      if (any) {
        for (const v of [sumL, sumR]) if (v.length() > 0.10) v.setLength(0.10);
        targetL.copy(sumL);
        targetR.copy(sumR);
      }
    }
    const a = 1 - Math.exp(-dt * 40);
    orig.pushL.lerp(targetL, a);
    orig.pushR.lerp(targetR, a);
    for (const v of [orig.pushL, orig.pushR]) if (v.length() > 0.10) v.setLength(0.10);

    const applyPush = (bone, push, base) => {
      if (push.lengthSq() < 1e-9) return;
      const qp = new THREE.Quaternion();
      bone.parent.getWorldQuaternion(qp);
      bone.position.copy(base).add(push.clone().applyQuaternion(qp.invert()));
    };
    // 推前臂骨骼，手腕和手作为子级一起移动，关节处不会断开
    applyPush(LFo, orig.pushL, orig.FL);
    applyPush(RFo, orig.pushR, orig.FR);
  }

  /** 播放一段动作（格式同 three.ws 的 clip：tracks[].type/name/times/values） */
  playClip(clipJson) {
    if (!this.mixer || !this.loaded) return { ok: false, reason: 'nomodel' };
    const THREE = this.THREE;

    const nodeNames = new Set();
    this.model.traverse((o) => o.name && nodeNames.add(o.name));

    // 动作文件首尾各垫了 6 帧绑定姿势（双手垂在身侧），播放时裁掉，
    // 让每段动作从视频里的抱手站姿开始、回到抱手站姿结束。
    const PAD_FRAMES = 6;
    const srcTracks = clipJson.tracks || [];
    const srcTimes = srcTracks[0]?.times;
    let s = 0, e = srcTimes ? srcTimes.length - 1 : 0, offset = 0;
    if (srcTimes && srcTimes.length > PAD_FRAMES * 2 + 2) {
      const dt = srcTimes[1] - srcTimes[0];
      const stride = srcTracks[0].type === 'quaternion' ? 4 : srcTracks[0].type === 'vector' ? 3 : 1;
      const v = srcTracks[0].values;
      const same = (i, j) => {
        for (let k = 0; k < stride; k++) if (Math.abs(v[i * stride + k] - v[j * stride + k]) > 1e-4) return false;
        return true;
      };
      const last = srcTimes.length - 1;
      if (dt > 0 && same(0, PAD_FRAMES - 1) && same(last, last - PAD_FRAMES + 1)) {
        s = PAD_FRAMES;
        e = last - PAD_FRAMES;
        offset = srcTimes[s];
      }
    }

    const tracks = [];
    let dropped = 0;
    for (const t of srcTracks) {
      const base = String(t.name).split('.')[0].replace(/\[.*\]/, '');
      const target = this._resolveNodeName(base);
      if (!nodeNames.has(target)) {
        dropped++;
        continue;
      }
      const stride = t.type === 'quaternion' ? 4 : t.type === 'vector' ? 3 : t.type === 'number' ? 1 : 0;
      if (!stride || !t.times?.length) continue;
      const pick = (s === 0 && e === t.times.length - 1) ? t : {
        ...t,
        times: t.times.slice(s, e + 1).map((x) => +(x - offset).toFixed(4)),
        values: t.values.slice(s * stride, (e + 1) * stride),
      };
      const trackName = String(t.name).replace(base, target);
      if (t.type === 'quaternion') {
        tracks.push(new THREE.QuaternionKeyframeTrack(trackName, pick.times, pick.values));
      } else if (t.type === 'number') {
        tracks.push(new THREE.NumberKeyframeTrack(trackName, pick.times, pick.values));
      } else if (t.type === 'vector') {
        tracks.push(new THREE.VectorKeyframeTrack(trackName, pick.times, pick.values));
      }
    }
    this._droppedTracks = dropped;

    if (!tracks.length) {
      return { ok: false, reason: 'bone-mismatch', dropped };
    }

    const trimmedDuration = tracks[0].times[tracks[0].times.length - 1] || clipJson.duration || 2;
    const clip = new THREE.AnimationClip(clipJson.name || 'sign', trimmedDuration, tracks);
    const FADE = 0.20;
    const prev = this._signAction;
    // 清理之前遗留的动作（已播完但没有停掉的），否则它们会以满权重参与混合
    this._signActions = this._signActions || new Set();
    for (const a of [...this._signActions]) {
      if (a !== prev) {
        try { a.stop(); } catch { /* 已停止 */ }
        this._signActions.delete(a);
      }
    }
    if (this.idleAction) {
      try { this.idleAction.fadeOut(FADE); } catch { /* 无待机动作 */ }
      this.idleAction = null;
    }
    const action = this.mixer.clipAction(clip);
    action.reset();
    action.setLoop(THREE.LoopOnce, 1);
    action.clampWhenFinished = true;
    action.enabled = true;
    action.play();
    if (prev && prev !== action) {
      // 上一段动作淡出、新动作淡入，避免生硬跳切
      prev.fadeOut(FADE);
      action.fadeIn(FADE);
      setTimeout(() => {
        try { if (this._signAction !== prev) prev.stop(); } catch { /* 已停止 */ }
        this._signActions?.delete(prev);
      }, FADE * 1000 + 100);
    } else {
      action.fadeIn(0.12);
    }
    this._signAction = action;
    this._signActions.add(action);
    this._lastClip = clip;
    return { ok: true, dropped, duration: clip.duration };
  }

  /** 淡出当前动作，回到待机 */
  clear() {
    this._resetHandOffsets();
    if (this.mixer) this.mixer.stopAllAction();
    this._signActions?.clear();
    this._signAction = null;
    this._restoreRestPose();
  }

  dispose() {
    if (this._raf) cancelAnimationFrame(this._raf);
    this.renderer?.dispose?.();
  }
}


/* ---------------- 自定义初始姿势（页面之间共用） ---------------- */
// 用户在编辑器里摆好一个姿势后点「设为初始姿势」，就存到 localStorage，
// 主页面和编辑器加载模型后都会应用它，播完动作也回到这个姿势。
const 键名 = '自定义初始姿势-v8';   // v8：直接复制动作片段首帧的抱手姿势

/** 只允许手臂/手指类骨骼参与姿势恢复 */
function 安全骨骼集合(model) {
  const 集合 = new Set();
  model?.traverse((o) => {
    if (!o.isBone) return;
    const n = o.name;
    if (!/clavicle|upperarm|forearm|hand|finger/i.test(n)) return;
    if (/twist|_CF_|^\+/i.test(n)) return;
    集合.add(n);
  });
  return 集合;
}

export const 初始姿势 = {
  读() {
    try {
      return JSON.parse(localStorage.getItem(键名) || 'null');
    } catch {
      return null;
    }
  },
  写(对象) {
    try {
      localStorage.setItem(键名, JSON.stringify(对象));
      return true;
    } catch {
      return false;
    }
  },
  清() {
    localStorage.removeItem(键名);
  },
  应用(stage, 允许名单 = null) {
    const p = this.读();
    if (!p || !stage?.model) return false;
    // 没传白名单时用内置安全网：只认手臂/手指，排除扭转/辅助/衣服/头发
    const 名单 = 允许名单 || 安全骨骼集合(stage.model);
    return stage._applyPoseObject(p, 名单);
  },
};