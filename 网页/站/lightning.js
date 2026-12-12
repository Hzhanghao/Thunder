/* 惊蛰 · 开屏闪电背景
   移植自 React Bits「Lightning」（MIT + Commons Clause v1.0）
   原组件 React + WebGL2；这里保留完全相同的 GLSL、uniform、指针弹簧与点击劈雷逻辑，
   只把 React 包装换成原生类。 */

const MAX_BOLTS = 4;
const MAX_STRIKES = 4;
const LEADER = 0.11;
const LIFE = 1.3;

const VERTEX = `#version 300 es
in vec2 aPosition;
void main() {
  gl_Position = vec4(aPosition, 0.0, 1.0);
}
`;

const FRAGMENT = `#version 300 es
precision highp float;

uniform vec2 uResolution;
uniform float uPhase;
uniform vec3 uColor;
uniform float uIntensity;
uniform float uSize;
uniform float uThickness;
uniform float uGlow;
uniform float uFlicker;
uniform float uBranches;
uniform float uXOffset;
uniform float uAngle;
uniform float uSpread;
uniform int uBolts;
uniform vec4 uPointer;
uniform vec4 uStrikes[${MAX_STRIKES}];
uniform vec4 uStrikeInfo[${MAX_STRIKES}];
uniform float uFlash;
uniform float uIntro;
uniform float uLight;
uniform float uFade;
uniform float uOpacity;

out vec4 outColor;

const float TAU = 6.28318530718;
const float PERIOD = 8.0;
const float WARP = 2.1;

vec2 hash22(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.xx + p3.yz) * p3.zy) * 2.0 - 1.0;
}

float hash11(float p) {
  p = fract(p * 0.1031);
  p *= p + 33.33;
  p *= p + p;
  return fract(p);
}

float gnoise(vec2 p, float period) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  float a = dot(hash22(mod(i, period)), f);
  float b = dot(hash22(mod(i + vec2(1.0, 0.0), period)), f - vec2(1.0, 0.0));
  float c = dot(hash22(mod(i + vec2(0.0, 1.0), period)), f - vec2(0.0, 1.0));
  float d = dot(hash22(mod(i + vec2(1.0, 1.0), period)), f - vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p, int octaves) {
  float value = 0.0;
  float amplitude = 0.5;
  float period = PERIOD;
  for (int i = 0; i < 8; i++) {
    if (i >= octaves) break;
    value += amplitude * gnoise(p, period);
    p = p * 2.0 + vec2(17.0, 31.0);
    period *= 2.0;
    amplitude *= 0.5;
  }
  return value;
}

float warpField(vec2 q, float base, float reach, int octaves) {
  float value = 0.0;
  float amplitude = 0.5;
  float period = PERIOD;
  for (int i = 0; i < 8; i++) {
    if (i >= octaves) break;
    float weight = 1.0;
    if (i >= 3) {
      float estimate = abs(base + value * WARP);
      weight = 1.0 - smoothstep(reach * 0.6, reach, estimate);
      if (weight <= 0.0) break;
      reach *= 0.62;
    }
    value += amplitude * gnoise(q, period) * weight;
    q = q * 2.0 + vec2(17.0, 31.0);
    period *= 2.0;
    amplitude *= 0.5;
  }
  return value * WARP;
}

float flicker(float seed) {
  float steady = 0.82 + 0.18 * sin(TAU * (uPhase * 13.0 + seed)) * sin(TAU * (uPhase * 7.0 + seed * 1.7));
  float burst = 0.0;
  for (int j = 0; j < 3; j++) {
    float at = hash11(seed * 17.0 + float(j) * 5.3);
    float since = fract(uPhase - at) * 10.0;
    burst += exp(-since * 7.0) * (0.75 + 0.45 * sin(since * 70.0));
  }
  return mix(1.0, steady + burst * 0.9, uFlicker);
}

float glow(float d, float width) {
  float reach = d / (width * 3.5);
  return width / (d + width * 0.08) / (1.0 + reach * reach);
}

vec2 gDrift;
float gWidth;
float gCore;
float gPixel;

vec3 bolt(
  vec2 p,
  vec2 offset,
  float seed,
  float pinned,
  float front,
  float strength,
  float branches,
  float blink,
  float branchGain,
  vec2 range,
  float heat,
  int octaves
) {
  vec2 q = p * uSize + gDrift + offset;
  float pin = pinned > 0.5 ? fbm(gDrift + offset, octaves) * WARP : 0.0;
  float warp = warpField(q, p.x - pin, 1.3 * max(1.0, uGlow), octaves) - pin;
  float crackle = heat > 0.001 ? heat * 0.012 * gnoise(q * 9.0 + vec2(41.0, 7.0), PERIOD * 9.0) : 0.0;
  float x = p.x + warp + crackle;
  float d = length(vec2(x, max(front - p.y, 0.0)));
  float energy = glow(d, gWidth * (1.0 + heat * 0.6)) * strength;
  float core = (1.0 - smoothstep(gCore - gPixel, gCore + gPixel, d)) * min(strength, 1.6);
  float line = glow(d, gWidth * 0.55) * strength;

  for (int k = 0; k < 6; k++) {
    float order = float(k) + 0.5;
    if (order > branches + heat * 2.0) break;
    float h = seed * 31.0 + float(k) * 13.7;
    float start = mix(range.x, range.y, hash11(h));
    float span = mix(0.22, 0.7, hash11(h + 3.0));
    if (pinned > 0.5) span = min(span, max(start - 0.04, 0.06));
    float along = (start - p.y) / span;
    if (along <= 0.0 || along >= 1.0) continue;
    float side = hash11(h + 1.0) > 0.5 ? 1.0 : -1.0;
    float slope = mix(0.35, 1.15, hash11(h + 2.0));
    float boff = x - side * slope * (start - p.y);
    if (abs(boff) - 0.12 * along > gWidth * 13.0) continue;
    float gain = branchGain;
    if (blink > 0.5) {
      float window = fract(uPhase * 3.0 + hash11(h + 4.0));
      float shown = smoothstep(0.0, 0.03, window) * (1.0 - smoothstep(0.3, 0.42, window));
      gain *= max(shown, heat * 0.8);
      if (gain <= 0.001) continue;
      gain *= flicker(seed + order);
    }
    if (gain <= 0.001) continue;
    vec2 jq = q * 3.0 + vec2(order * 11.0, order * 5.0);
    float jag = (gnoise(jq, PERIOD * 3.0) * 0.12 + gnoise(jq * 3.0 + vec2(5.0, 9.0), PERIOD * 9.0) * 0.035) * along;
    float bd = abs(boff - jag);
    float taper = pow(1.0 - along, 1.6) * smoothstep(0.0, 0.2, along) * smoothstep(front, front + 0.08, p.y);
    energy += glow(bd, gWidth * 0.4) * taper * gain;
    line += glow(bd, gWidth * 0.2) * taper * gain;
    core += (1.0 - smoothstep(gCore * 0.6 - gPixel, gCore * 0.6 + gPixel, bd)) * taper * min(gain, 1.0) * 0.8;
  }
  return vec3(energy, core, line);
}

void main() {
  vec2 uv = (2.0 * gl_FragCoord.xy - uResolution) / uResolution.y;
  gPixel = 2.0 / uResolution.y;
  gDrift = vec2(PERIOD) * uPhase;
  gWidth = 0.07 * uGlow;
  gCore = 0.0032 * uThickness;
  float ca = cos(uAngle);
  float sa = sin(uAngle);
  mat2 turn = mat2(ca, -sa, sa, ca);
  vec2 local = turn * uv;
  vec2 pointer = turn * uPointer.xy;
  vec2 toPointer = uv - uPointer.xy;
  float heat = uPointer.z * exp(-dot(toPointer, toPointer) / 0.09);
  int octaves = uResolution.y > 1400.0 ? 8 : 7;

  float energy = 0.0;
  float core = 0.0;
  float line = 0.0;

  for (int b = 0; b < ${MAX_BOLTS}; b++) {
    if (b >= uBolts) break;
    float seed = float(b) * 7.13 + 0.37;
    float lane = uXOffset + (float(b) - 0.5 * float(uBolts - 1)) * uSpread;
    vec2 p = local - vec2(lane, 0.0);
    float near = exp(-pow(pointer.x - lane, 2.0) / 0.5);
    float lean = uPointer.z * uPointer.w * near * exp(-pow(p.y - pointer.y, 2.0) / 0.14);
    p.x -= lean * clamp(pointer.x - lane, -0.45, 0.45) * 0.55;
    float reveal = uIntro >= 1.0 ? 1.0 : smoothstep(0.0, 0.08, uv.y - (1.1 - 2.4 * uIntro));
    float strength = flicker(seed) * reveal * (1.0 + heat * 1.4) * (1.0 + uFlash);
    vec3 hit = bolt(
      p,
      vec2(float(b) * 3.0, float(b) * 5.0),
      seed,
      0.0,
      -1000.0,
      strength,
      uBranches * 6.0,
      1.0,
      reveal,
      vec2(-0.75, 0.9),
      heat,
      octaves
    );
    energy += hit.x;
    core += hit.y;
    line += hit.z;
  }

  for (int j = 0; j < ${MAX_STRIKES}; j++) {
    vec4 strike = uStrikes[j];
    if (strike.w <= 0.001) continue;
    vec4 info = uStrikeInfo[j];
    vec2 p = local - turn * strike.xy;
    if (p.y < strike.z - 1.6) continue;
    vec3 hit = bolt(
      p,
      vec2(info.x * 0.731, info.x * 1.377),
      info.x,
      1.0,
      strike.z,
      strike.w,
      uBranches * 6.0,
      0.0,
      strike.w,
      vec2(0.12, info.y),
      heat,
      octaves
    );
    energy += hit.x + info.z * strike.w * glow(length(p), gWidth * 0.5) * 0.12;
    core += hit.y;
    line += hit.z;
  }

  float e = energy * uIntensity * 0.6;
  float hot = clamp(core + smoothstep(6.0, 20.0, e) * 0.55, 0.0, 1.0);
  vec2 edge = min(gl_FragCoord.xy, uResolution - gl_FragCoord.xy) / (uResolution.y * max(uFade, 0.0001) * 0.5);
  float fade = uFade > 0.0 ? smoothstep(0.0, 1.0, edge.x) * smoothstep(0.0, 1.0, edge.y) : 1.0;

  vec3 rgb;
  float alpha;
  if (uLight > 0.5) {
    float stroke = smoothstep(1.0, 3.6, line * uIntensity);
    float halo = 1.0 - exp(-e * 0.35);
    vec3 ink = uColor * 0.82;
    alpha = clamp(stroke + halo * 0.15, 0.0, 1.0);
    rgb = mix(ink, vec3(1.0), hot * 0.85) * alpha;
  } else {
    vec3 lit = 1.0 - exp(-uColor * e * 0.9);
    rgb = mix(lit, vec3(1.0), hot);
    alpha = clamp(max(rgb.r, max(rgb.g, rgb.b)), 0.0, 1.0);
  }
  float keep = fade * uOpacity;
  outColor = vec4(rgb * keep, alpha * keep);
}
`;

const toRgb = (color) => {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(color).trim());
  if (!match) return [0.5, 0.6, 1];
  const hex = match[1].length === 3 ? match[1].replace(/./g, (d) => d + d) : match[1];
  return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
};
const smootherstep = (t) => {
  const x = Math.min(1, Math.max(0, t));
  return x * x * x * (x * (x * 6 - 15) + 10);
};

const UNIFORMS = ['uResolution','uPhase','uColor','uIntensity','uSize','uThickness','uGlow','uFlicker','uBranches','uXOffset','uAngle','uSpread','uBolts','uPointer','uStrikes','uStrikeInfo','uFlash','uIntro','uLight','uFade','uOpacity'];

export class 闪电背景 {
  constructor(canvas, 选项 = {}) {
    this.canvas = canvas;
    this.设置 = Object.assign({
      color: '#3f445f', bolts: 1, spread: 0.6, branches: 0.5, xOffset: 0, angle: 0,
      size: 1, thickness: 1, glow: 1, intensity: 1, speed: 1, flicker: 0.6,
      mouseInteraction: true, mouseStrength: 1, clickStrike: true, intro: true,
      fade: 0, opacity: 1, lightMode: false, paused: false, dpr: undefined,
    }, 选项);
    this.gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!this.gl) throw new Error('WebGL2 不可用');
    this.已停 = false;
    this.初始化();
  }

  编译(type, source) {
    const gl = this.gl;
    const sh = gl.createShader(type);
    gl.shaderSource(sh, source);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      const log = gl.getShaderInfoLog(sh);
      console.error('[闪电] 着色器编译失败', log);
      window.__glErr = (window.__glErr || '') + '\n' + log;
    }
    return sh;
  }

  初始化() {
    const gl = this.gl;
    const program = gl.createProgram();
    gl.attachShader(program, this.编译(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(program, this.编译(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      const plog = gl.getProgramInfoLog(program);
      console.error('[闪电] 链接失败', plog);
      window.__glErr = (window.__glErr || '') + '\nLINK: ' + plog;
      throw new Error('着色器链接失败');
    }
    this.program = program;
    this.u = {};
    UNIFORMS.forEach((n) => { this.u[n] = gl.getUniformLocation(program, n); });
    this.buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    this.位置 = gl.getAttribLocation(program, 'aPosition');

    this.减动效 = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.视图 = { width: 1, height: 1 };
    this.指针 = { x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0, presence: 0, inside: false };
    this.劈雷 = Array.from({ length: MAX_STRIKES }, () => ({ x: 0, y: 0, born: -1, seed: 0, reach: 2 }));
    this.劈雷数据 = new Float32Array(MAX_STRIKES * 4);
    this.劈雷信息 = new Float32Array(MAX_STRIKES * 4);
    this.下一个 = 0;
    this.相位 = 0.21;
    this.introStart = this.设置.intro && !this.减动效 ? -1 : null;
    this.可见 = true;
    this.raf = 0;
    this.上次 = 0;

    this.绑定事件();
    this.调整尺寸();
    this.画(performance.now());
    this.唤醒();
  }

  绑定事件() {
    const 定位 = (e) => {
      const r = this.canvas.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      return [x, y, x >= 0 && y >= 0 && x <= r.width && y <= r.height];
    };
    addEventListener('pointermove', (e) => {
      const [x, y, inside] = 定位(e);
      const p = this.指针;
      if (inside && !p.inside && p.presence < 0.02) { p.x = x; p.y = y; p.vx = p.vy = 0; }
      p.tx = x; p.ty = y; p.inside = inside;
      if (this.设置.mouseInteraction) this.唤醒();
    }, { passive: true });
    addEventListener('pointerdown', (e) => {
      if (!this.设置.clickStrike || this.减动效) return;
      const [x, y, inside] = 定位(e);
      if (!inside) return;
      const [ux, uy] = this.转Uv(x, y);
      const 弧度 = (this.设置.angle * Math.PI) / 180;
      const sa = Math.sin(弧度), ca = Math.cos(弧度);
      const top = (this.视图.width / this.视图.height) * Math.abs(sa) + Math.abs(ca);
      const st = this.劈雷[this.下一个];
      this.下一个 = (this.下一个 + 1) % MAX_STRIKES;
      st.x = ux; st.y = uy;
      st.reach = top - (-sa * ux + ca * uy) + 0.2;
      st.born = performance.now();
      st.seed = Math.random() * 100;
      this.唤醒();
    }, { passive: true });
    addEventListener('resize', () => { this.调整尺寸(); this.画(performance.now()); this.唤醒(); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.唤醒(); });
  }


  /** 外部触发一次劈雷（模拟点击），像素坐标相对画布 */
  在像素劈雷(x, y) {
    if (this.已停) return;
    const [ux, uy] = this.转Uv(x, y);
    const 弧度 = (this.设置.angle * Math.PI) / 180;
    const sa = Math.sin(弧度);
    const ca = Math.cos(弧度);
    const top = (this.视图.width / this.视图.height) * Math.abs(sa) + Math.abs(ca);
    const st = this.劈雷[this.下一个];
    this.下一个 = (this.下一个 + 1) % MAX_STRIKES;
    st.x = ux;
    st.y = uy;
    st.reach = top - (-sa * ux + ca * uy) + 0.2;
    st.born = performance.now();
    st.seed = Math.random() * 100;
    this.唤醒();
  }

  调整尺寸() {
    const r = this.canvas.getBoundingClientRect();
    const ratio = Math.min(this.设置.dpr ?? window.devicePixelRatio ?? 1, 2);
    // 画布没有 CSS 尺寸时退回窗口尺寸，避免 300x150 被拉伸变糊
    const vw = r.width > 20 ? r.width : innerWidth;
    const vh = r.height > 20 ? r.height : innerHeight;
    this.视图.width = Math.max(1, vw);
    this.视图.height = Math.max(1, vh);
    const w = Math.max(1, Math.round(vw * ratio));
    const h = Math.max(1, Math.round(vh * ratio));
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
  }

  转Uv(x, y) {
    const { width, height } = this.视图;
    return [(2 * x - width) / height, (height - 2 * y) / height];
  }

  画(now) {
    const gl = this.gl, s = this.设置;
    const rgb = toRgb(s.color);
    let flash = 0;
    for (let j = 0; j < MAX_STRIKES; j++) {
      const st = this.劈雷[j];
      const age = st.born < 0 ? -1 : (now - st.born) / 1000;
      const base = j * 4;
      if (age < 0 || age > LIFE) {
        this.劈雷数据.fill(0, base, base + 4);
        this.劈雷信息.fill(0, base, base + 4);
        continue;
      }
      const progress = Math.min(1, age / LEADER);
      const since = age - LEADER;
      let env = 0.45 + 0.35 * progress;
      if (since >= 0) {
        env = 1.8 * Math.exp(-since * 5.5) * (0.85 + 0.2 * Math.sin(since * 70));
        if (since > 0.17) env += Math.exp(-(since - 0.17) * 9);
        if (since > 0.33) env += 0.7 * Math.exp(-(since - 0.33) * 10);
        flash += 0.5 * Math.exp(-since * 9);
        if (since > 0.17) flash += 0.25 * Math.exp(-(since - 0.17) * 12);
      }
      env *= 1 - smootherstep((age - (LIFE - 0.4)) / 0.4);
      this.劈雷数据[base] = st.x;
      this.劈雷数据[base + 1] = st.y;
      this.劈雷数据[base + 2] = st.reach * (1 - progress ** 1.6);
      this.劈雷数据[base + 3] = env;
      this.劈雷信息[base] = st.seed;
      this.劈雷信息[base + 1] = st.reach;
      this.劈雷信息[base + 2] = since >= 0 ? 1 : 0;
      this.劈雷信息[base + 3] = 0;
    }
    const introAmount = this.introStart === null ? 1 : this.introStart < 0 ? 0 : Math.min(1, (now - this.introStart) / 420);
    const [px, py] = this.转Uv(this.指针.x, this.指针.y);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(this.program);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buffer);
    gl.enableVertexAttribArray(this.位置);
    gl.vertexAttribPointer(this.位置, 2, gl.FLOAT, false, 0, 0);
    const u = this.u;
    gl.uniform2f(u.uResolution, this.canvas.width, this.canvas.height);
    gl.uniform1f(u.uPhase, this.相位);
    gl.uniform3f(u.uColor, rgb[0], rgb[1], rgb[2]);
    gl.uniform1f(u.uIntensity, Math.max(0, s.intensity));
    gl.uniform1f(u.uSize, Math.max(0.05, s.size));
    gl.uniform1f(u.uThickness, Math.max(0, s.thickness));
    gl.uniform1f(u.uGlow, Math.max(0.01, s.glow));
    gl.uniform1f(u.uFlicker, this.减动效 ? 0 : Math.min(1, Math.max(0, s.flicker)));
    gl.uniform1f(u.uBranches, Math.min(1, Math.max(0, s.branches)));
    gl.uniform1f(u.uXOffset, s.xOffset);
    gl.uniform1f(u.uAngle, (s.angle * Math.PI) / 180);
    gl.uniform1f(u.uSpread, s.spread);
    gl.uniform1i(u.uBolts, Math.min(MAX_BOLTS, Math.max(1, Math.round(s.bolts))));
    gl.uniform4f(u.uPointer, px, py, this.指针.presence, Math.max(0, s.mouseStrength));
    gl.uniform4fv(u.uStrikes, this.劈雷数据);
    gl.uniform4fv(u.uStrikeInfo, this.劈雷信息);
    gl.uniform1f(u.uFlash, Math.min(1, flash));
    gl.uniform1f(u.uIntro, introAmount);
    gl.uniform1f(u.uLight, s.lightMode ? 1 : 0);
    gl.uniform1f(u.uFade, Math.min(1, Math.max(0, s.fade)));
    gl.uniform1f(u.uOpacity, Math.min(1, Math.max(0, s.opacity)));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  帧(now) {
    this.raf = 0;
    if (this.已停 || !this.可见 || document.hidden) return;
    const s = this.设置;
    const dt = Math.min(0.05, (now - this.上次) / 1000 || 0);
    this.上次 = now;
    if (this.introStart !== null && this.introStart < 0) this.introStart = now;
    if (!s.paused && !this.减动效) this.相位 = (this.相位 + (dt * Math.max(0, s.speed)) / 10) % 1;
    const steps = Math.max(1, Math.ceil(dt / (1 / 120)));
    const h = dt / steps;
    const p = this.指针;
    for (let n = 0; n < steps; n++) {
      p.vx += (120 * (p.tx - p.x) - 19 * p.vx) * h;
      p.vy += (120 * (p.ty - p.y) - 19 * p.vy) * h;
      p.x += p.vx * h;
      p.y += p.vy * h;
    }
    const goal = s.mouseInteraction && p.inside && !this.减动效 ? 1 : 0;
    p.presence += (goal - p.presence) * (1 - Math.exp(-dt / (goal > p.presence ? 0.3 : 0.55)));
    this.画(now);
    const striking = this.劈雷.some((x) => x.born >= 0 && now - x.born < LIFE * 1000 + 50);
    const introducing = this.introStart !== null && now - this.introStart < 450;
    const moving = !s.paused && !this.减动效 && s.speed > 0;
    const settling = Math.abs(goal - p.presence) > 0.002 || Math.abs(p.vx) + Math.abs(p.vy) > 0.5;
    if (moving || striking || introducing || settling) this.raf = requestAnimationFrame((t) => this.帧(t));
  }

  唤醒() {
    if (this.raf || this.已停 || !this.可见 || document.hidden) return;
    this.上次 = performance.now();
    this.raf = requestAnimationFrame((t) => this.帧(t));
  }

  设置主题(暗) {
    // 开屏统一：不区分主题，固定使用深色那套粗亮参数
    this.设置.lightMode = false;
    this.设置.color = '#3f445f';
    this.设置.size = 0.75;
    this.设置.thickness = 1.35;
    this.设置.glow = 1;
    this.设置.intensity = 1;
    this.设置.opacity = 1;
    this.画(performance.now());
    this.唤醒();
  }

  停止() {
    if (this.已停) return;
    this.已停 = true;
    cancelAnimationFrame(this.raf);
    try {
      const gl = this.gl;
      gl.deleteBuffer(this.buffer);
      gl.deleteProgram(this.program);
      const ext = gl.getExtension('WEBGL_lose_context');
      ext && ext.loseContext();
    } catch (e) { /* 忽略 */ }
    this.canvas.style.display = 'none';
  }
}
