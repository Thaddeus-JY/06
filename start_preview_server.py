import webbrowser
import os
import socket
from http.server import HTTPServer, SimpleHTTPRequestHandler
import threading
import time

def find_free_port():
    """查找可用端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        s.listen(1)
        port = s.getsockname()[1]
    return port

def start_server(port):
    """启动HTTP服务器"""
    server_address = ('', port)
    httpd = HTTPServer(server_address, SimpleHTTPRequestHandler)
    print(f"服务器启动在端口 {port}")
    httpd.serve_forever()

def main():
    # 查找可用端口
    port = find_free_port()
    print(f"找到可用端口: {port}")

    # 在新线程中启动服务器
    server_thread = threading.Thread(target=start_server, args=(port,))
    server_thread.daemon = True
    server_thread.start()

    # 等待服务器启动
    time.sleep(1)

    # 打开浏览器
    webbrowser.open(f'http://localhost:{port}/file_preview_editor.html')

    print(f"服务器已在 http://localhost:{port} 启动")
    print(f"文件预览编辑器可在 http://localhost:{port}/file_preview_editor.html 访问")
    print("按 Ctrl+C 停止服务器")

    try:
        # 保持主线程运行
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n服务器已停止")

if __name__ == "__main__":
    main()