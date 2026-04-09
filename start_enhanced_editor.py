import os
import sys

# 设置环境变量
os.environ['USE_MOCK'] = 'True'

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(__file__))

# 导入并运行增强版编辑器应用
try:
    from enhanced_editor import app
    if __name__ == "__main__":
        app.run(host='127.0.0.1', port=5008, debug=False)
except Exception as e:
    print(f"启动增强版编辑器时出错: {e}")
    import traceback
    traceback.print_exc()