import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 主区域改为满宽（原来被 min(1180px) 限宽，两侧留了边）
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c += """

/* 演示页满宽：舞台左右不再留边 */
.demo-main{width:100% !important; max-width:none !important;
  padding-left:clamp(12px,2vw,28px) !important; padding-right:clamp(12px,2vw,28px) !important}
"""
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)
print("① 主区改为满宽")

# ② 相机取景：按宽高都比，留 8% 边距（避免人物被裁）
j = io.open(BASE + r"\demo.js", encoding="utf-8").read()
if "function 取景适配" not in j:
    函数 = '''
/** 相机取景：宽高都装得下，留 8% 边距（舞台变宽后人物不再被放大） */
function 取景适配() {
  if (!舞台 || !舞台.model) return;
  const THREE = 舞台.THREE;
  const 盒 = new THREE.Box3().setFromObject(舞台.model);
  const 尺寸 = 盒.getSize(new THREE.Vector3());
  const 中心 = 盒.getCenter(new THREE.Vector3());
  const 画布 = 舞台.renderer.domElement;
  const 宽高比 = 画布.clientWidth / Math.max(1, 画布.clientHeight);
  const fov弧度 = (舞台.camera.fov * Math.PI) / 180;
  const 高距 = (尺寸.y / 2) / Math.tan(fov弧度 / 2);
  const 宽距 = (尺寸.x / 2) / (Math.tan(fov弧度 / 2) * 宽高比);
  const 距离 = Math.max(高距, 宽距) * 1.08;
  舞台.camera.position.set(中心.x, 中心.y, 中心.z + 距离);
  舞台.camera.lookAt(中心);
  if (舞台.controls) { 舞台.controls.target.copy(中心); 舞台.controls.update(); }
}
window.addEventListener('resize', () => setTimeout(取景适配, 120));
'''
    j = j.replace("async function 启动() {", 函数 + "\nasync function 启动() {", 1)
    j = j.replace("  适配一屏();\n  [80, 300, 800, 1600].forEach((ms) => setTimeout(适配一屏, ms));",
                  "  适配一屏();\n  [80, 300, 800, 1600].forEach((ms) => setTimeout(适配一屏, ms));\n  [400, 1200, 2400].forEach((ms) => setTimeout(取景适配, ms));")
    io.open(BASE + r"\demo.js", "w", encoding="utf-8", newline="\n").write(j)
    print("② 取景适配已加")
