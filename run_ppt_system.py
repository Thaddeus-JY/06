#!/usr/bin/env python3
"""
启动PPT管理系统服务器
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
    port = 5008  # 使用原始端口5008
    print(f"启动PPT管理系统服务器在端口 {port}...")

    with socketserver.TCPServer(("", port), CustomHTTPRequestHandler) as httpd:
        print(f"PPT管理系统已启动，访问地址: http://localhost:{port}/ppt_manager_system.html")
        print("按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n服务器已停止")

if __name__ == "__main__":
    main()