# NIGHT_RUN · 夜间运行日志

## 2026-12-11 23:52 · 第 0 轮（读程序 + 基线 + 备份）

### 备份
- 前端完整备份：`D:\备份-完美前端-1211-2349.zip`（437 KB，含 网页/站 + 网页/js + 动作编辑器.html）

### 读到的程序事实
- 服务：`启动服务.py`，端口 8000；API：`/api/动作块列表`、`/api/模型列表`、`/api/保存动作`、`/api/保存动作块`、`/api/保存基础姿势`、`/api/撤销基础姿势`、`/api/保存句子动作表`。
- 编辑界面：`网页/动作编辑器.html` + `网页/js/动作编辑器.js`（30.9 KB）；读 `句库/基础姿势.json`，保存走 `/api/保存动作块`；动作库列表走 `/api/动作块列表`。
- 三维：`网页/js/三维舞台.js`（41.5 KB），对外关键方法 `init()`、`loadModel(url)`、`playClip(clip)`、`followHand()`、`_applyPoseObject()`。
- 演示页：`网页/站/演示.html` + `demo.js`；数据走 `句库/句子表.json`（40 句，`has_3d:false`）+ `/api/动作块列表`（动作块原语）+ `句库/动作文件/*.json`。
- 学习页：`网页/站/学习.html` + `option-wheel.js`，词表同样取自 `/api/动作块列表`（分类=词），只有 2 个词（我 / 我 (1)）。

### 真实数据（本次要接的东西）
- `句库/词库/手语词库.json`：1419 词，字段 `id / word / raw / pinyin / categories / has3d / duration / start / end`；示例：`{"id":"00000115","word":"爱","has3d":true,"duration":2.12}`。
- `句库/手语动作/clips/sign_language_word_<id>.json`：1002 个（1209 文件含旧版），结构 `{name,duration,tracks:[{type:"quaternion",name:"Bip001_L_UpperArm.quaternion",times:[...],values:[...]}]}`，36 tracks/clip，时长中位数 2.8s。
- `句库/手语动作/清单.json`：`clips:1002`、`tracksPerClip:{36:1002}`、`missing` 1 条（自然）。

### 基线（命令 + 结果）
```
GET /api/动作块列表            → 200，2492 字节，块=[动作块/词]（词只有「我」）
GET /网页/动作编辑器.html      → 200
GET /网页/站/index.html        → 200
GET /网页/站/演示.html         → 200
GET /网页/站/学习.html         → 200
GET /句库/句子表.json          → 200（cards 6 / sentences 40，sentences[0].has_3d=false）
GET /句库/动作块/词/我.json    → 200
```
- 结论：界面能打开、服务正常；但**真实词库 clips 尚未接入任何界面**，即本次核心缺口。

### 现状判断（哪里是占位/假数据）
- 演示页「输入一句话」走 `句子表.json` + `动作文件`，句子 `has_3d:false`，实际播放多为占位/回退逻辑。
- 学习页轮盘词源是「动作块-词」，仅 2 个词，且不是真实手语 clip。
- 真实 1002 个 3D 手语 clip 未被任何页面引用（grep `手语动作/clips` 无命中）。

### 下一步
- 从 T1 开始（演示页输入词 → 播真实 clip），验收后再 T2/T3。

## 2026-12-12 00:02 · 第 1 轮 T1 ✅（独立验证通过）
- 子代理（deepseek-flash，因 1017 路由在本会话不可用）只改 网页/站/demo.js（+125/−3）。
- 我的独立验证（CDP，非子代理口述）：
  - window.__词库索引.size = 1614；get('爱') = {id:'00000115', has3d:true, duration:2.12}
  - 输入「爱」回车后：subtitle=爱，进度 1.2 / 2.1（56.6%）→ 1.5s 后 2.1 / 2.1（100%）
  - 截图证据：D:\NIGHT_ARTIFACTS\t1-love.png
- 结论：真实词库 → clips JSON → playClip 链路打通，T1 达标。
- 下一步：T2 自选词下拉接真实词库。

## 2026-12-12 00:10 · 第 2 轮 T2 ✅（独立验证通过）
- 子代理只改 网页/站/demo.js（+171/−12）：自选词改为真实词库（has3d 过滤、去重、按分类 optgroup、每组≤60、总≤300），并暴露 window.__词库列表/__词库分类。
- 我的独立验证：#自选词 option=301 / optgroup=13；index=1614；选中「爱」→ 字幕「爱」、进度 2.1 / 2.1、fill 100%。
- 证据截图：D:\NIGHT_ARTIFACTS\t2-verified.png
- 回退测试（子代理）：词库 404 时回退旧动作块列表（options=3），不白屏。
- 下一步：T3 40 句 → 词序列组合播放。

## 2026-12-12 00:16 · 第 3 轮 T3 ✅（独立验证通过）
- 子代理只改 网页/站/demo.js（+181）：新增 句子转序列 / 拼序列片段 / 试播句子序列，处理() 优先级 整词(T1) → 句子序列(T3) → 旧链路。
- 我的独立验证：输入「你好」→ 字幕「你好」、	ime=1.5 / 4.0（37.1%）→ 3.2s 后 4.0 / 4.0（100%）。
- 子代理补充数据：「老师好」4.72s、「今天天气很好」7.48s；谢谢 仍走 T1（整词优先未破坏）；「图书馆在哪里」跳过「在哪」只播「图书馆」4.80s。
- 证据截图：D:\NIGHT_ARTIFACTS\t3-verified.png
- 下一步：T4 学习页轮盘接真实词库。

## 2026-12-12 00:20 · 第 4 轮 T4 ✅（独立验证通过）
- 子代理新增 网页/站/learn-data.js + 重写 学习.html 内联轮盘段：真实词库 has3d 过滤去重、分类轮换取 60 词、clip 缓存、舞台.playClip。
- 我的独立验证：items=60、__learnIndex.size=1358、默认词「爱」；__learnSelect('爱') 后 #当前词=爱、#词提示=时长 2.1s、__stage._lastClip.name=sign_language_word_00000115。
- 证据截图：D:\NIGHT_ARTIFACTS\t4-verified.png
- 下一步：T5 容错 + T6 性能缓存验证。

## 2026-12-12 00:38 · 第 5 轮 T5 + T6 ✅（独立验证通过）
- 新增 网页/站/请求.js：safeFetchJson(url, 8000)、window.__nightErrors、?broken=1 / ?broken=parse 测试开关（默认关闭）。
- demo.js：严格 id 校验、词库格式异常回退、clip 404/坏 tracks 提示、连切序号、[T6] clipRequests/cacheHits。
- learn-data.js：接 safeFetchJson、索引跳过非法条目、词库单次加载、片段统计。
- 我的独立验证：
  - 正常：index=1613、#自选词 options=301、输入「爱」播放 1.8 / 2.1 ✅
  - 坏输入「不存在的词啊啊」：有提示、__nightErrors=0、body 正常 ✅
  - ?broken=1：演示页 options=3（回退动作块）、学习页 items=10 词「你好」（回退内置词），均不白屏 ✅
  - 学习页回归：items=60 / index=1358，切「八」后 _lastClip 同步变化 ✅
- 证据截图：D:\NIGHT_ARTIFACTS\（t56-verified.png、t5-t6.png、learn-regress.png）
- 下一步：普适性自检（还有明显不满意的地方吗）→ 收工写 NIGHT_REPORT。
