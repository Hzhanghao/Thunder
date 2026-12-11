// 拼音手语：汉语手指字母 30 个指式（26 字母 + ZH/CH/SH/NG）
// 手形来自示范视频逐音节关键帧重定向；视频为镜像自拍，已还原到右手。
import { Stage, 初始姿势 } from './三维舞台.js?v=29';

const AVATAR = '../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx';

export const SYLLABLE_DESC = {
  A: '拇指伸出、指尖向上，其余四指弯曲贴掌心，手背朝右。',
  B: '四指并拢直立，拇指弯向掌心，手心向前偏左。',
  C: '拇指上弯，四指并拢下弯，指尖相对成 C 形，虎口朝内。',
  D: '握拳，拇指搭在中指中节上。',
  E: '中指、无名指、小指伸直分开、指尖向左；食指弯曲，拇指搭在食指上。',
  F: '食指、中指伸直分开，指尖向左；其余三指握拳。',
  G: '食指伸直、指尖向左，其余四指握拳。',
  H: '食指、中指并拢伸直向上，拇指搭在无名指上。',
  I: '食指伸直向上，拇指搭在中指上。',
  J: '食指弯曲成钩状，向上。',
  K: '食指向上，中指与之成 90°，拇指向下压住中指。',
  L: '拇指与食指伸直分开成 L 形，其余三指握拳，虎口向上。',
  M: '拇、小指弯曲相搭，食、中、无名三指并拢弯曲压在拇指上。',
  N: '拇、无名、小指弯曲相搭，食、中二指并拢弯曲压在拇指上。',
  O: '四指并拢弯曲，拇指与食指、中指相抵成 O 形。',
  P: '拇指与食指成圆，其余三指伸直向下。',
  Q: '拇指、食指、中指相捏。',
  R: '拇指向上、食指向左伸出，手背朝外。',
  S: '四指弯曲 90° 贴向掌心，拇指向上伸直。',
  T: '拇指与中指、无名指相抵成圆，食指与小指向上伸直。',
  U: '四指并拢向上伸直，拇指分开。',
  V: '食指、中指分开成 V 形。',
  W: '食、中、无名三指分开成 W 形。',
  X: '中指搭在食指上成叉形。',
  Y: '拇指、小指伸出向上，其余三指弯曲。',
  Z: '食指、小指伸直，指尖向左。',
  ZH: '食、中、小三指伸直，指尖向左，手背向外，拇指和无名指弯曲，拇指搭在无名指上。',
  CH: '食、中、无名、小四指并齐伸直，与拇指相抵，手背向上。',
  SH: '食指和中指并齐弯曲，靠近手掌的一节与手掌成 90°，拇指向上伸出，无名指和小指弯回贴在手心，手心向前偏左。',
  NG: '小指伸直，指尖向左，其余四指握拳，虎口向上，手背朝外。',
};

let manifest = null;

export async function initPinyin(paneEl, handPaneEl = null) {
  const stage = new Stage(paneEl, 'avatar');
  await stage.init();
  await stage.loadModel(encodeURI(AVATAR));
  try {
    const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
    if (r.ok) { const p = await r.json(); 初始姿势.写(p); 初始姿势.应用(stage); }
  } catch { /* 基础姿势缺失时用模型默认 */ }
  if (handPaneEl) {
    try {
      const hand = new Stage(handPaneEl, 'hand');
      await hand.init();
      await hand.loadCloned(stage, { autoPose: false, frameHand: true, handSide: 'R' });
      hand.followHand?.('R', { distance: 0.95, fov: 24 });
      stage.handStage = hand;
    } catch (e) {
      console.warn('[拼音手语] 手部特写初始化失败', e);
    }
  }
  window.__pinyinStage = stage;
  manifest = await fetch('../句库/词库/拼音手语.json', { cache: 'no-store' }).then((r) => r.json());
  return stage;
}

export async function playSyllable(stage, syllable) {
  const item = manifest?.syllables?.[syllable];
  if (!item) return { ok: false, reason: 'no-syllable' };
  const clip = await fetch('../句库/手语动作/clips/' + item.clip, { cache: 'no-store' })
    .then((r) => { if (!r.ok) throw new Error('clip ' + r.status); return r.json(); });
  // A–D 是用户视频提取的左手动作，其余指式仍是右手；特写跟着片段的手
  const isLeft = /Bip001_L_/.test(clip.tracks?.[0]?.name || '');
  try {
    stage.handStage?.followHand(isLeft ? 'L' : 'R', { distance: 0.95, fov: 24 });
    const label = stage.handStage?.pane?.querySelector('.pane-label, .tag');
    if (label) label.textContent = `手部特写（同一模型的${isLeft ? '左' : '右'}手）`;
  } catch { /* 特写可选 */ }
  const res = stage.playClip(clip);
  try { stage.handStage?.playClip(clip); } catch { /* 特写失败不影响主画面 */ }
  return { ...res, hold: item.hold };
}
