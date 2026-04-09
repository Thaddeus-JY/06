#!/usr/bin/env python3
"""
在8081端口上启动一个简单的HTTP服务器
"""

import http.server
import socketserver
import sys
import os

def start_server(port=8081):
    """
    在指定端口上启动HTTP服务器
    """
    # 设置工作目录
    os.chdir('/mnt/c/Python/fwwbrag')

    # 创建请求处理程序
    Handler = http.server.SimpleHTTPRequestHandler

    # 启动服务器
    with socketserver.TCPServer(("", port), Handler) as httpd:
        print(f"服务器正在端口 {port} 上运行...")
        print(f"访问地址: http://localhost:{port}")
        print("按 Ctrl+C 停止服务器")

        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n服务器已停止.")
            sys.exit(0)

if __name__ == "__main__":
    port = 8081
    print(f"正在启动服务器，监听端口 {port} ...")
    start_server(port)