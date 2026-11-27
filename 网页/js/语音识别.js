// 语音识别适配层
// 优先用浏览器自带 Web Speech API（Chrome/Edge 可用，但国内网络可能连不上 Google 服务）
// 不可用时返回 null，界面自动退回到打字输入 —— 游园会现场永远有兜底

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

export const supported = Boolean(SR);

export function createRecognizer({ lang = 'zh-CN', onPartial, onFinal, onError }) {
  if (!SR) return null;

  const rec = new SR();
  rec.lang = lang;
  rec.continuous = false;
  rec.interimResults = true;
  rec.maxAlternatives = 1;

  let finalText = '';

  rec.onresult = (e) => {
    let interim = '';
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) finalText += r[0].transcript;
      else interim += r[0].transcript;
    }
    if (interim && onPartial) onPartial(interim);
    if (finalText && onFinal) onFinal(finalText.trim());
  };

  rec.onerror = (e) => {
    if (onError) onError(e.error || 'unknown');
  };

  return {
    start() {
      finalText = '';
      try {
        rec.start();
        return true;
      } catch {
        return false;
      }
    },
    stop() {
      try {
        rec.stop();
      } catch {
        /* 忽略 */
      }
    },
  };
}
