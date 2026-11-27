// 配置：路径和阈值都放这里，前端以后要调也只改这一个文件

export const CONFIG = {
  // 页面在 /web/ 下，项目根目录是上一级
  dataUrl: '../句库/句子表.json',

  // 数字人：按顺序找，找到哪个用哪个（这样你们下载的文件叫 .glb 还是 .vrm 都不用改代码）
  // 也支持自己随便起名，只要告诉我名字，我加到这两个列表里
  avatarUrls: [
    '../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx', // 冰之女皇（FBX + 贴图）
    '../素材/数字人/avatar.vrm',                          // 动漫 VRM（备用）
    '../素材/数字人/avatar.glb',                          // 写实 GLB（备用）
  ],

  // 手部特写：优先用手模；没有的话自动复用数字人的模型，只用第二台相机怼近左手（临时方案）
  handUrls: [
    '../素材/手部模型/hand.glb',
    '../素材/手部模型/hand.vrm',
  ],

  // 每条句子的动作数据（B 的管线产出，格式同 three.ws 的 clip）
  clipUrl: (slug) => `../句库/动作文件/${slug}.json`,

  // 2D 兜底素材（C 拍完的转码版）
  videoUrl: (slug) => `../句库/动作文件/${slug}.mp4`,

  // 匹配阈值：低于这个分数就明说「这句我还不会」，绝不硬凑
  // 宁可不匹配（说明缺词），也不要配错（比缺词更糟）
  matchThreshold: 0.5,

  // 语音识别语言
  speechLang: 'zh-CN',
};
