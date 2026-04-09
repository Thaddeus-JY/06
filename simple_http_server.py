#!/usr/bin/env python3
"""
简单的HTTP服务器，用于提供文件预览和编辑功能
"""

import http.server
import socketserver
import os
from urllib.parse import unquote

class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # 解码URL路径
        path = unquote(path)
        return super().translate_path(path)

    def end_headers(self):
        # 添加CORS头部
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        super().end_headers()

def main():
    port = 8080  # 尝试另一个端口
    print(f"启动服务器在端口 {port}...")

    with socketserver.TCPServer(("", port), CustomHTTPRequestHandler) as httpd:
        print(f"服务器已启动，访问地址: http://localhost:{port}")
        print(f"文件预览编辑器: http://localhost:{port}/file_preview_editor.html")
        print("按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n服务器已停止")

if __name__ == "__main__":
    main()