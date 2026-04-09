#!/usr/bin/env python3
import http.server
import socketserver
import os
from urllib.parse import unquote
import json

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

    def do_POST(self):
        if self.path.startswith('/upload'):
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)

            # 获取文件名（这里简化处理）
            filename = self.path.split('/')[-1] if '/' in self.path else 'uploaded_file'
            if filename == 'upload':
                # 尝试从表单数据中获取文件名
                import cgi
                form = cgi.FieldStorage(
                    fp=self.rfile,
                    headers=self.headers,
                    environ={'REQUEST_METHOD': 'POST',
                             'CONTENT_TYPE': self.headers['Content-Type']}
                )

                if 'file' in form:
                    file_item = form['file']
                    if file_item.filename:
                        filename = file_item.filename
                        filepath = os.path.join(os.getcwd(), filename)
                        with open(filepath, 'wb') as f:
                            f.write(file_item.file.read())

                        self.send_response(200)
                        self.send_header('Content-type', 'application/json')
                        self.end_headers()
                        response = {'status': 'success', 'filename': filename}
                        self.wfile.write(json.dumps(response).encode())
                        return

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {'status': 'received', 'filename': filename}
            self.wfile.write(json.dumps(response).encode())
        else:
            super().do_GET()

def main():
    port = 8081  # 使用一个较新的端口以避免冲突
    print(f"启动服务器在端口 {port}...")

    with socketserver.TCPServer(("", port), CustomHTTPRequestHandler) as httpd:
        print(f"服务器已启动，访问地址: http://localhost:{port}")
        print("按 Ctrl+C 停止服务器")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n服务器已停止")

if __name__ == "__main__":
    main()