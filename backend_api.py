from flask import Flask, request, jsonify, g
import sqlite3
import json
import time
import uuid
from datetime import datetime
from functools import wraps
import hashlib
import threading
import queue
import logging

app = Flask(__name__)

# 配置
DATABASE = 'app.db'
MAX_BATCH_SIZE = 200  # 批量删除最大数量限制
CSRF_TOKEN_LENGTH = 32

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 模拟数据库连接池
class DatabaseConnection:
    def __init__(self, db_path):
        self.db_path = db_path
        self.local = threading.local()
    
    def get_connection(self):
        if not hasattr(self.local, 'connection'):
            self.local.connection = sqlite3.connect(self.db_path)
            self.local.connection.row_factory = sqlite3.Row
        return self.local.connection

db = DatabaseConnection(DATABASE)

# 模拟JWT和CSRF Token验证
def validate_csrf_token(token):
    """验证CSRF Token"""
    # 实际应用中应从session或数据库中验证token
    return len(token) >= CSRF_TOKEN_LENGTH

def authenticate_user(token):
    """验证用户身份"""
    # 实际应用中应验证JWT token
    if token and len(token) > 10:
        return {"user_id": "user123", "username": "testuser", "permissions": ["resources:delete", "resources:batchDelete"]}
    return None

def authorize_user(user, permission):
    """验证用户权限"""
    return permission in user.get('permissions', [])

def get_client_ip():
    """获取客户端IP"""
    if request.headers.getlist("X-Forwarded-For"):
        ip = request.headers.getlist("X-Forwarded-For")[0].split(',')[0]
    else:
        ip = request.remote_addr
    return ip

def get_trace_id():
    """获取或生成trace ID"""
    trace_id = request.headers.get('X-Trace-Id')
    if not trace_id:
        trace_id = str(uuid.uuid4())
    return trace_id

def log_operation(operation, table_name, row_ids, user, ip, trace_id, duration=None):
    """记录操作日志"""
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "operation": operation,
        "table": table_name,
        "row_ids": row_ids,
        "user": user,
        "ip": ip,
        "trace_id": trace_id,
        "duration_ms": duration
    }
    logger.info(json.dumps(log_entry))

def audit_log(table_name, row_id, old_data, new_data, operation, operator, ip, user_agent):
    """记录审计日志"""
    conn = db.get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO audit_log (table_name, row_id, old_data, new_data, operation, operator, ip_address, user_agent)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (table_name, row_id, json.dumps(old_data), json.dumps(new_data), operation, operator, ip, user_agent))
    
    conn.commit()

def soft_delete_resource(resource_id, user_id):
    """软删除单个资源"""
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # 查询原数据
    cursor.execute("SELECT * FROM resources WHERE id = ? AND deleted_at IS NULL", (resource_id,))
    row = cursor.fetchone()
    
    if not row:
        return False, "Resource not found or already deleted"
    
    old_data = dict(row)
    
    # 执行软删除
    cursor.execute("""
        UPDATE resources 
        SET deleted_at = ?, deleted_by = ?
        WHERE id = ? AND deleted_at IS NULL
    """, (datetime.utcnow(), user_id, resource_id))
    
    conn.commit()
    
    # 记录审计日志
    audit_log(
        table_name="resources",
        row_id=resource_id,
        old_data=old_data,
        new_data={"deleted_at": datetime.utcnow().isoformat(), "deleted_by": user_id},
        operation="DELETE",
        operator=user_id,
        ip=get_client_ip(),
        user_agent=request.headers.get('User-Agent', '')
    )
    
    return True, "Resource deleted successfully"

def batch_soft_delete_resource(resource_ids, user_id):
    """批量软删除资源"""
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # 查询原数据
    placeholders = ','.join(['?' for _ in resource_ids])
    cursor.execute(f"SELECT * FROM resources WHERE id IN ({placeholders}) AND deleted_at IS NULL", resource_ids)
    rows = cursor.fetchall()
    
    old_data_list = [dict(row) for row in rows]
    existing_ids = [row['id'] for row in rows]
    
    if not existing_ids:
        return False, "No resources found to delete", []
    
    # 执行批量软删除
    cursor.execute(f"""
        UPDATE resources 
        SET deleted_at = ?, deleted_by = ?
        WHERE id IN ({placeholders}) AND deleted_at IS NULL
    """, [datetime.utcnow(), user_id] + existing_ids)
    
    conn.commit()
    
    # 记录审计日志
    for old_data in old_data_list:
        audit_log(
            table_name="resources",
            row_id=old_data['id'],
            old_data=old_data,
            new_data={"deleted_at": datetime.utcnow().isoformat(), "deleted_by": user_id},
            operation="DELETE",
            operator=user_id,
            ip=get_client_ip(),
            user_agent=request.headers.get('User-Agent', '')
        )
    
    return True, f"{len(existing_ids)} resources deleted successfully", existing_ids

def require_auth(permission):
    """装饰器：验证用户身份和权限"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = time.time()
            trace_id = get_trace_id()
            
            # 验证CSRF Token
            csrf_token = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
            if not csrf_token or not validate_csrf_token(csrf_token):
                log_operation("AUTH_FAILED", "auth", [], {}, get_client_ip(), trace_id)
                return jsonify({"code": 403, "message": "Invalid CSRF token"}), 403
            
            # 验证用户身份
            auth_header = request.headers.get('Authorization', '')
            if not auth_header.startswith('Bearer '):
                log_operation("AUTH_FAILED", "auth", [], {}, get_client_ip(), trace_id)
                return jsonify({"code": 401, "message": "Unauthorized"}), 401
            
            token = auth_header[7:]
            user = authenticate_user(token)
            if not user:
                log_operation("AUTH_FAILED", "auth", [], {}, get_client_ip(), trace_id)
                return jsonify({"code": 401, "message": "Invalid token"}), 401
            
            # 验证权限
            if not authorize_user(user, permission):
                log_operation("PERMISSION_DENIED", "auth", [], user, get_client_ip(), trace_id)
                return jsonify({"code": 403, "message": "Insufficient permissions"}), 403
            
            # 将用户信息存入全局对象
            g.current_user = user
            g.trace_id = trace_id
            
            # 执行原函数
            result = f(*args, **kwargs)
            
            # 记录操作日志
            duration = (time.time() - start_time) * 1000
            log_operation(
                f"API_{f.__name__}", 
                kwargs.get('resource', 'unknown'), 
                kwargs.get('id', 'unknown'), 
                user, 
                get_client_ip(), 
                trace_id, 
                duration
            )
            
            return result
        return decorated_function
    return decorator

# API端点：单条删除
@app.route('/api/resources/<resource_id>', methods=['DELETE'])
@require_auth('resources:delete')
def delete_resource(resource_id):
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        success, message = soft_delete_resource(resource_id, user['user_id'])
        
        if success:
            return jsonify({
                "code": 200,
                "message": message,
                "data": {"deleted_ids": [resource_id]},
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
        logger.error(f"Error deleting resource {resource_id}: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# API端点：批量删除
@app.route('/api/resources/batch', methods=['DELETE'])
@require_auth('resources:batchDelete')
def batch_delete_resources():
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        # 获取请求数据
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
        
        if len(resource_ids) > MAX_BATCH_SIZE:
            return jsonify({
                "code": 400,
                "message": f"Too many IDs provided. Maximum allowed: {MAX_BATCH_SIZE}",
                "data": {},
                "traceId": trace_id
            }), 400
        
        # 验证所有ID都是有效格式（简单验证）
        invalid_ids = [id for id in resource_ids if not isinstance(id, (str, int)) or str(id).strip() == '']
        if invalid_ids:
            return jsonify({
                "code": 400,
                "message": f"Invalid IDs provided: {invalid_ids}",
                "data": {},
                "traceId": trace_id
            }), 400
        
        # 转换为字符串格式
        resource_ids = [str(id) for id in resource_ids]
        
        success, message, deleted_ids = batch_soft_delete_resource(resource_ids, user['user_id'])
        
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
        logger.error(f"Error batch deleting resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# API端点：获取回收站记录
@app.route('/api/resources/deleted', methods=['GET'])
@require_auth('audit:view')
def get_deleted_resources():
    try:
        user = g.current_user
        trace_id = g.trace_id
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM resources 
            WHERE deleted_at IS NOT NULL 
            ORDER BY deleted_at DESC
            LIMIT 100
        """)
        
        deleted_resources = [dict(row) for row in cursor.fetchall()]
        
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
        logger.error(f"Error fetching deleted resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# API端点：恢复已删除的记录
@app.route('/api/resources/restore', methods=['POST'])
@require_auth('audit:restore')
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
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        placeholders = ','.join(['?' for _ in resource_ids])
        cursor.execute(f"""
            UPDATE resources 
            SET deleted_at = NULL, deleted_by = NULL
            WHERE id IN ({placeholders}) AND deleted_at IS NOT NULL
        """, resource_ids)
        
        affected_rows = cursor.rowcount
        conn.commit()
        
        return jsonify({
            "code": 200,
            "message": f"{affected_rows} resources restored successfully",
            "data": {"restored_ids": resource_ids[:affected_rows]},
            "restoredAt": datetime.utcnow().isoformat(),
            "traceId": trace_id
        })
        
    except Exception as e:
        logger.error(f"Error restoring resources: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

# API端点：获取审计日志
@app.route('/api/audit/logs', methods=['GET'])
@require_auth('audit:view')
def get_audit_logs():
    try:
        trace_id = g.trace_id
        
        # 获取查询参数
        table_name = request.args.get('table_name')
        operator = request.args.get('operator')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        page = int(request.args.get('page', 1))
        limit = min(int(request.args.get('limit', 50)), 100)  # 最大限制为100
        
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # 构建查询条件
        conditions = ["1=1"]
        params = []
        
        if table_name:
            conditions.append("table_name = ?")
            params.append(table_name)
        
        if operator:
            conditions.append("operator = ?")
            params.append(operator)
        
        if start_date:
            conditions.append("created_at >= ?")
            params.append(start_date)
        
        if end_date:
            conditions.append("created_at <= ?")
            params.append(end_date)
        
        where_clause = " AND ".join(conditions)
        offset = (page - 1) * limit
        
        # 查询总数
        count_query = f"SELECT COUNT(*) FROM audit_log WHERE {where_clause}"
        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]
        
        # 查询数据
        query = f"""
            SELECT * FROM audit_log 
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(query, params + [limit, offset])
        logs = [dict(row) for row in cursor.fetchall()]
        
        return jsonify({
            "code": 200,
            "message": "Success",
            "data": {
                "logs": logs,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total_count,
                    "pages": (total_count + limit - 1) // limit
                }
            },
            "traceId": trace_id
        })
        
    except Exception as e:
        logger.error(f"Error fetching audit logs: {str(e)}", extra={"trace_id": g.trace_id})
        return jsonify({
            "code": 500,
            "message": "Internal server error",
            "data": {},
            "traceId": g.trace_id
        }), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5006)