# NIGHT_REPORT · 手语数据接入界面（夜间托管）

- 工作时间：2026-12-11 23:52 → 2026-12-12 00:45（约 53 分钟，全部任务达标后提前收工）
- 备份：`D:\备份-完美前端-1211-2349.zip`（437 KB，含 网页/站、网页/js、动作编辑器.html）

## 一、完成情况（TASKS.md 6 项全部 ✅，每项都独立验证）

| 项 | 内容 | 结果 | 证据 |
|---|---|---|---|
| T1 | 演示页输入词 → 播真实 3D 手语片段 | ✅ 输入「爱」→ `sign_language_word_00000115`，2.12s，进度 0→2.1/2.1 | `D:\NIGHT_ARTIFACTS\t1-love.png` |
| T2 | 自选词下拉接真实词库 | ✅ 301 项 / 13 分组；选「爱」即播 | `t2-verified.png` |
| T3 | 40 句按 keywords 拼词序列播放 | ✅ 「你好」= 你(1.84)+好(2.16)=4.00s，进度 4.0/4.0 | `t3-verified.png` |
| T4 | 学习页轮盘接真实词库 | ✅ 60 个真实词、索引 1358；切「爱」播 2.1s、切「八」播 `00000517` | `t4-verified.png` / `learn-regress.png` |
| T5 | 容错与边界 | ✅ 坏词库/坏 tracks/404/连切 10 词均不白屏、`__nightErrors=0` | `t56-verified.png` |
| T6 | 索引与缓存 | ✅ 同一 clip 重复播放仅 1 次网络请求；词库单次加载 | 子代理 network 记录 + 现场 `requests=1 cacheHits=1` |

## 二、数据接入方案（实际链路）

```
句库/词库/手语词库.json              1419 词（has3d 1418）
   └─ words[i] = {id:"00000115", word:"爱", pinyin:"ai", categories:[...], has3d:true, duration:2.12}
        ↓ 前端建索引 window.__词库索引 / __learnIndex（word + raw 都可命中，1613~1614 项）
句库/手语动作/clips/sign_language_word_<id>.json     1002 个唯一 3D 片段，36 tracks/clip
   └─ {name, duration, tracks:[{type:"quaternion", name:"Bip001_L_UpperArm.quaternion", times:[...], values:[...]}]}
        ↓ fetch + 内存缓存（同片段只请求一次）
网页/js/三维舞台.js  Stage.playClip(clip)            实际驱动骨骼播放
```

- 页面级接入：
  - `网页/站/demo.js`：T1 整词优先 → T3 句子拆词序列 → 原「句子表/动作文件」回退。
  - `网页/站/learn-data.js` + `学习.html`：学习页轮盘词表来自真实词库，选中即播。
  - `网页/站/请求.js`：统一 `safeFetchJson`（8s 超时）、`window.__nightErrors`、`?broken=1` 容错测试开关（默认关闭）。
- 句子级：`句库/句子表.json` 的 `has_3d` 全为 false，所以 40 句按 `keywords` 逐词拼序列，不伪造句子级 3D。

## 三、怎么启动与验证

```powershell
# 1) 起服务（已有桌面快捷方式「惊蛰网站」等价）
cd D:\Thunder_正式
python 启动服务.py 8000

# 2) 演示页
http://localhost:8000/网页/站/演示.html
  · 输入「爱」回车 → 字幕「爱」，进度 2.1/2.1
  · 输入「你好」回车 → 4.0s 序列播放
  · 自选词下拉 301 项，任选一个播放

# 3) 学习页
http://localhost:8000/网页/站/学习.html
  · 轮盘 60 个真实词，切换即播（如「八」1.5s、「爱」2.1s）

# 4) 容错自查
http://localhost:8000/网页/站/演示.html?broken=1    # 应回退到旧动作块链路（3 项），不白屏
http://localhost:8000/网页/站/学习.html?broken=1    # 应回退内置 10 词
```

## 四、遗留与建议

1. **时长口径差异**：词库 `duration`（如 2.12）比 clip 文件 `duration`（2.6，含首尾各 6 帧垫帧）短约 0.5s。现按词库时长显示进度；若要与画面完全吻合，建议后续用 clip 的实际播放时长（`playClip` 裁帧后）。
2. **1002 vs 1418**：has3d 词 1418，但唯一 clip 仅 1002（同义变体共用），约 400 个词会提示「暂无 3D 动作」。属于数据本身缺口，不是代码问题。
3. **未推送**：本轮 6 个提交都在本地（`git log` 见 `T1..T5+T6`），远端 `Thunder` 需你在 GitHub Desktop 点 Push。
4. **未做（清单外，仅记录）**：句子级 3D 烘焙、学习页进度条、编辑器与真实 clips 的预览联动（编辑器本身按交接说明「已确认 OK」，本轮未改）。
5. **夜间循环提醒已删除**（按收工条件，全部达标）。

## 五、本轮提交

```
T1  演示页接入真实手语词库与 clips
T2  自选词下拉接真实词库
T3  40 句按 keywords 拼真实 clips 序列播放
T4  学习页轮盘接真实词库
T5+T6 容错兜底与缓存统计
+ 文档：TASKS.md / NIGHT_RUN.md / NIGHT_REPORT.md
```
