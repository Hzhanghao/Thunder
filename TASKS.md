# TASKS · 手语数据接入界面（夜间 2 小时托管）

> 目标：让「真实手语数据文件」驱动界面显示/播放/编辑，不是用视频冒充。
> 数据链路（已查证）：`句库/词库/手语词库.json`（1419 词，含 id/has3d/duration）
> → `句库/手语动作/clips/sign_language_word_<id>.json`（1002 个 3D 烘焙片段，36 条 track）
> → `网页/js/三维舞台.js` 的 `playClip(clip)`（clip 结构 `{name,duration,tracks:[{type:'quaternion',name,times,values}]}`）
> 现状：演示页/学习页走的是 `句子表.json`（40 句，`has_3d:false`）与 `动作块`（手指/手臂原语），**没有接真实词库 clips**。

## T1 ✅（2026-12-12 00:02 完成，已验证）演示页：输入词 → 播真实 3D 手语片段
- 做法：读取 `句库/词库/手语词库.json`；输入文本命中 `word`（或 `raw`/`pinyin`）后，取 `id` 拼 `../../句库/手语动作/clips/sign_language_word_<id>.json`，`fetch` 后 `舞台.playClip(clip)`。
- 验收：在演示页输入「爱」→ 控制台/界面显示 clip 名 `sign_language_word_00000115`、时长 2.12s；模型确实做出动作（截图 `NIGHT_ARTIFACTS/t1-love.png`）；播放进度条走到 2.1/2.1。

## T2 ✅（2026-12-12 00:10 完成，已验证）自选词下拉接真实词库
- 做法：`#自选词` 改为从 `手语词库.json` 里 `has3d:true` 的词生成（按 categories 分组，最多 N 个），选中即播对应 clip。
- 验收：下拉里出现真实词（如 爱/安全/八…），选「爱」能播；空库时回退提示。

## T3 ✅（2026-12-12 00:16 完成，已验证）40 句 → 词序列组合播放
- 做法：`句子表.json` 的 `keywords` 逐词查词库 → 依次加载 clips → 拼成一个多轨 clip（每段带 offset）→ `playClip`。
- 验收：输入「你好」按 keywords 顺序播放，总时长 = 各词时长之和 ±0.1s。

## T4 ✅（2026-12-12 00:20 完成，已验证）学习页轮盘接真实词库
- 做法：轮盘 items 改为词库真实词（按分类取样），选中即播 clip；播放状态/标题同步。
- 验收：轮盘项都是真实词；切换「爱」→ 3D 播放；无 3D 的词给出提示。

## T5 ✅（2026-12-12 00:34 完成，已验证）容错与边界
- 做法：词库文件缺失 / 词无 has3d / clip 404 / JSON 损坏 / 大文件 20 个连续播放。
- 验收：每种情况都有 toast 提示、页面不白屏、控制台无未捕获异常。

## T6 ✅（2026-12-12 00:34 完成，已验证）索引与性能
- 做法：词库 1419 条只在启动时解析一次并缓存（Map: word→{id,has3d,duration}）；clip 加载加内存缓存，切换不重复请求。
- 验收：连续切 10 个词，网络面板无重复 clip 请求；切词响应 < 300ms（本机）。

## 假设 / 待验证
- 假设 1：`手语词库.json` 的 `id` 去掉前导 0 后与 clips 文件名一致（文件名保留 8 位，如 `00000115`）。待 T1 验证。
- 假设 2：clips 的 track 骨骼名（`Bip001_*.quaternion`）与当前模型（昔涟 PMX / 冰之女皇 FBX）匹配，`playClip` 已做骨骼名归一化。待 T1 用真实播放截图验证。
- 假设 3：`句子表.json` 的 `has_3d:false` 表示句子级 3D 未烘焙，只能按 keywords 拼词播放（T3）。

## 完成记录
- T1 ✅ 2026-12-12 00:02：window.__词库索引.size=1614，输入「爱」→ [T1] clip sign_language_word_00000115 2.12，进度 0→2.1/2.1(100%)；证据 D:\NIGHT_ARTIFACTS\t1-love.png；只改 网页/站/demo.js（+125/−3）。

- T2 ✅ 00:10：#自选词 options=301 / optgroup=13；选中「爱」→ 字幕「爱」+ 进度 2.1/2.1(100%)；证据 D:\NIGHT_ARTIFACTS\t2-verified.png；只改 网页/站/demo.js（+171/−12）。

- T3 ✅ 00:16：[T3] words=你,好 duration=4.00；「你好」进度 0→4.0/4.0(100%)；无 3D 词自动跳过；证据 D:\NIGHT_ARTIFACTS\t3-verified.png；网页/站/demo.js +181 行。

- T4 ✅ 00:20：轮盘 items=60（真实词，分类轮换）、__learnIndex.size=1358；切「爱」→ 当前词「爱」、提示「时长 2.1s」、[T4] clip sign_language_word_00000115 2.12；新增 网页/站/learn-data.js + 改 学习.html 内联脚本；证据 D:\NIGHT_ARTIFACTS\t4-verified.png。

- T5 ✅ 00:34：新增 网页/站/请求.js（safeFetchJson 8s 超时 + window.__nightErrors + ?broken=1/parse 测试开关默认关闭）；demo.js/learn-data.js 接统一入口，缺 id/非法 id/has3d:false 跳过、clip 404/坏 JSON 提示「暂无 3D 动作」、连切序号丢弃旧结果。演示页「不存在的词啊啊」toast 提示且 errors=0；坏 JSON clip「在」提示「暂无 3D 动作」；学习页 clip 404/坏 tracks → hint「暂无 3D 动作」后仍可正常选「北」；20 连续播放 errors=0；证据 D:\NIGHT_ARTIFACTS\verify-t5-t6\。
- T6 ✅ 00:34：clip 内存缓存命中（爱二次输入 requests=1/cacheHits=1，performance.getEntriesByName=1，network 仅 1 次）；词库两页各只请求 1 次，__词库索引.size=1613、__learnIndex.size=1358；demo.js 每次播放输出 [T6] clipRequests=1 cacheHits=1；证据 D:\NIGHT_ARTIFACTS\t5-t6.png。


- T5/T6 ✅ 00:36：新增 网页/站/请求.js（safeFetchJson 8s 超时、window.__nightErrors、?broken=1 开关默认关）；demo.js/learn-data.js 加严格 id 校验、坏 tracks/404 处理、连切序号保护、[T6] clipRequests/cacheHits 统计。验证：重复播「爱」clip 请求 1 次；「不存在的词啊啊」提示且 errors=0 不白屏；?broken=1 演示页回退 options=3、学习页回退 items=10/词「你好」。

