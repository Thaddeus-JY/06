#!/usr/bin/env python3
"""
简单HTTP服务器，用于提供课件迭代优化界面
"""

import http.server
import socketserver
import os
from urllib.parse import urlparse, parse_qs

class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # 解析URL
        parsed_path = urlparse(self.path)
        path = parsed_path.path

        # 如果请求根路径或优化器页面，提供迭代优化界面
        if path == '/' or path == '/optimizer' or path == '/iteration':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()

            # 读取我们创建的迭代优化HTML文件
            try:
                with open('iteration_optimizer.html', 'r', encoding='utf-8') as f:
                    content = f.read()
                    self.wfile.write(content.encode('utf-8'))
            except FileNotFoundError:
                # 如果HTML文件不存在，提供一个简单的页面
                html_content = """
                <!DOCTYPE html>
                <html lang="zh-CN">
                <head>
                    <meta charset="UTF-8">
                    <title>课件迭代优化系统</title>
                    <style>
                        body { font-family: Arial, sans-serif; text-align: center; padding: 50px; background-color: #f0f8ff; }
                        .container { max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 20px rgba(0,0,0,0.1); }
                        h1 { color: #2c5aa0; }
                        .note { background-color: #fffacd; padding: 15px; border-radius: 5px; margin: 20px 0; }
                    </style>
                </head>
                <body>
                    <div class="container">
                        <h1>🔄 课件迭代优化系统</h1>
                        <div class="note">
                            <p><strong>注意：</strong>迭代优化HTML文件未找到，可能尚未生成。</p>
                            <p>此页面展示了迭代优化的概念，允许用户通过自然语言输入修改意见，系统理解意图后重新生成课件内容。</p>
                        </div>
                        <p>要使用完整的迭代优化功能，请确保已正确安装了所需的依赖库。</p>
                    </div>
                </body>
                </html>
                """
                self.wfile.write(html_content.encode('utf-8'))
        else:
            # 对于其他请求，使用默认行为
            super().do_GET()

    def end_headers(self):
        # 添加CORS头部以便AJAX请求
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        super().end_headers()


def run_server(port=8000):
    """启动HTTP服务器"""
    handler = CustomHTTPRequestHandler

    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"🚀 迭代优化服务器已在端口 {port} 上启动")
        print(f"🌐 访问地址: http://localhost:{port}")
        print(f"🔄 迭代优化功能可通过 http://localhost:{port}/optimizer 访问")
        print("ℹ️  按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n🛑 服务器已停止")


if __name__ == "__main__":
    import sys
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("使用默认端口 8000")

    run_server(port)