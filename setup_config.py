#!/usr/bin/env python3
"""
快速配置脚本
用于帮助用户设置环境变量和进行基本配置
"""

import os
import sys
from pathlib import Path

def check_and_create_env_file():
    """检查并创建环境配置文件"""
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if not env_file.exists():
        print("未找到 .env 配置文件，正在创建...")
        
        if env_example.exists():
            # 从示例文件复制
            with open(env_example, 'r', encoding='utf-8') as f:
                content = f.read()
            
            with open(env_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"✓ 已从 .env.example 创建 .env 文件")
            print("请编辑 .env 文件并填入您的实际配置值")
        else:
            # 创建基本的 .env 文件
            default_content = """# OpenAI API密钥 - 请替换为您的实际API密钥
OPENAI_API_KEY=your_openai_api_key_here

# 模式选择：True表示使用模拟数据，False表示使用真实API
USE_MOCK=True

# 任务3 API的URL
TASK3_API_URL=http://localhost:5003/api/generate
"""
            with open(env_file, 'w', encoding='utf-8') as f:
                f.write(default_content)
            
            print(f"✓ 已创建 .env 文件")
            print("请编辑 .env 文件并填入您的实际配置值")
    else:
        print("✓ .env 配置文件已存在")

def check_dependencies():
    """检查依赖包"""
    required_packages = [
        "flask",
        "openai", 
        "python-dotenv",
        "requests"
    ]
    
    missing_packages = []
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  以下依赖包未安装: {', '.join(missing_packages)}")
        print("请运行以下命令安装:")
        print("pip install -r requirements.txt")
    else:
        print("\n✓ 所有依赖包均已安装")

def check_api_key():
    """检查API密钥配置"""
    from dotenv import load_dotenv
    import os
    
    load_dotenv()
    
    api_key = os.getenv('OPENAI_API_KEY')
    use_mock = os.getenv('USE_MOCK', 'True').lower() == 'true'
    
    print(f"\n配置检查结果:")
    print(f"- USE_MOCK 模式: {'启用' if use_mock else '禁用'}")
    
    if use_mock:
        print("- 当前使用模拟模式，无需API密钥")
    else:
        if api_key and api_key != 'your_openai_api_key_here' and len(api_key) > 10:
            print("- ✓ OpenAI API密钥已配置")
        else:
            print("- ⚠️  OpenAI API密钥未正确配置")
            print("  提示: 请在 .env 文件中设置正确的 OPENAI_API_KEY")

def main():
    print("=== 多模态AI互动式教学智能体 - 快速配置工具 ===\n")
    
    check_and_create_env_file()
    check_dependencies()
    check_api_key()
    
    print(f"\n下一步操作:")
    print(f"1. 如果是首次使用，请编辑 .env 文件配置您的API密钥")
    print(f"2. 运行 'pip install -r requirements.txt' 安装依赖")
    print(f"3. 运行 'python start_enhanced_editor.py' 启动应用")
    print(f"4. 访问 http://localhost:5008 查看应用")

if __name__ == "__main__":
    main()