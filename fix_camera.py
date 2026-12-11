import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 学习页：模型加载后把相机拉远 18%，避免脚被裁/显得过大
l = io.open(BASE + r"\学习.html", encoding="utf-8").read()
if "取景" not in l:
    l = l.replace("  舞台 = stage;\n  $('#skeleton')?.classList.add('off');",
"""  舞台 = stage;
  // 取景：相机稍微拉远，保证人物完整（右栏是竖长比例，默认取景会偏大）
  try {
    const 目标 = stage.controls?.target?.clone?.() || new THREE.Vector3(0, 1, 0);
    stage.camera.position.sub(目标).multiplyScalar(1.2).add(目标);
    stage.camera.updateProjectionMatrix?.();
    stage.controls?.update?.();
  } catch (e) { console.warn('取景调整失败', e); }
  $('#skeleton')?.classList.add('off');""")
    io.open(BASE + r"\学习.html", "w", encoding="utf-8", newline="\n").write(l)
    print("① 学习页相机拉远 20%")

# ② 演示页同样检查（1.9 竖画面也可能裁脚）
d = io.open(BASE + r"\demo.js", encoding="utf-8").read()
if "相机微调" not in d:
    d = d.replace("  舞台 = stage;\n  $('#skeleton').classList.add('off');",
"""  舞台 = stage;
  // 相机微调：留出脚部空间
  try {
    const 目标 = stage.controls?.target?.clone?.() || new THREE.Vector3(0, 1, 0);
    stage.camera.position.sub(目标).multiplyScalar(1.06).add(目标);
    stage.camera.updateProjectionMatrix?.();
    stage.controls?.update?.();
  } catch (e) { /* 相机微调 */ }
  $('#skeleton').classList.add('off');""")
    io.open(BASE + r"\demo.js", "w", encoding="utf-8", newline="\n").write(d)
    print("② 演示页相机拉远 6%")
