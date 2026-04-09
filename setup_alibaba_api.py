#!/usr/bin/env python3
"""
阿里云通义千问API配置脚本
用于帮助用户快速配置阿里云API密钥
"""

import os
import sys
from pathlib import Path

def check_and_setup_alibaba_api():
    """检查并设置阿里云API配置"""
    env_file = Path(".env")
    
    print("=== 阿里云通义千问API配置工具 ===\n")
    
    if env_file.exists():
        print(f"✓ 检测到现有的 .env 文件")
        
        # 读取现有配置
        with open(env_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if 'ALIBABA_API_KEY' in content:
            print("✓ 检测到阿里云API密钥配置")
            
            # 检查API密钥是否已设置
            lines = content.split('\n')
            api_key_set = False
            for line in lines:
                if line.startswith('ALIBABA_API_KEY=') and not line.endswith('your_alibaba_api_key_here'):
                    api_key_set = True
                    break
            
            if api_key_set:
                print("✓ API密钥已正确配置")
            else:
                print("⚠ API密钥尚未设置，请按照下面的说明进行配置")
                setup_api_key(env_file)
        else:
            print("⚠ 未检测到阿里云API密钥配置，正在添加...")
            add_alibaba_config(env_file)
    else:
        print("未找到 .env 文件，正在创建...")
        create_env_file(env_file)

def create_env_file(env_file):
    """创建新的环境配置文件"""
    alibaba_config = """# 阿里云通义千问API配置
# 请替换为您的实际API密钥
ALIBABA_API_KEY=your_alibaba_api_key_here
QWEN_API_KEY=your_qwen_api_key_here

# API配置
QWEN_BASE_URL=https://dashscope.aliyuncs.com/api/v1
QWEN_MODEL=qwen-max

# 其他配置
USE_MOCK=False
TASK3_API_URL=http://localhost:5003/api/generate
"""
    
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(alibaba_config)
    
    print(f"✓ 已创建 .env 文件")
    setup_api_key(env_file)

def add_alibaba_config(env_file):
    """向现有文件添加阿里云配置"""
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    alibaba_config = """
# 阿里云通义千问API配置
# 请替换为您的实际API密钥
ALIBABA_API_KEY=your_alibaba_api_key_here
QWEN_API_KEY=your_qwen_api_key_here

# API配置
QWEN_BASE_URL=https://dashscope.aliyuncs.com/api/v1
QWEN_MODEL=qwen-max
"""
    
    with open(env_file, 'a', encoding='utf-8') as f:
        f.write(alibaba_config)
    
    print("✓ 已添加阿里云API配置")
    setup_api_key(env_file)

def setup_api_key(env_file):
    """设置API密钥"""
    print("\n如何获取阿里云API密钥:")
    print("1. 登录阿里云控制台 (https://home.console.aliyun.com/)")
    print("2. 访问通义千问服务 (https://www.aliyun.com/product/dashscope)")
    print("3. 在控制台中获取您的API密钥")
    print("4. 将API密钥粘贴到下方")
    
    api_key = input("\n请输入您的阿里云API密钥: ").strip()
    
    if not api_key:
        print("❌ 未输入API密钥，配置中止")
        return False
    
    # 读取并更新配置
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 替换API密钥
    content = content.replace('your_alibaba_api_key_here', api_key)
    content = content.replace('your_qwen_api_key_here', api_key)
    
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"✓ API密钥已保存到 {env_file}")
    return True

def check_dependencies():
    """检查依赖包"""
    required_packages = [
        "flask", 
        "requests",
        "python-dotenv"
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package.replace("-", "_"))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  以下依赖包未安装: {', '.join(missing_packages)}")
        print("请运行以下命令安装:")
        print("pip install -r requirements_alibaba.txt")
    else:
        print(f"\n✓ 所有依赖包均已安装")

def main():
    check_and_setup_alibaba_api()
    check_dependencies()
    
    print(f"\n✅ 配置完成!")
    print(f"接下来您可以:")
    print(f"1. 运行 'python optimization_app.py' 启动智能课件编辑器")
    print(f"2. 运行 'python enhanced_editor.py' 启动增强版编辑器")
    print(f"3. 查看 'ALIBABA_INTEGRATION.md' 获取更多使用说明")

if __name__ == "__main__":
    main()