from enhanced_editor import app
import os

if __name__ == '__main__':
    # 从环境变量获取端口，如果没有则使用默认值
    port = int(os.environ.get('PORT', 5005))  # 使用不同的端口避免冲突
    # 在生产环境中不使用调试模式
    debug_mode = os.environ.get('FLASK_ENV', 'development') == 'development'
    
    print(f"启动增强版智能课件编辑器...")
    print(f"端口: {port}")
    print(f"调试模式: {debug_mode}")
    print(f"模拟模式: {os.environ.get('USE_MOCK', 'True')}")
    print("功能特性:")
    print("- 可视化点击编辑")
    print("- 多格式文件导入(PPT, PDF, DOC等)")
    print("- 语音/手写输入")
    print("- 版本历史记录")
    print("- 多格式导出(PDF, PNG, MP4等)")
    
    app.run(host='0.0.0.0', port=port, debug=debug_mode)