/* 惊蛰 · 弧形选项轮盘
   移植自 React Bits「OptionWheel」（MIT + Commons Clause v1.0）
   保留原实现的全部行为：rAF 指数缓动、弧形排列（curve/tilt）、模糊/淡出、
   滚轮翻页、拖拽、点击选中、方向键、可选 tick 音效。React 包装换成原生类。 */

const DEFAULT_ITEMS = ['你好', '谢谢', '对不起', '再见', '请坐', '喝水', '吃饭', '帮助'];

export class 选项轮盘 {
  constructor(容器, 选项 = {}) {
    this.根 = 容器;
    this.设置 = Object.assign({
      items: DEFAULT_ITEMS,
      defaultSelected: 0,
      onChange: null,
      textColor: '#a6a6a6',
      activeColor: '#ffffff',
      side: 'left',
      fontSize: 3,
      spacing: 1.4,
      curve: 1,
      tilt: 6,
      blur: 2,
      fade: 0.25,
      minOpacity: 0.05,
      smoothing: 200,
      inset: 80,
      loop: false,
      draggable: true,
      soundUrl: '',
      soundVolume: 0.5,
      dragArea: null,
    }, 选项);

    this.pos = this.设置.defaultSelected;
    this.target = this.设置.defaultSelected;
    this.raf = null;
    this.last = 0;
    this.selected = this.设置.defaultSelected;
    this.drag = null;
    this.dragMoved = false;
    this.audio = null;
    this.audioUrl = '';
    this.lastTick = 0;
    this.wheelTimer = null;
    this.remPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;

    this.构建();
    this.绑定();
    this.应用目标(this.target, false);
  }

  get 配置() {
    const s = this.设置;
    return {
      count: s.items.length,
      items: s.items,
      rowH: Math.max(s.fontSize * s.spacing * this.remPx, 1),
      curve: s.curve, tilt: s.tilt, blur: s.blur, fade: s.fade,
      minOpacity: s.minOpacity, side: s.side, loop: s.loop,
      smoothing: s.smoothing, draggable: s.draggable,
      soundUrl: s.soundUrl, soundVolume: s.soundVolume,
    };
  }

  设置主题(暗) {
    this.根.style.setProperty('--ow-text-color', 暗 ? '#7d828d' : '#9a9ea8');
    this.根.style.setProperty('--ow-active-color', 暗 ? '#ffffff' : '#0d0d0d');
  }

  构建() {
    const s = this.设置;
    this.根.className = 'option-wheel' + (s.side === 'right' ? ' option-wheel--right' : '');
    this.根.setAttribute('role', 'listbox');
    this.根.tabIndex = 0;
    this.根.style.setProperty('--ow-font-size', s.fontSize + 'rem');
    this.根.style.setProperty('--ow-inset', s.inset + 'px');
    this.根.innerHTML = '';
    this.项们 = s.items.map((label, i) => {
      const d = document.createElement('div');
      d.className = 'option-wheel__item';
      d.setAttribute('role', 'option');
      d.textContent = label;
      d.onclick = () => this.点击选(i);
      this.根.appendChild(d);
      return d;
    });
  }

  绑定() {
    const 根 = this.根;
    const 拖区 = this.设置.dragArea || 根;
    根.addEventListener('wheel', (e) => {
      e.preventDefault();
      const cfg = this.配置;
      const delta = e.deltaMode === 1 ? e.deltaY * 24 : e.deltaY;
      const step = Math.max(-1, Math.min(1, delta / cfg.rowH));
      this.应用目标(this.target + step, false);
      if (this.wheelTimer) clearTimeout(this.wheelTimer);
      this.wheelTimer = setTimeout(() => this.应用目标(this.target, true), 140);
    }, { passive: false });

    拖区.addEventListener('pointerdown', (e) => {
      if (!this.配置.draggable) return;
      this.drag = { y: e.clientY, start: this.target, id: e.pointerId };
      this.dragMoved = false;
      根.classList.add('option-wheel--dragging');
    });
    拖区.addEventListener('pointermove', (e) => {
      if (!this.drag) return;
      const dy = e.clientY - this.drag.y;
      if (!this.dragMoved && Math.abs(dy) > 4) {
        this.dragMoved = true;
        try { 根.setPointerCapture(this.drag.id); } catch (err) {}
      }
      if (this.dragMoved) this.应用目标(this.drag.start - dy / this.配置.rowH, false);
    });
    const 结束 = () => {
      if (!this.drag) return;
      this.drag = null;
      根.classList.remove('option-wheel--dragging');
      if (this.dragMoved) this.应用目标(this.target, true);
    };
    拖区.addEventListener('pointerup', 结束);
    拖区.addEventListener('pointercancel', 结束);

    根.addEventListener('keydown', (e) => {
      let d = null;
      if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') d = -1;
      else if (e.key === 'ArrowDown' || e.key === 'ArrowRight') d = 1;
      if (d == null) return;
      e.preventDefault();
      this.应用目标(Math.round(this.target) + d, true);
    });
  }

  帧(now) {
    const dt = Math.min((now - this.last) / 1000, 0.05);
    this.last = now;
    const cfg = this.配置;
    const tau = Math.max(cfg.smoothing, 1) / 1000;
    const k = 1 - Math.exp(-dt / tau);

    let next = this.pos + (this.target - this.pos) * k;
    const 停 = Math.abs(this.target - next) < 0.001;
    if (停) next = this.target;
    this.pos = next;

    const mirror = cfg.side === 'right' ? -1 : 1;
    const tiltRad = (cfg.tilt * Math.PI) / 180;
    const R = tiltRad > 0.0005 ? cfg.rowH / tiltRad : 0;

    for (let i = 0; i < cfg.count; i++) {
      const el = this.项们[i];
      if (!el) continue;
      let d = i - next;
      if (cfg.loop && cfg.count > 1) {
        d = ((d % cfg.count) + cfg.count) % cfg.count;
        if (d > cfg.count / 2) d -= cfg.count;
      }
      const dist = Math.abs(d);
      let x = 0, y = d * cfg.rowH, rot = 0;
      if (R > 0) {
        const ang = Math.max(-Math.PI / 2, Math.min(Math.PI / 2, d * tiltRad));
        y = R * Math.sin(ang);
        x = -mirror * R * (1 - Math.cos(ang)) * cfg.curve;
        rot = (mirror * ang * 180) / Math.PI;
      }
      el.style.transform = `translate(${x.toFixed(2)}px, calc(${y.toFixed(2)}px - 50%)) rotate(${rot.toFixed(3)}deg)`;
      el.style.opacity = String(Math.max(cfg.minOpacity, 1 - dist * cfg.fade));
      el.style.filter = cfg.blur > 0 ? `blur(${(dist * cfg.blur).toFixed(2)}px)` : 'none';
      el.style.setProperty('--ow-p', Math.max(0, 1 - Math.min(dist, 1)).toFixed(4));
    }

    this.raf = 停 ? null : requestAnimationFrame((t) => this.帧(t));
  }

  启动循环() {
    if (this.raf != null) cancelAnimationFrame(this.raf);
    this.last = performance.now();
    this.raf = requestAnimationFrame((t) => this.帧(t));
  }

  响一下() {
    const { soundUrl, soundVolume } = this.配置;
    if (!soundUrl) return;
    const now = performance.now();
    if (now - this.lastTick < 70) return;
    this.lastTick = now;
    if (!this.audio || this.audioUrl !== soundUrl) {
      this.audio = new Audio(soundUrl);
      this.audio.preload = 'auto';
      this.audioUrl = soundUrl;
    }
    this.audio.volume = Math.min(Math.max(soundVolume, 0), 1);
    try { this.audio.currentTime = 0; this.audio.play()?.catch(() => {}); } catch (e) {}
  }

  应用目标(value, snap) {
    const cfg = this.配置;
    let v = value;
    if (!cfg.loop) v = Math.min(Math.max(v, 0), Math.max(cfg.count - 1, 0));
    if (snap) v = Math.round(v);
    this.target = v;
    const idx = ((Math.round(v) % cfg.count) + cfg.count) % cfg.count;
    if (idx !== this.selected) {
      this.selected = idx;
      this.项们.forEach((el, i) => {
        el.classList.toggle('option-wheel__item--selected', i === idx);
        el.setAttribute('aria-selected', i === idx ? 'true' : 'false');
      });
      this.设置.onChange?.(idx, cfg.items[idx]);
      this.响一下();
    }
    this.启动循环();
  }

  点击选(index) {
    if (this.dragMoved) return;
    const cfg = this.配置;
    const cur = this.target;
    let d = index - (((cur % cfg.count) + cfg.count) % cfg.count);
    if (cfg.loop && cfg.count > 1) {
      if (d > cfg.count / 2) d -= cfg.count;
      else if (d < -cfg.count / 2) d += cfg.count;
    }
    this.应用目标(cur + d, true);
  }

  换词条(新词们) {
    this.设置.items = 新词们;
    this.selected = -1;
    this.pos = this.target = 0;
    this.构建();
    this.应用目标(0, true);
  }

  销毁() {
    if (this.raf != null) cancelAnimationFrame(this.raf);
    this.raf = null;
    this.audio?.pause();
  }
}
