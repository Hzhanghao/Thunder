#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thunder 本地静态服务器：修正 Windows 上 .js/.mjs 被识别为 text/plain 的问题。

用法：
  python -I 工具/本地服务器.py 8765 "C:/Users/seabot/Desktop/Thunder"
"""
import argparse
import functools
import http.server
import json
import os


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".json": "application/json",
        ".glb": "model/gltf-binary",
        ".gltf": "model/gltf+json",
        ".vrm": "model/gltf-binary",
        ".fbx": "application/octet-stream",
        ".mp4": "video/mp4",
        ".webp": "image/webp",
        ".wasm": "application/wasm",
        ".svg": "image/svg+xml",
    }

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_POST(self):
        # 仅本地开发用：把浏览器里导出的 JSON 写到 工具/ 目录
        if not self.path.startswith("/__write/"):
            self.send_error(404)
            return
        from urllib.parse import unquote
        name = os.path.basename(unquote(self.path[len("/__write/"):]))
        if not name.endswith(".json") or not name:
            self.send_error(400)
            return
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length)
        target = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
        with open(target, "wb") as f:
            f.write(data)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(('{"ok":true,"path":%s}' % json.dumps(target, ensure_ascii=False)).encode("utf-8"))

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port", type=int, nargs="?", default=8765)
    ap.add_argument("directory", nargs="?", default=os.getcwd())
    args = ap.parse_args()
    handler = functools.partial(Handler, directory=args.directory)
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as httpd:
        print(f"http://localhost:{args.port}/  ->  {args.directory}")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
