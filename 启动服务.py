# -*- coding: utf-8 -*-
"""
本地开发服务器（必须用这个，不要用 python -m http.server）

原因：Windows 上 Python 的 mimetypes 会读注册表，经常把 .js 认成 text/plain，
浏览器就会拒绝加载 ES 模块（报 "Failed to load module script ... MIME type"）。
这里把 .js / .vrm / .glb / .fbx 的 MIME 类型写死。

另外提供两个小接口：
  GET  /api/模型列表   扫描 素材/数字人/ 下的所有模型，给页面做"换人模"下拉框
  POST /api/保存动作   把编辑器摆好的手语动作写成 句库/动作文件/xxx.json

用法：
  python 启动服务.py            # 默认 8000
  python 启动服务.py 8080
  然后浏览器打开 http://localhost:8000/网页/
"""
import http.server
import json
import os
import re
import shutil
import socketserver
import sys
import urllib.parse

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(ROOT, "素材", "数字人")
CLIP_DIR = os.path.join(ROOT, "句库", "动作文件")
BLOCK_DIR = os.path.join(ROOT, "句库", "动作块")
BASE_POSE = os.path.join(ROOT, "句库", "基础姿势.json")
BASE_POSE_BAK = os.path.join(ROOT, "句库", "基础姿势-v1.json")
MODEL_EXT = (".vrm", ".glb", ".fbx")
SAFE_NAME = re.compile(r"[^\w\u4e00-\u9fff\-]+")


def scan_models():
    """扫描 素材/数字人/ 下所有模型，返回给页面用的列表"""
    items = []
    if not os.path.isdir(MODEL_DIR):
        return {"模型": [], "目录": MODEL_DIR}
    for dirpath, _dirnames, files in os.walk(MODEL_DIR):
        for name in files:
            if not name.lower().endswith(MODEL_EXT):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            folder = os.path.basename(dirpath)
            if folder.lower() in ("model", "models"):
                folder = os.path.basename(os.path.dirname(dirpath))
            stem = os.path.splitext(name)[0]
            same_folder = [f for f in files if f.lower().endswith(MODEL_EXT)]
            label = folder if len(same_folder) == 1 and folder else f"{folder} · {stem}"
            items.append({
                "名称": label,
                "路径": rel,
                "类型": os.path.splitext(name)[1].lower().lstrip("."),
                "大小MB": round(os.path.getsize(full) / 1024 / 1024, 1),
                "修改时间": int(os.path.getmtime(full)),
            })
    items.sort(key=lambda x: -x["修改时间"])
    return {"模型": items, "目录": MODEL_DIR}


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".srt": "text/plain; charset=utf-8",
        ".vtt": "text/vtt; charset=utf-8",
        ".vrm": "model/gltf-binary",
        ".glb": "model/gltf-binary",
        ".fbx": "application/octet-stream",
        ".wasm": "application/wasm",
        ".mp4": "video/mp4",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    # ---------- 工具 ----------
    def _clean_path(self):
        raw = self.path.split("?")[0]
        try:
            raw = urllib.parse.unquote(raw)
        except Exception:
            pass
        try:
            raw = raw.encode("latin-1").decode("utf-8")
        except Exception:
            pass
        return raw
    def _json(self, payload, code=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ---------- 路由 ----------
    def do_GET(self):
        path = self._clean_path()
        if path in ("/api/动作块列表", "/api/block-list"):
            try:
                items = []
                if os.path.isdir(BLOCK_DIR):
                    for dirpath, _dirs, files in os.walk(BLOCK_DIR):
                        for name in sorted(files):
                            if not name.lower().endswith(".json"):
                                continue
                            full = os.path.join(dirpath, name)
                            items.append({
                                "名称": os.path.splitext(name)[0],
                                "路径": os.path.relpath(full, ROOT).replace("\\", "/"),
                                "分类": os.path.basename(dirpath),
                                "大小": os.path.getsize(full),
                            })
                self._json({"块": items, "目录": BLOCK_DIR})
            except Exception as e:
                self._json({"块": [], "错误": str(e)}, 500)
            return
        if path in ("/api/模型列表", "/api/model-list"):
            try:
                self._json(scan_models())
            except Exception as e:
                self._json({"模型": [], "错误": str(e)}, 500)
            return
        return super().do_GET()

    def do_POST(self):
        path = self._clean_path()
        if path in ("/api/保存句子动作表", "/api/save-sentence-map"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                data = payload.get("数据")
                if not isinstance(data, dict):
                    self._json({"成功": False, "错误": "数据格式不对"}, 400)
                    return
                out = os.path.join(ROOT, "句库", "句子动作表.json")
                with open(out, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self._json({"成功": True, "文件": "句库/句子动作表.json"})
            except Exception as e:
                self._json({"成功": False, "错误": str(e)}, 500)
            return
        if path in ("/api/撤销基础姿势", "/api/undo-base-pose"):
            try:
                if not os.path.exists(BASE_POSE_BAK):
                    self._json({"成功": False, "错误": "还没有上一次的备份（只存过一次）"}, 400)
                    return
                shutil.copy2(BASE_POSE_BAK, BASE_POSE)
                self._json({"成功": True, "说明": "已用 v1 覆盖当前姿势"})
            except Exception as e:
                self._json({"成功": False, "错误": str(e)}, 500)
            return
        if path in ("/api/保存基础姿势", "/api/save-base-pose"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                data = payload.get("数据")
                if not isinstance(data, dict):
                    self._json({"成功": False, "错误": "数据格式不对"}, 400)
                    return
                if os.path.exists(BASE_POSE):
                    try:
                        shutil.copy2(BASE_POSE, BASE_POSE_BAK)
                    except Exception:
                        pass
                with open(BASE_POSE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self._json({"成功": True, "文件": os.path.relpath(BASE_POSE, ROOT).replace("\\", "/")})
            except Exception as e:
                self._json({"成功": False, "错误": str(e)}, 500)
            return
        if path in ("/api/保存动作块", "/api/save-block"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                name = SAFE_NAME.sub("-", str(payload.get("名称") or "")).strip("-") or "未命名块"
                分类 = SAFE_NAME.sub("-", str(payload.get("分类") or "动作")).strip("-") or "动作"
                data = payload.get("数据")
                if not isinstance(data, dict):
                    self._json({"成功": False, "错误": "数据格式不对"}, 400)
                    return
                目录 = os.path.join(BLOCK_DIR, 分类)
                os.makedirs(目录, exist_ok=True)
                out = os.path.join(目录, name + ".json")
                with open(out, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self._json({"成功": True, "文件": os.path.relpath(out, ROOT).replace("\\", "/")})
            except Exception as e:
                self._json({"成功": False, "错误": str(e)}, 500)
            return
        if path in ("/api/保存动作", "/api/save-clip"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length).decode("utf-8")
                payload = json.loads(raw)
                name = SAFE_NAME.sub("-", str(payload.get("名称") or "")).strip("-") or "未命名"
                data = payload.get("数据")
                if not isinstance(data, dict):
                    self._json({"成功": False, "错误": "数据格式不对"}, 400)
                    return
                os.makedirs(CLIP_DIR, exist_ok=True)
                out = os.path.join(CLIP_DIR, name + ".json")
                with open(out, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self._json({"成功": True, "文件": os.path.relpath(out, ROOT).replace("\\", "/")})
            except Exception as e:
                self._json({"成功": False, "错误": str(e)}, 500)
            return
        self._json({"成功": False, "错误": "没有这个接口"}, 404)

    def end_headers(self):
        # 本地开发不要缓存，改完代码刷新就生效
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        # 只打印 4xx/5xx，正常请求不刷屏
        status = args[1] if len(args) > 1 else ""
        if str(status).startswith(("4", "5")):
            super().log_message(fmt, *args)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Server(("127.0.0.1", PORT), Handler) as httpd:
        print(f"服务已启动: http://localhost:{PORT}/网页/")
        print(f"数字人模型目录: {MODEL_DIR}")
        print("按 Ctrl+C 停止")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止")
