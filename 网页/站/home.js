// 惊蛰 · 首页脚本：液态开屏 / 深浅色圆形扩散 / 语言字号 / 进场 / 计数 / 返回顶部
import * as THREE from 'three';
import { 闪电背景 } from './lightning.js';
import { 技术字 } from './tech-text.js';
import { 挂标题技效, 刷新标题技效 } from './tech-titles.js';

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

/* ---------------- 吐司 ---------------- */
let toastTimer = 0;
function toast(msg, ms = 2200) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), ms);
}

/* ---------------- 主题（圆形扩散） ---------------- */
function 切换主题(ev) {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  const x = ev?.clientX ?? innerWidth - 60;
  const y = ev?.clientY ?? 60;
  const 应用 = () => {
    document.documentElement.dataset.theme = next;
    localStorage.setItem("惊蛰-主题", next);
    更新图标();
    // 标题颜色贴图立即重建（内部会取最终色），并用 .62s 淡入 —— 与圆圈扩散同步
    requestAnimationFrame(() => 刷新标题技效());
    setTimeout(() => document.querySelectorAll('.hero-title').forEach(逐字悬停), 500);
  };

  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !document.startViewTransition) return 应用();
  // 圆圈从点击点扩散，扩到哪里哪里换色
  const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) * 1.1;
  document.documentElement.style.setProperty("--tx", x + "px");
  document.documentElement.style.setProperty("--ty", y + "px");
  document.documentElement.style.setProperty("--tr", r + "px");
  document.startViewTransition(应用);
}

/* ---------------- 语言 / 字号 ---------------- */
const 语言表 = {
  'zh-CN': {
    nav: ['入口', '插件', '关于', '联系'],
    enterDesktop: '回车 / 空格 / 长按进入',
    enterTouch: '长按屏幕进入',
    tipDesktop: '点击空白处，可唤一道雷',
    tipTouch: '轻点空白处，可唤一道雷',
  },
  en: {
    nav: ['Entries', 'Plugin', 'About', 'Contact'],
    enterDesktop: 'Enter / Space / Long-press to enter',
    enterTouch: 'Long-press anywhere to enter',
    tipDesktop: 'Tap the void to summon lightning',
    tipTouch: 'Tap the void to summon lightning',
  },
};
const 触屏设备 = matchMedia('(hover: none), (pointer: coarse)').matches;
function 更新开屏提示() {
  const cur = document.documentElement.lang === 'en' ? 'en' : 'zh-CN';
  const t = 语言表[cur];
  const enter = document.getElementById('gateEnter');
  if (enter) enter.textContent = 触屏设备 ? t.enterTouch : t.enterDesktop;
  const tip = document.getElementById('gateTip');
  if (tip) tip.textContent = 触屏设备 ? t.tipTouch : t.tipDesktop;
}
function 切换语言(ev) {
  const cur = document.documentElement.lang === 'en' ? 'zh-CN' : 'en';
  document.documentElement.lang = cur;
  const t = 语言表[cur];
  $$('.nav-links a').forEach((a, i) => { if (t.nav[i]) a.textContent = t.nav[i]; });
  const enter = $('.enter-label');
  if (enter) enter.textContent = t.enter || t.enterDesktop;
  const hint = $('.gate-hint');
  if (hint) hint.textContent = t.hint || t.tipDesktop;
  更新开屏提示();
  $$('#langBtn, #gateLang').forEach((b) => { b.textContent = cur === 'en' ? '中' : 'EN'; });
  localStorage.setItem('惊蛰-语言', cur);
  toast(cur === 'en' ? 'English' : '中文');
}

const 字号档 = ['normal', 'large', 'senior'];
const 字号名 = { normal: '标准', large: '大', senior: '老年版' };
function 切换字号() {
  const cur = document.documentElement.dataset.size;
  const next = 字号档[(字号档.indexOf(cur) + 1) % 字号档.length];
  document.documentElement.dataset.size = next;
  localStorage.setItem('惊蛰-字号', next);
  $('#sizeBtn').textContent = next === 'normal' ? 'A' : next === 'large' ? 'A+' : 'A++';
  toast('字号：' + 字号名[next]);
}

/* ---------------- 液态背景（Three.js 着色器） ---------------- */
class 液态背景 {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false });
    this.渲染比例 = 0.7;
    this.renderer.setPixelRatio(Math.max(0.5, Math.min(devicePixelRatio || 1, 1.25) * this.渲染比例));
    this.scene = new THREE.Scene();
    this.camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.pointer = new THREE.Vector2(0.5, 0.5);
    this.target = new THREE.Vector2(0.5, 0.5);
    this.vel = new THREE.Vector2();
    this.时间 = 0;
    this.主题 = document.documentElement.dataset.theme;

    this.uniforms = {
      uTime: { value: 0 },
      uRes: { value: new THREE.Vector2(1, 1) },
      uMouse: { value: this.pointer },
      uVel: { value: this.vel },
      uDark: { value: this.主题 === 'dark' ? 1 : 0 },
    };

    const 片元 = `
      precision highp float;
      varying vec2 vUv;
      uniform float uTime; uniform vec2 uRes; uniform vec2 uMouse; uniform vec2 uVel; uniform float uDark;

      vec3 hash3(vec3 p){
        p = vec3(dot(p,vec3(127.1,311.7,74.7)),dot(p,vec3(269.5,183.3,246.1)),dot(p,vec3(113.5,271.9,124.6)));
        return fract(sin(p)*43758.5453)*2.0-1.0;
      }
      float noise(vec3 p){
        vec3 i=floor(p), f=fract(p);
        vec3 u=f*f*(3.0-2.0*f);
        float n=mix(mix(mix(dot(hash3(i+vec3(0,0,0)),f-vec3(0,0,0)),dot(hash3(i+vec3(1,0,0)),f-vec3(1,0,0)),u.x),
                      mix(dot(hash3(i+vec3(0,1,0)),f-vec3(0,1,0)),dot(hash3(i+vec3(1,1,0)),f-vec3(1,1,0)),u.x),u.y),
                  mix(mix(dot(hash3(i+vec3(0,0,1)),f-vec3(0,0,1)),dot(hash3(i+vec3(1,0,1)),f-vec3(1,0,1)),u.x),
                      mix(dot(hash3(i+vec3(0,1,1)),f-vec3(0,1,1)),dot(hash3(i+vec3(1,1,1)),f-vec3(1,1,1)),u.x),u.y),u.z);
        return n;
      }
      float fbm(vec3 p){
        float v=0.0,a=0.5;
        for(int i=0;i<3;i++){ v+=a*noise(p); p*=2.02; a*=0.5; }
        return v;
      }
      vec3 refractLiquid(vec2 uv, float t, float amt){
        vec2 d = uVel*0.35;
        float n1 = fbm(vec3(uv*2.4 + d, t*0.22));
        vec2 warp = vec2(n1, n1 * 0.6);
        uv += warp*amt;
        float r = fbm(vec3(uv*3.1 + 0.00, t*0.24));
        float g = fbm(vec3(uv*3.1 + 0.06, t*0.24));
        float b = fbm(vec3(uv*3.1 + 0.12, t*0.24));
        return vec3(r,g,b);
      }
      void main(){
        vec2 uv = vUv;
        vec2 p = (uv - 0.5) * vec2(uRes.x/uRes.y, 1.0);

        vec2 m = (uMouse - 0.5) * vec2(uRes.x/uRes.y, 1.0);
        float dist = length(p - m);
        float ripple = exp(-dist*6.0) * clamp(length(uVel)*14.0, 0.0, 1.0);

        vec3 col = refractLiquid(uv + ripple*0.10, uTime, 0.22 + ripple*0.22);

        vec3 cA = vec3(0.486,0.906,0.878);   
        vec3 cB = vec3(0.718,0.611,1.000);   
        vec3 cC = vec3(1.000,0.722,0.420);   
        float t1 = smoothstep(-0.2, 0.9, col.r);
        vec3 rainbow = mix(cA, cB, t1);
        rainbow = mix(rainbow, cC, smoothstep(0.35, 1.0, col.b) * 0.75);

        float thick = length(col - vec3(col.g));
        float spec = pow(smoothstep(0.55, 1.0, col.r + col.g + col.b), 6.0);

        vec3 darkBase = vec3(0.035,0.035,0.045);
        vec3 lightBase = vec3(0.94,0.94,0.95);
        vec3 baseCol = mix(lightBase, darkBase, uDark);

        vec3 liq = mix(rainbow, baseCol, 0.38 - ripple*0.12);
        liq += rainbow * spec * (0.95 + uDark*0.35);
        liq = mix(baseCol, liq, 0.72 + 0.08*uDark + ripple*0.12);

        float vig = smoothstep(1.45, 0.10, length(p));
        liq *= mix(0.42, 0.80, vig);
        float grain = fract(sin(dot(uv*uRes, vec2(12.9898,78.233)))*43758.5453);
        liq += (grain - 0.5) * 0.025;

        gl_FragColor = vec4(liq, 1.0);
      }
    `;

    const mat = new THREE.ShaderMaterial({
      uniforms: this.uniforms,
      vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy,0.0,1.0); }`,
      fragmentShader: 片元,
    });
    this.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat));

    this.绑定();
    this.缩放();
    this.循环();
  }
  绑定() {
    const 动 = (e) => {
      this.target.set(e.clientX / innerWidth, 1 - e.clientY / innerHeight);
    };
    addEventListener('pointermove', 动, { passive: true });
    addEventListener('pointerdown', 动, { passive: true });
    addEventListener('resize', () => this.缩放());
    // 拖拽时速度更大
    let 上 = null;
    addEventListener('pointerdown', (e) => { 上 = { x: e.clientX, y: e.clientY }; });
    addEventListener('pointermove', (e) => {
      if (!上) return;
      this.vel.set((e.clientX - 上.x) / innerWidth, -(e.clientY - 上.y) / innerHeight);
      上 = { x: e.clientX, y: e.clientY };
    });
    addEventListener('pointerup', () => { 上 = null; });
  }
  缩放() {
    const w = this.canvas.clientWidth || this.canvas.width || innerWidth;
    const h = this.canvas.clientHeight || this.canvas.height || innerHeight;
    this.renderer.setSize(w, h, false);
    this.uniforms.uRes.value.set(w, h);
  }
  设置主题(t) { this.uniforms.uDark.value = t === 'dark' ? 1 : 0; }

  /** 进站后彻底停掉：不再渲染，并释放 WebGL 上下文（省 GPU / 省电 / 不卡） */
  停止() {
    if (this.已停) return;
    this.已停 = true;
    try { cancelAnimationFrame(this.raf); } catch (e) {}
    try {
      const gl = this.renderer.getContext();
      this.renderer.dispose();
      gl && gl.getExtension('WEBGL_lose_context')?.loseContext();
    } catch (e) {}
    this.canvas && (this.canvas.style.display = 'none');
    console.log('[液态] 已停止并释放上下文');
  }
  循环() {
    let 帧数 = 0;
    let 起点 = performance.now();
    检查帧率: {
      // 每 2 秒统计一次帧率，低于 45 自动降档
    }
    const 跑 = () => {
      帧数++;
      const 过 = performance.now() - 起点;
      if (过 > 2000) {
        const fps = (帧数 / 过) * 1000;
        if (fps < 45 && this.渲染比例 > 0.45) {
          this.渲染比例 = 0.45;
          this.renderer.setPixelRatio(0.9);
          this.缩放();
          console.log('[液态] 帧率 ' + fps.toFixed(0) + '，已降档');
        }
        帧数 = 0; 起点 = performance.now();
      }

      this.时间 += 0.016;
      this.pointer.lerp(this.target, 0.08);
      this.vel.multiplyScalar(0.9);
      this.uniforms.uTime.value = this.时间;
      this.uniforms.uMouse.value.copy(this.pointer);
      this.uniforms.uVel.value.copy(this.vel);
      this.renderer.render(this.scene, this.camera);
      this.raf = requestAnimationFrame(跑);
    };
    跑();
  }
 
}
let 液态 = null;

/* ---------------- 启动 ---------------- */
/** 把标题拆成单字：鼠标停在哪一个字，只有那个字放大 */
function 单字化(el) {
  if (!el || el.dataset.拆) return;
  const 文本 = el.textContent;
  if (!文本 || 文本.length > 40) return;
  el.dataset.拆 = '1';
  el.textContent = '';
  [...文本].forEach((c) => {
    const sp = document.createElement('span');
    sp.className = 'ch' + (c === ' ' ? ' space' : '');
    sp.textContent = c;
    el.appendChild(sp);
  });
}

function 启动() {
  // 恢复偏好
  const 主 = localStorage.getItem('惊蛰-主题');
  if (主) document.documentElement.dataset.theme = 主;
  else if (matchMedia('(prefers-color-scheme: light)').matches) document.documentElement.dataset.theme = 'light';
  const 语 = localStorage.getItem('惊蛰-语言');
  if (语) { document.documentElement.lang = 语; }
  const 号 = localStorage.getItem('惊蛰-字号');
  if (号) document.documentElement.dataset.size = 号;

  // 液态开屏
  try {
    // 开屏背景：闪电（惊蛰=春雷）。想换回液态，把下面这行改成 new 液态背景(...)
    液态 = new 闪电背景($('#liquid'), {
      color: '#3f445f',
      bolts: 1,
      spread: 1.5,
      branches: 0.5,
      xOffset: -0.1,
      angle: -44,
      size: 0.75,
      thickness: 1.35,
      glow: 1,
      intensity: 1,
      speed: 0.75,
      flicker: 0.65,
      mouseInteraction: true,
      mouseStrength: 1,
      clickStrike: true,
      intro: true,
      fade: 0,
      opacity: 1,
      lightMode: false,
    });
    液态.设置主题?.(document.documentElement.dataset.theme === 'dark');
  } catch (e) {
    console.error('[闪电启动失败]', e);
    window.__err = '闪电: ' + ((e && e.message) || e);
  }
  // 开屏「惊蛰」悬停技术字
  try {
    const 字容器 = document.getElementById('gateTech');
    if (字容器) {
  window.__技术字 = new 技术字(字容器, { text: '惊蛰', fontWeight: 900, intro: 'metrics', introDuration: 1.7, sweep: false, 同步闪烁: true, 同步周期: 3.0, 同步时长: 0.55, guides: false, lineStyle: 'dashed', strokeWidth: 0.4, letterSpacing: -0.06, dashLength: 1.5, dashGap: 1.5, sweepSpeed: 0.9, 监听: document.getElementById('gateTitle') });
      document.getElementById('gateTitle').classList.add('tech-on');
    }
  } catch (e) { console.warn('技术字启动失败', e); window.__err = '技术字: ' + ((e && (e.stack || e.message)) || e); }
  更新图标();
  setTimeout(() => $('#gate').classList.add('ready'), 80);
  setTimeout(() => { try { 挂标题技效(); } catch (e) { console.warn('标题技效挂载失败', e); } }, 700);
  安排随机雷();
  setTimeout(() => document.querySelectorAll('.hero-title').forEach(逐字悬停), 600);

  // 按钮绑定
  $('#gateTheme').onclick = 切换主题;
  $('#themeBtn').onclick = 切换主题;
  $('#gateLang').onclick = 切换语言;
  $('#langBtn').onclick = 切换语言;
  $('#sizeBtn').onclick = 切换字号;
  if (号) $('#sizeBtn').textContent = 号 === 'normal' ? 'A' : 号 === 'large' ? 'A+' : 'A++';

  // 进入站点：回车 / 空格 / 长按（轻点空白处只唤雷，不进站）
  const 进站 = () => 进入站点();
  const 已进站 = () => document.getElementById('gate')?.dataset.enter === '1';
  addEventListener('keydown', (e) => {
    if (已进站()) return;
    if (e.key !== 'Enter' && e.key !== ' ' && e.code !== 'Space') return;
    const t = e.target;
    if (t instanceof HTMLElement && t.closest('button,a,input,select,textarea')) return;
    e.preventDefault();
    进站();
  });
  更新开屏提示();
  const 门 = $('#gate');
  const 长按时长 = 650;
  let 长按定时 = null;
  let 长按起点 = null;
  const 取消长按 = () => {
    if (长按定时) clearTimeout(长按定时);
    长按定时 = null;
    长按起点 = null;
    门?.classList.remove('pressing');
  };
  const 开始长按 = (e) => {
    if (已进站()) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (e.target instanceof Element && e.target.closest('.gate-tools, button, a, input, select, textarea')) return;
    取消长按();
    长按起点 = { x: e.clientX, y: e.clientY, id: e.pointerId };
    门.style.setProperty('--px', e.clientX + 'px');
    门.style.setProperty('--py', e.clientY + 'px');
    门.classList.add('pressing');
    长按定时 = setTimeout(() => {
      长按定时 = null;
      长按起点 = null;
      门.classList.remove('pressing');
      // 长按结束松手会补发一次 click：拦掉它，避免穿透点到底下已显示的入口链接
      const 拦点击 = (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        document.removeEventListener('click', 拦点击, true);
      };
      document.addEventListener('click', 拦点击, true);
      setTimeout(() => document.removeEventListener('click', 拦点击, true), 3000);
      进站();
    }, 长按时长);
  };
  const 移动长按 = (e) => {
    if (!长按起点 || e.pointerId !== 长按起点.id) return;
    if (Math.hypot(e.clientX - 长按起点.x, e.clientY - 长按起点.y) > 14) 取消长按();
  };
  门?.addEventListener('pointerdown', 开始长按);
  门?.addEventListener('pointermove', 移动长按, { passive: true });
  门?.addEventListener('pointerup', 取消长按);
  门?.addEventListener('pointercancel', 取消长按);
  门?.addEventListener('pointerleave', 取消长按);
  门?.addEventListener('contextmenu', (e) => e.preventDefault());

  // 调试/兜底：URL 带 ?skipgate=1 时直接进站（跳过开屏）
  if (location.search.includes('skipgate')) { setTimeout(() => 进入站点(), 150); }

  // 滚动：导航收缩 / 返回顶部 / 进度环
  const nav = $('#nav');
  const top = $('#toTop');
  const ring = $('#toTopRing');
  const onScroll = () => {
    const y = scrollY;
    nav.classList.toggle('shrink', y > 90);
    top.classList.toggle('on', y > innerHeight * 0.9);
    const 总 = document.body.scrollHeight - innerHeight;
    const p = 总 > 0 ? Math.min(1, y / 总) : 0;
    ring.style.strokeDashoffset = String(100 - p * 100);
  };
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  $('#toTop').onclick = () => scrollTo({ top: 0, behavior: 'smooth' });

  // 单字放大交给 charfx.js（它不会删掉 <em> 渐变字）

  // 进场观察
  const io = new IntersectionObserver((es) => {
    es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { threshold: 0.18, rootMargin: '0px 0px -8% 0px' });
  $$('.reveal').forEach((el, i) => { el.style.setProperty('--d', String(i % 6)); io.observe(el); });

  // 关于段落逐段浮现
  const 段io = new IntersectionObserver((es) => {
    es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); 段io.unobserve(e.target); } });
  }, { threshold: 0.5 });
  $$('#aboutProse p').forEach((p, i) => { p.style.setProperty('--d', String(i)); 段io.observe(p); });

  // 计数器兜底：3 秒后无论如何显示最终数字，避免停在 0
  setTimeout(() => {
    document.querySelectorAll('.stat b[data-count]').forEach((b) => {
      if (b.textContent === b.dataset.count) return;
      b.textContent = b.dataset.count;
    });
  }, 3000);

  // 数字滚动
  const 数io = new IntersectionObserver((es) => {
    es.forEach((e) => {
      if (!e.isIntersecting) return;
      const b = e.target.querySelector('b');
      const 目标 = +b.dataset.count;
      let v = 0;
      const step = Math.max(1, Math.round(目标 / 34));
      const t = setInterval(() => {
        v += step;
        if (v >= 目标) { v = 目标; clearInterval(t); }
        b.textContent = String(v);
      }, 26);
      数io.unobserve(e.target);
    });
  }, { threshold: 0.6 });
  $$('.stat').forEach((s) => 数io.observe(s));

  // 点击入口：淡化放大 → 跳转
  // 入口卡：只做视觉反馈，跳转交给浏览器原生行为（最稳）
  $$('[data-zoom]').forEach((a) => {
    a.addEventListener('click', () => {
      a.classList.add('zoom-in');
      toast('正在进入…', 700);
    });
  });
}




/** 图标随主题切换：深色=黑底白条，浅色=反色 */
function 更新图标() {
  const link = document.getElementById('favicon');
  if (!link) return;
  const 暗 = document.documentElement.dataset.theme === 'dark';
  const 路径 = 暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png';
  link.href = 路径 + '?v=' + Date.now();
  const 品牌 = document.getElementById('brandIcon');
  if (品牌) 品牌.src = 路径;
}


/** 逐字悬停：给含渐变 <em> 的大标题用（CSS 描边，不破坏渐变） */
function 逐字悬停(el) {
  if (!el || el.dataset.hz) return;
  el.dataset.hz = '1';
  const 走 = (node) => {
    [...node.childNodes].forEach((n) => {
      if (n.nodeType === 3) {
        const 片 = document.createDocumentFragment();
        [...n.nodeValue].forEach((c) => {
          if (!c.trim()) { 片.appendChild(document.createTextNode(c)); return; }
          const s = document.createElement('span');
          s.className = 'hz-ch';
          s.textContent = c;
          片.appendChild(s);
        });
        n.replaceWith(片);
      } else if (n.nodeType === 1 && n.tagName !== 'BR') {
        走(n);
      }
    });
  };
  走(el);
}


/** 开屏随机雷：每 1~2 秒在标题左上方 / 右下方空区劈一道（模拟随机点击） */
let 随机雷定时 = null;
function 劈随机雷() {
  if (!液态 || 液态.已停) return;
  const 画布 = document.getElementById('liquid');
  const 标题 = document.getElementById('gateTitle');
  if (!画布 || !标题) return;
  const 标题盒 = 标题.getBoundingClientRect();
  const W = innerWidth, H = innerHeight;
  const 中心x = 标题盒.left + 标题盒.width / 2;
  const 中心y = 标题盒.top + 标题盒.height / 2;
  const 左上 = Math.random() < 0.5;
  // 左上 / 右下 两块空区，按视口比例取点：始终在一屏内，且贴着标题两侧
  const x0 = 左上 ? W * 0.10 : Math.max(中心x + W * 0.22, W * 0.55);
  const x1 = 左上 ? Math.min(中心x - W * 0.22, W * 0.45) : W * 0.90;
  const y0 = 左上 ? H * 0.12 : Math.min(中心y + H * 0.30, H * 0.55);
  const y1 = 左上 ? Math.min(中心y - H * 0.15, H * 0.45) : H * 0.88;
  let x = x0 + Math.random() * Math.max(10, x1 - x0);
  let y = y0 + Math.random() * Math.max(10, y1 - y0);
  x = Math.max(W * 0.10, Math.min(W * 0.90, x));
  y = Math.max(H * 0.12, Math.min(H * 0.88, y));
  if (!window.__雷点) window.__雷点 = [];
  window.__雷点.push([Math.round(x), Math.round(y)]);
  if (window.__雷点.length > 20) window.__雷点.shift();
  if (window.__雷点.length > 20) window.__雷点.shift();
  const 盒 = 画布.getBoundingClientRect();
  液态.在像素劈雷(x - 盒.left, y - 盒.top);
}
function 安排随机雷() {
  clearTimeout(随机雷定时);
  随机雷定时 = setTimeout(() => {
    try { 劈随机雷(); } catch (e) { console.warn('随机雷失败', e); }
    安排随机雷();
  }, 1000 + Math.random() * 1000);
}
function 停止随机雷() {
  clearTimeout(随机雷定时);
  随机雷定时 = null;
}

function 进入站点() {
  停止随机雷();
  const gate = $('#gate');
  if (!gate || gate.dataset.enter === '1') return;
  window.__entered = (window.__entered || 0) + 1;
  const site = $('#site');
    // 开屏 1.8s 淡出，站点同步淡入
    gate.dataset.enter = '1';
    gate.classList.add('is-out');
    setTimeout(() => { gate.style.display = 'none'; }, 1250);
  if (site) {
    site.classList.add('is-on');
    site.setAttribute('aria-hidden', 'false');
    site.style.opacity = '1';
  }
  window.scrollTo(0, 0);
  // 液态只在开屏用：进站后停掉并释放
  try { 液态?.停止?.(); } catch (e) {}
  // 强制显示首屏内的内容（窄窗口/观察器未触发时的保险）
  requestAnimationFrame(() => {
    const 首屏范围 = innerHeight * 1.2;
    [...document.querySelectorAll('.reveal')].forEach((el, i) => {
      const r = el.getBoundingClientRect();
      if (r.top < 首屏范围) setTimeout(() => el.classList.add('in'), Math.min(i * 60, 600));
    });
    window.__reveal?.检查?.();
  });
  window.__reveal?.检查?.();
  // 不要黑幕：直接进站
  setTimeout(() => window.__reveal?.检查?.(), 60);
  toast('欢迎来到惊蛰');
  document.body.classList.add('page-ready');
  site.setAttribute('aria-hidden', 'false');
  // 强制显示首屏内的内容（窄窗口/观察器未触发时的保险）
  requestAnimationFrame(() => {
    const 首屏范围 = innerHeight * 1.2;
    [...document.querySelectorAll('.reveal')].forEach((el, i) => {
      const r = el.getBoundingClientRect();
      if (r.top < 首屏范围) setTimeout(() => el.classList.add('in'), Math.min(i * 60, 600));
    });
    window.__reveal?.检查?.();
  });
  toast('欢迎来到惊蛰');
}

try { 启动(); } catch (err) {
  console.error('[启动异常]', err);
  window.__err = String(err && err.message || err);
}

// 兜底：只要还没进站，开屏必须可见（防止任何异常把它藏起来）
(function 保证开屏可见() {
  const g = document.getElementById('gate');
  if (g && g.dataset.enter !== '1') g.style.display = '';
})();
window.__ready = true;
console.log('[gate] init done, entered=' + (window.__entered||0));
window.__首页 = { 液态背景: () => 液态, toast };
