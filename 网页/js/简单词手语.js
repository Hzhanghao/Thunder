// 简单词手语：用词库里现成的词级 3D 动作做日常词学习
// 数据见 句库/词库/简单词.json
import { Stage, 初始姿势 } from './三维舞台.js?v=29';

const AVATAR = '../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx';

let manifest = null;

export async function initSimpleWords(paneEl) {
  const stage = new Stage(paneEl, 'avatar');
  await stage.init();
  await stage.loadModel(encodeURI(AVATAR));
  try {
    const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
    if (r.ok) { const p = await r.json(); 初始姿势.写(p); 初始姿势.应用(stage); }
  } catch { /* 基础姿势缺失时用模型默认 */ }
  window.__simpleWordStage = stage;
  manifest = await fetch('../句库/词库/简单词.json', { cache: 'no-store' }).then((r) => r.json());
  return stage;
}

export function getCategories() {
  return manifest?.categories || [];
}

export async function playWord(stage, entry) {
  if (!entry?.clip) return { ok: false, reason: 'no-clip' };
  const clip = await fetch('../句库/手语动作/clips/' + entry.clip, { cache: 'no-store' })
    .then((r) => { if (!r.ok) throw new Error('clip ' + r.status); return r.json(); });
  return stage.playClip(clip);
}
