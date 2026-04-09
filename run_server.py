from app import app
import threading
import time
import webbrowser

def open_browser():
    """在延迟后打开浏览器"""
    time.sleep(2)  # 等待服务器启动
    webbrowser.open('http://localhost:5002')

if __name__ == '__main__':
    # 在单独的线程中打开浏览器
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.start()

    # 启动Flask应用
    app.run(debug=False, host='localhost', port=5002)