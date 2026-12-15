# -*- coding: utf-8 -*-
"""
惊蛰 · 部署前自检脚本
用途：把项目搬到新电脑/服务器后，先跑这个，它会告诉你缺什么、哪儿接不上。

用法：
    python3 检查资源.py
    python3 检查资源.py E:\\path\\to\\project     # 指定项目根目录

退出码：0 = 全部就绪；1 = 有缺失
"""
import io
import json
import os
import sys

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

问题 = []
提示 = []


def 记(ok, 说明, 修复=""):
    if ok:
        print("  [OK]   " + 说明)
    else:
        print("  [缺失] " + 说明)
        问题.append(说明)
        if 修复:
            提示.append(说明 + " → " + 修复)


def 检查文件(相对, 说明=None, 修复=None):
    路径 = os.path.join(ROOT, 相对)
    ok = os.path.isfile(路径)
    记(ok, 说明 or 相对, 修复)


def 检查目录(相对, 最少文件数=1, 说明=None, 修复=None):
    路径 = os.path.join(ROOT, 相对)
    if not os.path.isdir(路径):
        记(False, 说明 or (相对 + "/"), 修复)
        return 0
    n = 0
    for _, _, files in os.walk(路径):
        n += len(files)
    记(n >= 最少文件数, "%s/（%d 个文件）" % (说明 or 相对, n), 修复)
    return n


def 读json(相对, 修复=None):
    路径 = os.path.join(ROOT, 相对)
    if not os.path.isfile(路径):
        记(False, "JSON：" + 相对, 修复)
        return None
    try:
        with io.open(路径, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        记(False, "JSON 解析失败：%s（%s）" % (相对, e), "文件可能被截断，重新拷贝一次")
        return None


print("项目根目录：" + ROOT)
print("")

print("一、服务脚本与文档")
检查文件("启动服务.py", "启动服务.py", "从仓库重新获取")
检查文件("交付说明-网站.md", "交付说明-网站.md")
检查文件("部署说明-给部署AI.md", "部署说明-给部署AI.md")

print("")
print("二、网页（站）")
站目录 = os.path.join(ROOT, "网页", "站")
for f in ("index.html", "演示.html", "学习.html", "common.css", "home.js", "demo.js",
          "lightning.js", "tech-text.js", "tech-titles.js", "reveal.js",
          "option-wheel.js", "option-wheel.css", "骨架适配.js", "表情.js", "头发风场.js"):
    检查文件(os.path.join("网页", "站", f), "网页/站/" + f)

print("")
print("三、网页（依赖模块）")
for f in ("三维舞台.js", "配置.js", "词库分词.js", "匹配句子.js", "单字绑定.js", "简单词手语.js"):
    检查文件(os.path.join("网页", "js", f), "网页/js/" + f, "从仓库重新获取（队友模块）")

print("")
print("四、第三方库（three.js）")
检查文件(os.path.join("网页", "第三方", "three", "three.module.js"), "网页/第三方/three/three.module.js",
         "从仓库重新获取，注意别漏 网页/第三方 整个目录")
检查文件(os.path.join("网页", "第三方", "three", "addons", "loaders", "FBXLoader.js"),
         "网页/第三方/three/addons/loaders/FBXLoader.js")
检查目录(os.path.join("网页", "第三方", "three", "addons"), 5, "网页/第三方/three/addons")

print("")
print("五、数据（句库）")
词库 = 读json(os.path.join("句库", "词库", "手语词库.json"), "从仓库重新获取")
if isinstance(词库, dict):
    words = 词库.get("words") or []
    记(len(words) > 1000, "手语词库.json（%d 词）" % len(words), "词条数异常，检查文件是否完整")
简单词 = 读json(os.path.join("句库", "词库", "简单词.json"), "从仓库重新获取")
if isinstance(简单词, dict):
    类数 = len(简单词.get("categories") or [])
    记(类数 >= 5, "简单词.json（%d 类）" % 类数)
读json(os.path.join("句库", "基础姿势.json"), "从仓库重新获取（初始抱手姿势）")
读json(os.path.join("句库", "句子表.json"), "从仓库重新获取（40 句）")

clips_目录 = os.path.join(ROOT, "句库", "手语动作", "clips")
n_clips = 0
if os.path.isdir(clips_目录):
    for name in os.listdir(clips_目录):
        if name.endswith(".json"):
            n_clips += 1
记(n_clips >= 900, "句库/手语动作/clips/（%d 段动作）" % n_clips,
   "动作文件没跟过来，从仓库重新获取（约 124MB）")

print("")
print("六、素材（不进 Git，必须单独拷）")
模型 = os.path.join("素材", "数字人", "冰之女皇", "Model", "Anastasya_Model.fbx")
检查文件(模型, "素材/数字人/冰之女皇/Model/Anastasya_Model.fbx",
         "模型不在仓库里，需要从原机器拷贝整个 素材/数字人/ 目录")
检查目录(os.path.join("素材", "数字人"), 1, "素材/数字人", "从原机器拷贝整个目录（约 348MB）")

print("")
print("七、路径连通性（页面里的相对路径能不能解析到）")
# 网页/站/xxx.js 里写的 ../js/xxx 之类，检查关键几条
依赖对 = [
    (os.path.join("网页", "站", "index.html"), os.path.join("网页", "站")),
    (os.path.join("网页", "站", "演示.html"), os.path.join("网页", "站")),
    (os.path.join("网页", "站", "学习.html"), os.path.join("网页", "站")),
]
for html, base in 依赖对:
    p = os.path.join(ROOT, html)
    记(os.path.isfile(p), "页面存在：" + html)

# 演示页需要 ../../句库
演示依赖 = os.path.join(ROOT, "句库", "词库", "手语词库.json")
记(os.path.isfile(演示依赖), "演示页 → ../../句库/词库/手语词库.json 可解析",
   "保持 网页/ 与 句库/ 同级")

print("")
print("八、结论")
if not 问题:
    print("  ✅ 资源齐备，可以启动：python3 启动服务.py 8000")
    print("     然后访问 http://<地址>:8000/网页/站/index.html")
    sys.exit(0)
else:
    print("  ❌ 有 %d 项缺失：" % len(问题))
    for q in 问题:
        print("     - " + q)
    if 提示:
        print("")
        print("  修复建议：")
        for t in 提示:
            print("     - " + t)
    sys.exit(1)
