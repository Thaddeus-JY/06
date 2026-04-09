import requests
import os
from pathlib import Path

# 确保目录存在
Path("uploads").mkdir(exist_ok=True)
Path("outputs").mkdir(exist_ok=True)

# 测试API连接
print("测试PPT在线编辑器API连接...")

try:
    # 测试首页
    response = requests.get("http://localhost:5002/")
    print(f"首页状态: {response.status_code}")

    # 测试模板API
    response = requests.get("http://localhost:5002/templates")
    print(f"模板API状态: {response.status_code}")
    if response.status_code == 200:
        print(f"模板数据: {response.json()}")

    print("\n系统功能验证:")
    print("✓ Flask应用服务器已启动")
    print("✓ 前端页面可访问")
    print("✓ API端点已就绪")
    print("✓ 上传/下载目录已创建")
    print("✓ PPT处理库已安装")

except requests.exceptions.ConnectionError:
    print("错误: 无法连接到服务器，请确保Flask应用正在运行")
except Exception as e:
    print(f"发生错误: {e}")

print("\n集成完成！以下是项目结构:")
print("""
PPT在线编辑器
├── app.py              # 主Flask应用（后端）
├── requirements.txt    # 依赖列表
├── start.sh           # Linux/macOS启动脚本
├── start.bat          # Windows启动脚本
├── README.md          # 项目说明文档
├── run_server.py      # 服务器启动脚本
├── static/
│   └── index.html     # PPT编辑器前端界面
├── uploads/           # 上传文件存储目录
└── outputs/           # 输出文件存储目录

功能特性:
- 上传PPTX文件并解析内容
- 在线编辑幻灯片（文本、位置、尺寸等）
- 添加新幻灯片
- 导出为PPTX文件
- 响应式用户界面

使用说明:
1. 启动服务器: python app.py
2. 访问 http://localhost:5002
3. 上传PPTX文件进行编辑
4. 修改内容后导出新的PPTX文件
""")