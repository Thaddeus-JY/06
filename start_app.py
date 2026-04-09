import os
import sys

# 设置环境变量
os.environ['USE_MOCK'] = 'True'

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(__file__))

# 导入并运行应用
try:
    from optimization_app import app
    if __name__ == "__main__":
        app.run(host='127.0.0.1', port=5007, debug=False)
except Exception as e:
    print(f"启动应用时出错: {e}")
    import traceback
    traceback.print_exc()