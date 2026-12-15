# 惊蛰 · 服务器部署说明（给部署 AI 的指令文档）

> 使用方法：把本文件整段发给你的 AI，并告诉它「按这份文档部署」，它就能自己读完执行。
> 文档只描述事实和约束，不要改动本项目的目录结构。

---

## 0. 给 AI 的任务说明（可直接复制）

```
你要把「惊蛰」这个项目部署到一台服务器上，供校内展示使用。

请先完整阅读本文件，然后：
1. 检查服务器环境（Python 3.8+ / 磁盘 / 端口）
2. 按第 4 节的目录清单上传或克隆项目
3. 按第 5 节启动服务，并配置开机自启
4. 按第 7 节逐条验收，全部通过才算完成
5. 把最终访问地址、启动命令、注意事项写进一份 README 交给我

硬性约束（违反任何一条都算失败）：
- 不得改变仓库目录结构（页面里全是相对路径 ../js、../第三方、../../句库）
- 不得把 素材/数字人/ 与 素材/手部模型/ 上传到公网仓库或公开可访问的地址
- 不得用 Node / 打包工具重构本项目，它没有构建步骤，是纯静态 + Python 内置服务
- 不得改动 网页/站/、网页/js/、句库/ 下的任何文件内容
- 端口默认 8000，如被占用可换，但必须同步告诉我
```

---

## 1. 项目是什么

**纯静态网站 + 一个 Python 本地服务脚本**，没有构建步骤、没有 npm、没有数据库。

```
浏览器 ──HTTP──> 启动服务.py（Python 标准库 http.server 子类，端口 8000）
                        │
                        ├─ 静态文件：网页/ 句库/ 素材/
                        └─ JSON 接口：/api/*（写文件用，编辑器保存动作用）
```

页面通过浏览器原生 ES Module 加载：

```
网页/站/*.html
  ├─ import THREE      → 网页/第三方/three/
  ├─ import Stage      → 网页/js/三维舞台.js
  └─ fetch 数据        → 句库/词库/*.json、句库/手语动作/clips/*.json
```

**关键点**：这些相对路径写死在代码里，所以**必须保持目录结构不变**。

---

## 2. 服务器环境要求

| 项目 | 要求 | 说明 |
|---|---|---|
| Python | 3.8 及以上 | 只用标准库，不需要 pip 装任何包 |
| 磁盘 | ≥ 800 MB | 项目 125MB（clips）+ 素材 348MB |
| 内存 | ≥ 1 GB | 浏览器端渲染 3D，服务器只发文件 |
| 端口 | 8000（默认） | 可改，改完告诉我 |
| Node | 不需要 | 项目无构建步骤 |
| 数据库 | 不需要 | 数据都是 JSON 文件 |

测试服务器能否跑：

```bash
python3 -V                                 # 3.8+
ls 启动服务.py                              # 存在
ss -lnt | grep 8000 || true                # 端口是否被占
df -h .                                    # 空间够不够
```

---

## 3. 必须知道的三个约束

### 3.1 目录结构不能动

页面里写死了这些相对路径：

```
网页/站/演示.html         → ../js/三维舞台.js
网页/站/学习.html         → ../js/简单词手语.js
网页/站/*.js              → ../第三方/three/three.module.js
网页/js/简单词手语.js      → ../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx
网页/站/demo.js           → ../../句库/词库/手语词库.json
```

**必须**保持 `网页/`、`句库/`、`素材/` 三个目录在同一层级（仓库根目录）。

### 3.2 必须用 HTTP 访问，不能 file://

直接用 `file://` 打开 HTML，浏览器会因模块加载的安全策略报错：

```
Access to script at 'file:///.../home.js' from origin 'null' has been blocked
```

必须通过 `http://服务器地址:8000/...` 访问。

### 3.3 素材不进仓库

`.gitignore` 里排除了：

```
素材/数字人/
素材/手部模型/
```

原因：模型体积大（348MB）且版权受限（仅限校内展示）。

所以从 Git 拉下来的项目**不含模型**，必须单独上传这两个目录（问项目负责人要，或从原机器拷贝）。

---

### 3.4 内部是怎么连起来的（谁调用谁）

整个项目只有三层，**层与层之间全靠相对路径连接**，没有构建、没有配置中心、没有环境变量。

```
第一层：浏览器里的页面
  网页/站/index.html   首页
  网页/站/演示.html   手语翻译
  网页/站/学习.html   手语学习

第二层：页面 import 的 JS
  index.html → ./home.js → ./lightning.js / ./tech-text.js / ./reveal.js / ../js/配置.js
  演示.html  → ./demo.js → ../js/三维舞台.js / ../js/词库分词.js / ../js/单字绑定.js
                        → ./骨架适配.js / ./表情.js / ./头发风场.js
  学习.html  → ../js/简单词手语.js → ../js/三维舞台.js
                        → ./option-wheel.js / ./骨架适配.js / ./表情.js / ./头发风场.js

第三层：JS fetch 的数据（相对"页面所在地址"解析）
  ../../句库/词库/手语词库.json      → 1419 词
  ../../句库/词库/简单词.json        → 58 词
  ../../句库/句子表.json             → 40 句
  ../../句库/基础姿势.json           → 初始抱手姿势
  ../../句库/手语动作/clips/*.json   → 1002 段动作
  ../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx  → 三维人物（100MB+）
  ../第三方/three/three.module.js    → three.js 本体
```

**一次完整请求的过程**（以「在翻译页输入一句话」为例）：

```
1. 浏览器 GET /网页/站/演示.html
2. 浏览器按 importmap 去 GET /网页/第三方/three/three.module.js（必须 200 + JS MIME）
3. 浏览器 GET /网页/站/demo.js → 再 GET 它 import 的 ../js/三维舞台.js 等
4. 三维舞台加载 ../素材/数字人/...fbx（此处最容易 404，因为素材不在 Git 里）
5. demo.js fetch ../句库/词库/手语词库.json（相对文档地址 → 解析成 /句库/词库/…）
6. 用户回车 → demo.js 分词 → fetch ../../句库/手语动作/clips/sign_language_word_XXXXXXXX.json
7. 舞台播放 → 页面渲染
```

**结论：以下三组目录必须在同一层级，且名字一模一样**

```
网页/          句库/          素材/
   └─ 站/        └─ 词库/       └─ 数字人/
   └─ js/        └─ 手语动作/
   └─ 第三方/
```

少一个、改个名、挪一层，页面就会白屏或 404，这是部署时最常见的失败原因。

### 3.5 一键自检（换机器后先跑这个）

仓库根目录有 `检查资源.py`，它会把上面所有依赖逐个核实一遍：

```bash
cd /opt/jingzhe
python3 检查资源.py

# 全部就绪会输出：
#   ✅ 资源齐备，可以启动：python3 启动服务.py 8000
# 缺东西会逐条列出（比如「素材/数字人/ → 从原机器拷贝」）并返回退出码 1
```

它检查 8 类：服务脚本、网页站、依赖模块、three.js、句库数据、素材模型、相对路径连通性、结论。
**部署完先跑它，比直接打开浏览器省时间。**

## 4. 要上传/部署的目录（完整清单）

```
仓库根目录/
├─ 启动服务.py               ← 服务入口（必需）
├─ 启动网站.bat              ← Windows 用，Linux 可忽略
├─ 交付说明-网站.md           ← 项目说明
├─ 检查资源.py               ← 部署后自检脚本（先跑它）
├─ 部署说明-给部署AI.md       ← 本文件
├─ 网页/                     ← 必需
│  ├─ 站/                    ← 主站（index/演示/学习 三页 + 全部 js/css/assets）
│  ├─ js/                    ← 三维舞台 / 词库分词 / 匹配句子 / 单字绑定 / 配置 / 简单词手语
│  └─ 第三方/                ← three.js + addons + three-vrm（必需，别漏）
├─ 句库/                     ← 必需
│  ├─ 词库/手语词库.json       ← 1419 词
│  ├─ 词库/简单词.json         ← 58 词
│  ├─ 基础姿势.json
│  ├─ 句子表.json
│  └─ 手语动作/clips/         ← 1209 个 json（约 124MB）
└─ 素材/                     ← 必需，但不来自 Git
   └─ 数字人/冰之女皇/Model/Anastasya_Model.fbx   ← 三维人物模型
```

两种上传方式：

```bash
# 方式 A：服务器能访问 GitHub
git clone <仓库地址> thunder && cd thunder
# 然后单独上传 素材/ 目录（scp / rsync / 网盘）

# 方式 B：服务器不能联外网
# 在本机打包后 scp 上传
tar -czf thunder.tar.gz 网页 句库 素材 启动服务.py 交付说明-网站.md
scp thunder.tar.gz user@server:/opt/
ssh user@server 'cd /opt && tar -xzf thunder.tar.gz && mv thunder jingzhe'
```

---

## 5. 启动服务

### 5.1 前台启动（先验证能跑）

```bash
cd /opt/jingzhe
python3 启动服务.py 8000
```

看到类似输出即成功：

```
Serving at http://0.0.0.0:8000
```

浏览器打开验证：

```
http://服务器IP:8000/网页/站/index.html
```

### 5.2 后台常驻（systemd，推荐）

```bash
sudo tee /etc/systemd/system/jingzhe.service > /dev/null <<'EOF'
[Unit]
Description=Jingzhe sign language site
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/jingzhe
ExecStart=/usr/bin/python3 /opt/jingzhe/启动服务.py 8000
Restart=on-failure
RestartSec=3
User=www-data

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now jingzhe
sudo systemctl status jingzhe
```

> 注意：`User=www-data` 需要对 `/opt/jingzhe/句库` 有写权限（编辑器要保存动作）。
> 如果不需要写功能，可以不改权限，读取即可。

### 5.3 nginx 反向代理（可选，想要 80 端口/域名时）

```nginx
server {
    listen 80;
    server_name jingzhe.seu.internal;

    client_max_body_size 200m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 300s;
    }
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
```

### 5.4 防火墙

```bash
# 直接访问 8000
sudo ufw allow 8000/tcp

# 或者只开 80（走 nginx）
sudo ufw allow 80/tcp
```

---

## 6. 服务端接口一览（页面会用到，不需要你开发）

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/模型列表` | 扫描 `素材/数字人/` 下模型，返回列表 |
| GET | `/api/动作块列表` | 列出 `句库/动作块/` 下的动作块 |
| POST | `/api/保存动作` | 保存单段动作为 `句库/动作文件/xxx.json` |
| POST | `/api/保存动作块` | 保存动作块 |
| POST | `/api/保存基础姿势` | 保存 `句库/基础姿势.json` |
| POST | `/api/撤销基础姿势` | 用备份 `句库/基础姿势-v1.json` 还原 |
| POST | `/api/保存句子动作表` | 保存 `句库/句子动作表.json` |

这些是「动作编辑器」用的写接口，**没有鉴权**，所以：

```
只允许校内访问，不要暴露到公网
```

---

## 7. 验收清单（逐条打勾）

```bash
# ① 服务在跑
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/网页/站/index.html
# 期望：200

# ② MIME 正确（关键！错了页面全白）
curl -sI http://127.0.0.1:8000/网页/站/home.js | grep -i content-type
# 期望：text/javascript

curl -sI http://127.0.0.1:8000/句库/词库/手语词库.json | grep -i content-type
# 期望：application/json

# ③ 数据文件可访问
curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/句库/词库/手语词库.json"        # 200
curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/句库/手语动作/clips/sign_language_word_00000017.json"  # 200

# ④ 模型文件可访问
curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8000/%E7%B4%A0%E6%9D%90/%E6%95%B0%E5%AD%97%E4%BA%BA/%E5%86%B0%E4%B9%8B%E5%A5%B3%E7%9A%87/Model/Anastasya_Model.fbx"
# 期望：200（中文路径必须 URL 编码）
```

浏览器人工验收（4 条）：

```
□ 开屏：闪电 + 「惊蛰」字样 → 按回车进入首页
□ 首页：两张入口卡、关于、数据区（1419/1002/40/100%）、页脚
□ 手语翻译页：输入「你好」回车 → 数字人加载 + 手语动作播放
□ 手语学习页：左侧轮盘切换词 → 右侧数字人比对应手语
```

---

## 8. 常见故障排查

| 现象 | 原因 | 解决 |
|---|---|---|
| 页面全白，控制台 `Failed to load module script: MIME type` | 静态服务器把 .js 当 text/plain | 必须用 `启动服务.py`，不要用 `python -m http.server`（那会丢 MIME 修复） |
| 3D 人物不出现，控制台 404 且地址含 `%E7%B4%A0%E6%9D%90` | `素材/数字人/` 没上传 | 补传该目录 |
| 所有请求 404 | 服务工作目录不是仓库根 | `cd` 到含 `启动服务.py` 的目录再启动 |
| 端口被占 | 已有进程 | `ss -lntp \| grep 8000` 找到并 kill，或换端口 |
| 中文路径 404 | 未编码 | 浏览器会自动编码；curl 测试时手动编码 |
| 页面能开但 3D 卡顿 | 服务器带宽/客户端性能 | 模型 100MB+，校内首次加载慢属正常；建议内网千兆 |
| 保存动作返回 500 | 目录只读 | 给 `句库/动作文件`、`句库/动作块` 写权限 |

---

## 9. 交付时要回给我的信息

```
1. 访问地址（IP:端口 或 域名）
2. 启动方式（systemd 服务名 / 手动命令）
3. 实际部署路径（例如 /opt/jingzhe）
4. 素材目录是否已就位（是/否）
5. 第 7 节验收清单的执行结果（逐条）
6. 任何你改动过的地方（端口、路径、权限…）
```

---

## 10. 边界说明（请写进交付文档）

```
· 本项目为校内展示用途，三维模型版权受限，不得公开部署到互联网
· /api/* 写接口无鉴权，只能跑在内网
· 服务器是临时租用的，活动结束后可能下线 —— 因此：
  * 不要把它作为海报二维码的唯一指向
  * 海报二维码建议指向长期地址（如 GitHub Pages 展示页），或现场使用内网 IP
· 若服务器要迁移，整个目录可以整体打包搬走，无需重新构建
```

