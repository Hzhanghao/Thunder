import io
P = r"D:\Thunder_正式\网页\站\home.js"
h = io.open(P, encoding="utf-8").read()

旧 = """      液态 = new 闪电背景($('#liquid'));
      液态.设置主题?.(document.documentElement.dataset.theme === 'dark');
    } catch (e) {
      console.warn('液态着色器启动失败，用渐变兜baseCol', e);
      $('#liquid').style.background = 'radial-gradient(60% 60% at 30% 20%,#1d3b45,#0b0d12 70%)';
    }"""
新 = """      液态 = new 闪电背景($('#liquid'), {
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
      window.__err = '闪电: ' + (e && e.message || e);
    }"""
if 旧 in h:
    h = h.replace(旧, 新)
    io.open(P, "w", encoding="utf-8", newline="\n").write(h)
    print("参数已逐项写入 (19 项)")
else:
    print("锚点未命中")
