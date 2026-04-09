#!/usr/bin/env python3
"""
Task3 API 服务启动脚本
运行在端口5003，为其他服务提供API接口
"""

from optimization_app import app
import os

if __name__ == '__main__':
    # 从环境变量获取端口，如果没有则默认使用5003
    port = int(os.getenv('TASK3_PORT', 5003))
    host = os.getenv('TASK3_HOST', '0.0.0.0')
    
    print(f"启动Task3 API服务...")
    print(f"地址: http://{host}:{port}")
    print(f"API端点: /api/generate")
    print("按 Ctrl+C 停止服务")
    
    app.run(debug=False, host=host, port=port)