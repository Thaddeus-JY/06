"""
全栈删除功能模块 - 主应用
整合所有功能模块，提供完整的删除功能解决方案
"""

from flask import Flask, request, jsonify, g
import sqlite3
import json
import time
import uuid
from datetime import datetime
import threading
import logging
from functools import wraps

# 导入各个功能模块
from backend_api import app as backend_app, db, require_auth, soft_delete_resource, batch_soft_delete_resource
from permission_service import init_permission_system, RBACMiddleware, JWTManager, require_permission
from soft_delete_audit_service import SoftDeleteService, AuditService, DataIsolationService, RecycleBinService
from logging_tracing_service import LogManager, trace_requests, inject_trace_id, monitor_performance
from performance_scaling_service import init_performance_services, AdvancedDeleteService
from test_delete_module import run_all_tests

# 创建主应用
app = Flask(__name__)

# 配置
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['DATABASE'] = 'app.db'

# 初始化数据库连接
class DatabaseConnection:
    def __init__(self, db_path):
        self.db_path = db_path
        self.local = threading.local()
    
    def get_connection(self):
        if not hasattr(self.local, 'connection'):
            self.local.connection = sqlite3.connect(self.db_path)
            self.local.connection.row_factory = sqlite3.Row
        return self.local.connection

db_connection = DatabaseConnection(app.config['DATABASE'])

# 初始化各服务
log_manager = LogManager(app_name="FullStackDeleteModule")
audit_service = AuditService(db_connection)
soft_delete_service = SoftDeleteService(db_connection)
data_isolation_service = DataIsolationService(db_connection)
recycle_bin_service = RecycleBinService(db_connection, soft_delete_service)
advanced_delete_service = AdvancedDeleteService(db_connection)

# 初始化权限系统
init_permission_system(app, db_connection)

# 初始化性能服务
init_performance_services(app, db_connection)

# 注入服务到应用
app.log_manager = log_manager
app.audit_service = audit_service
app.soft_delete_service = soft_delete_service
app.data_isolation_service = data_isolation_service
app.recycle_bin_service = recycle_bin_service
app.advanced_delete_service = advanced_delete_service

# 注入追踪ID
@app.before_request
def inject_tracing():
    inject_trace_id()

# 主页路由
@app.route('/')
def home():
    return jsonify({
        "message": "全栈删除功能模块 API",
        "version": "1.0.0",
        "features": [
            "软删除与恢复",
            "权限验证",
            "审计日志",
            "批量操作",
            "性能优化",
            "监控追踪"
        ],
        "endpoints": {
            "delete_single": "DELETE /api/resources/<id>",
            "delete_batch": "DELETE /api/resources/batch",
            "get_deleted": "GET /api/resources/deleted",
            "restore": "POST /api/resources/restore",
            "audit_logs": "GET /api/audit/logs"
        }
    })

# 单条删除API
@app.route('/api/resources/<int:resource_id>', methods=['DELETE'])
@require_permission('resources:delete')
def delete_resource(resource_id):
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        success, message = soft_delete_service.soft_delete('resources', resource_id, user['user_id'])
        
        if success:
            return jsonify({
                "code": 200,
                "message": message,
                "data": {"deleted_id": resource_id},
                "deletedAt": datetime.utcnow().isoformat(),
                "traceId": trace_id
            })
        else:
            return jsonify({
                "code": 404,
                "message": message,
                "data": {},
                "traceId": trace_id
            }), 404
            
    except Exception as e:
        app.log_manager.logger.error(f"Error deleting resource {resource_id}: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# 批量删除API
@app.route('/api/resources/batch', methods=['DELETE'])
@require_permission('resources:batchDelete')
def batch_delete_resources():
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        if request.is_json:
            data = request.get_json()
        else:
            return jsonify({
                "code": 400,
                "message": "Request must be JSON",
                "data": {},
                "traceId": trace_id
            }), 400
        
        resource_ids = data.get('ids', [])
        
        if not resource_ids:
            return jsonify({
                "code": 400,
                "message": "No IDs provided for deletion",
                "data": {},
                "traceId": trace_id
            }), 400
        
        if len(resource_ids) > 200:  # 限制批量大小
            return jsonify({
                "code": 400,
                "message": "Too many IDs provided. Maximum allowed: 200",
                "data": {},
                "traceId": trace_id
            }), 400
        
        # 转换为字符串格式
        resource_ids = [str(id) for id in resource_ids]
        
        success, message, deleted_ids = soft_delete_service.bulk_soft_delete('resources', resource_ids, user['user_id'])
        
        if success:
            return jsonify({
                "code": 200,
                "message": message,
                "data": {"deleted_ids": deleted_ids},
                "deletedAt": datetime.utcnow().isoformat(),
                "traceId": trace_id
            })
        else:
            return jsonify({
                "code": 404,
                "message": message,
                "data": {},
                "traceId": trace_id
            }), 404
            
    except Exception as e:
        app.log_manager.logger.error(f"Error batch deleting resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# 获取已删除资源
@app.route('/api/resources/deleted', methods=['GET'])
@require_permission('audit:view')
def get_deleted_resources():
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        limit = min(int(request.args.get('limit', 50)), 100)
        offset = int(request.args.get('offset', 0))
        
        deleted_resources = soft_delete_service.get_deleted_records('resources', limit, offset)
        
        return jsonify({
            "code": 200,
            "message": "Success",
            "data": {
                "resources": deleted_resources,
                "count": len(deleted_resources)
            },
            "traceId": trace_id
        })
        
    except Exception as e:
        app.log_manager.logger.error(f"Error fetching deleted resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# 恢复已删除资源
@app.route('/api/resources/restore', methods=['POST'])
@require_permission('audit:restore')
def restore_resources():
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        if request.is_json:
            data = request.get_json()
        else:
            return jsonify({
                "code": 400,
                "message": "Request must be JSON",
                "data": {},
                "traceId": trace_id
            }), 400
        
        resource_ids = data.get('ids', [])
        
        if not resource_ids:
            return jsonify({
                "code": 400,
                "message": "No IDs provided for restoration",
                "data": {},
                "traceId": trace_id
            }), 400
        
        results = []
        for resource_id in resource_ids:
            success, message = soft_delete_service.restore('resources', resource_id, user['user_id'])
            results.append({
                "id": resource_id,
                "success": success,
                "message": message
            })
        
        restored_count = sum(1 for r in results if r['success'])
        
        return jsonify({
            "code": 200,
            "message": f"{restored_count} resources restored successfully",
            "data": {
                "results": results,
                "restored_count": restored_count
            },
            "restoredAt": datetime.utcnow().isoformat(),
            "traceId": trace_id
        })
        
    except Exception as e:
        app.log_manager.logger.error(f"Error restoring resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# 获取审计日志
@app.route('/api/audit/logs', methods=['GET'])
@require_permission('audit:view')
def get_audit_logs():
    try:
        trace_id = g.trace_id
        
        table_name = request.args.get('table_name')
        operator = request.args.get('operator')
        operation = request.args.get('operation')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        page = int(request.args.get('page', 1))
        limit = min(int(request.args.get('limit', 50)), 100)
        
        offset = (page - 1) * limit
        
        logs_data = app.audit_service.get_audit_logs(
            table_name=table_name,
            operator=operator,
            operation=operation,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset
        )
        
        return jsonify({
            "code": 200,
            "message": "Success",
            "data": logs_data,
            "traceId": trace_id
        })
        
    except Exception as e:
        app.log_manager.logger.error(f"Error fetching audit logs: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# 健康检查端点
@app.route('/health')
def health_check():
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "FullStackDeleteModule",
        "version": "1.0.0"
    })

# 性能测试端点
@app.route('/benchmark', methods=['POST'])
@require_permission('resources:delete')
def benchmark_test():
    """性能基准测试端点"""
    try:
        start_time = time.time()
        
        # 执行一些性能测试操作
        test_data = request.get_json()
        iterations = test_data.get('iterations', 100)
        
        # 模拟一些操作
        for i in range(iterations):
            # 这里可以执行一些测试操作
            pass
        
        duration = time.time() - start_time
        
        return jsonify({
            "status": "success",
            "iterations": iterations,
            "duration": duration,
            "operations_per_second": iterations / duration if duration > 0 else 0
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# 运行测试的端点
@app.route('/run-tests')
def run_tests():
    """运行所有测试"""
    try:
        success = run_all_tests()
        return jsonify({
            "status": "completed",
            "success": success,
            "message": "All tests completed" if success else "Some tests failed"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    print("启动全栈删除功能模块...")
    print("功能特性:")
    print("- 软删除与审计")
    print("- 权限验证与数据隔离") 
    print("- 批量操作支持")
    print("- 性能优化与监控")
    print("- 完整的日志追踪")
    print("")
    print("API端点:")
    print("- DELETE /api/resources/<id> - 单条删除")
    print("- DELETE /api/resources/batch - 批量删除")
    print("- GET /api/resources/deleted - 获取已删除资源")
    print("- POST /api/resources/restore - 恢复资源")
    print("- GET /api/audit/logs - 获取审计日志")
    print("")
    
    app.run(debug=True, host='0.0.0.0', port=5007)