from start_enhanced_editor import app
import os

if __name__ == '__main__':
    # 从环境变量获取端口，如果没有则使用默认值
    port = int(os.environ.get('PORT', 5004))
    # 在生产环境中不使用调试模式
    debug_mode = os.environ.get('FLASK_ENV', 'development') == 'development'
    
    print(f"启动多模态AI互动式教学智能体应用...")
    print(f"端口: {port}")
    print(f"调试模式: {debug_mode}")
    print(f"模拟模式: {os.environ.get('USE_MOCK', 'True')}")
    
    app.run(host='0.0.0.0', port=port, debug=debug_mode)