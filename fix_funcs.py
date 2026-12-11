import io
P = r"D:\Thunder_正式\网页\站\demo.js"
s = io.open(P, encoding="utf-8").read()
if "按住说话" not in s:
    块 = '''
  // 按住说话（浏览器语音识别）
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const talk = document.getElementById('talk');
  if (talk) {
    if (SR) {
      let rec = null;
      talk.onclick = () => {
        if (rec) { rec.stop(); rec = null; talk.textContent = '按住说话'; return; }
        rec = new SR();
        rec.lang = 'zh-CN';
        rec.interimResults = false;
        rec.onresult = (e) => { const t = e.results[0][0].transcript; if (t) 处理(t); };
        rec.onend = () => { rec = null; talk.textContent = '按住说话'; };
        rec.onerror = () => toast('没听清，试试打字或自选词');
        rec.start();
        talk.textContent = '正在听…点一下结束';
      };
    } else {
      talk.onclick = () => toast('这个浏览器不支持语音识别，请用输入框');
    }
  }

  // 上报缺词
  const report = document.getElementById('report');
  if (report) {
    report.onclick = () => {
      const t = (document.getElementById('subtitle') || {}).textContent || '';
      try {
        const arr = JSON.parse(localStorage.getItem('missingReports') || '[]');
        arr.push({ text: t, at: new Date().toISOString() });
        localStorage.setItem('missingReports', JSON.stringify(arr));
      } catch (e) {}
      toast('已记录缺词：' + t);
    };
  }

  // 试播手指动作
  const testClip = document.getElementById('testClip');
  if (testClip) {
    testClip.onclick = () => { 舞台?.playTestClip(); toast('试播手指开合'); };
  }
'''
    s = s.replace("  await 读数据();", 块 + "\n  await 读数据();", 1)
    io.open(P, "w", encoding="utf-8", newline="\n").write(s)
    print("已补回 说话/上报/试播 三个功能")
