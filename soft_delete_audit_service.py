from datetime import datetime
import json
import sqlite3
import threading
from functools import wraps
from flask import request, jsonify, g

class SoftDeleteService:
    def __init__(self, db_connection):
        self.db = db_connection
        self.lock = threading.Lock()

    def soft_delete(self, table_name, record_id, user_id, additional_data=None):
        """执行软删除操作"""
        with self.lock:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # 获取删除前的数据快照
            cursor.execute(f"SELECT * FROM {table_name} WHERE id = ?", (record_id,))
            old_data = cursor.fetchone()
            
            if not old_data:
                return False, "Record not found"
            
            # 转换为字典格式
            old_data_dict = dict(old_data)
            
            # 执行软删除
            cursor.execute(f"""
                UPDATE {table_name} 
                SET deleted_at = ?, deleted_by = ?
                WHERE id = ? AND deleted_at IS NULL
            """, (datetime.utcnow(), user_id, record_id))
            
            if cursor.rowcount == 0:
                return False, "Record already deleted or not found"
            
            conn.commit()
            
            # 记录审计日志
            audit_service = AuditService(self.db)
            audit_service.log_action(
                table_name=table_name,
                row_id=record_id,
                operation='DELETE',
                old_data=old_data_dict,
                new_data={'deleted_at': datetime.utcnow().isoformat(), 'deleted_by': user_id},
                operator=user_id,
                additional_data=additional_data
            )
            
            return True, "Record soft deleted successfully"

    def bulk_soft_delete(self, table_name, record_ids, user_id, additional_data=None):
        """批量软删除"""
        with self.lock:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # 验证所有记录都存在且未被删除
            placeholders = ','.join(['?' for _ in record_ids])
            cursor.execute(f"""
                SELECT id, * FROM {table_name} 
                WHERE id IN ({placeholders}) AND deleted_at IS NULL
            """, record_ids)
            
            existing_records = cursor.fetchall()
            existing_ids = [dict(row)['id'] for row in existing_records]
            
            if not existing_ids:
                return False, "No records found to delete", []
            
            # 执行批量软删除
            cursor.execute(f"""
                UPDATE {table_name} 
                SET deleted_at = ?, deleted_by = ?
                WHERE id IN ({placeholders}) AND deleted_at IS NULL
            """, [datetime.utcnow(), user_id] + existing_ids)
            
            conn.commit()
            
            # 记录审计日志
            audit_service = AuditService(self.db)
            for record in existing_records:
                record_dict = dict(record)
                audit_service.log_action(
                    table_name=table_name,
                    row_id=record_dict['id'],
                    operation='DELETE',
                    old_data=record_dict,
                    new_data={'deleted_at': datetime.utcnow().isoformat(), 'deleted_by': user_id},
                    operator=user_id,
                    additional_data=additional_data
                )
            
            return True, f"{len(existing_ids)} records soft deleted successfully", existing_ids

    def restore(self, table_name, record_id, user_id):
        """恢复已删除的记录"""
        with self.lock:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # 获取删除的数据快照
            cursor.execute(f"""
                SELECT * FROM {table_name} 
                WHERE id = ? AND deleted_at IS NOT NULL
            """, (record_id,))
            
            deleted_record = cursor.fetchone()
            if not deleted_record:
                return False, "Record not found in deleted state"
            
            deleted_data_dict = dict(deleted_record)
            
            # 恢复记录
            cursor.execute(f"""
                UPDATE {table_name} 
                SET deleted_at = NULL, deleted_by = NULL
                WHERE id = ?
            """, (record_id,))
            
            conn.commit()
            
            # 记录审计日志
            audit_service = AuditService(self.db)
            audit_service.log_action(
                table_name=table_name,
                row_id=record_id,
                operation='RESTORE',
                old_data=deleted_data_dict,
                new_data={'restored_at': datetime.utcnow().isoformat(), 'restored_by': user_id},
                operator=user_id
            )
            
            return True, "Record restored successfully"

    def get_deleted_records(self, table_name, limit=100, offset=0):
        """获取已删除的记录"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"""
            SELECT * FROM {table_name} 
            WHERE deleted_at IS NOT NULL
            ORDER BY deleted_at DESC
            LIMIT ? OFFSET ?
        """, (limit, offset))
        
        return [dict(row) for row in cursor.fetchall()]

    def permanent_delete(self, table_name, record_id, user_id):
        """永久删除记录（需要特殊权限）"""
        # 注意：在实际应用中，永久删除通常不应该被允许
        # 这里只是示例实现
        with self.lock:
            conn = self.db.get_connection()
            cursor = conn.cursor()
            
            # 获取删除前的数据快照
            cursor.execute(f"SELECT * FROM {table_name} WHERE id = ?", (record_id,))
            old_data = cursor.fetchone()
            
            if not old_data:
                return False, "Record not found"
            
            old_data_dict = dict(old_data)
            
            # 物理删除记录
            cursor.execute(f"DELETE FROM {table_name} WHERE id = ?", (record_id,))
            
            if cursor.rowcount == 0:
                return False, "Record not found"
            
            conn.commit()
            
            # 记录审计日志
            audit_service = AuditService(self.db)
            audit_service.log_action(
                table_name=table_name,
                row_id=record_id,
                operation='PERMANENT_DELETE',
                old_data=old_data_dict,
                new_data={'permanently_deleted_at': datetime.utcnow().isoformat(), 'deleted_by': user_id},
                operator=user_id
            )
            
            return True, "Record permanently deleted"


class AuditService:
    def __init__(self, db_connection):
        self.db = db_connection

    def log_action(self, table_name, row_id, operation, old_data, new_data, operator, ip_address=None, user_agent=None, additional_data=None):
        """记录审计日志"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        # 获取客户端IP和User-Agent
        if not ip_address:
            ip_address = self._get_client_ip()
        if not user_agent:
            user_agent = request.headers.get('User-Agent', '') if request else ''
        
        cursor.execute("""
            INSERT INTO audit_log (
                table_name, row_id, old_data, new_data, operation, 
                operator, ip_address, user_agent, additional_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            table_name, row_id,
            json.dumps(old_data, ensure_ascii=False, default=str),
            json.dumps(new_data, ensure_ascii=False, default=str),
            operation, operator, ip_address, user_agent,
            json.dumps(additional_data, ensure_ascii=False, default=str) if additional_data else None
        ))
        
        conn.commit()

    def get_audit_logs(self, table_name=None, operator=None, operation=None, start_date=None, end_date=None, limit=50, offset=0):
        """获取审计日志"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        conditions = ["1=1"]
        params = []
        
        if table_name:
            conditions.append("table_name = ?")
            params.append(table_name)
        
        if operator:
            conditions.append("operator = ?")
            params.append(operator)
        
        if operation:
            conditions.append("operation = ?")
            params.append(operation)
        
        if start_date:
            conditions.append("created_at >= ?")
            params.append(start_date)
        
        if end_date:
            conditions.append("created_at <= ?")
            params.append(end_date)
        
        where_clause = " AND ".join(conditions)
        
        # 获取总数
        count_query = f"SELECT COUNT(*) FROM audit_log WHERE {where_clause}"
        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]
        
        # 获取日志数据
        query = f"""
            SELECT * FROM audit_log 
            WHERE {where_clause}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(query, params + [limit, offset])
        logs = [dict(row) for row in cursor.fetchall()]
        
        return {
            "logs": logs,
            "pagination": {
                "page": (offset // limit) + 1,
                "limit": limit,
                "total": total_count,
                "pages": (total_count + limit - 1) // limit
            }
        }

    def _get_client_ip(self):
        """获取客户端IP地址"""
        if request:
            if request.headers.getlist("X-Forwarded-For"):
                ip = request.headers.getlist("X-Forwarded-For")[0].split(',')[0]
            elif request.headers.getlist("X-Real-IP"):
                ip = request.headers.getlist("X-Real-IP")[0]
            else:
                ip = request.remote_addr
            return ip
        return "127.0.0.1"  # 默认本地IP

    def search_audit_logs(self, search_term, limit=50, offset=0):
        """搜索审计日志"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT * FROM audit_log 
            WHERE table_name LIKE ? OR operator LIKE ? OR CAST(row_id AS TEXT) LIKE ?
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """
        search_pattern = f"%{search_term}%"
        cursor.execute(query, (search_pattern, search_pattern, search_pattern, limit, offset))
        logs = [dict(row) for row in cursor.fetchall()]
        
        # 获取总数
        count_query = """
            SELECT COUNT(*) FROM audit_log 
            WHERE table_name LIKE ? OR operator LIKE ? OR CAST(row_id AS TEXT) LIKE ?
        """
        cursor.execute(count_query, (search_pattern, search_pattern, search_pattern))
        total_count = cursor.fetchone()[0]
        
        return {
            "logs": logs,
            "pagination": {
                "page": (offset // limit) + 1,
                "limit": limit,
                "total": total_count,
                "pages": (total_count + limit - 1) // limit
            }
        }


class DataIsolationService:
    """数据隔离服务 - 确保用户只能访问自己的数据"""
    
    def __init__(self, db_connection):
        self.db = db_connection

    def check_ownership(self, user_id, table_name, record_id, owner_column='created_by'):
        """检查记录是否属于指定用户"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(f"SELECT {owner_column} FROM {table_name} WHERE id = ?", (record_id,))
            result = cursor.fetchone()
            
            if not result:
                return False  # 记录不存在
            
            owner_id = result[0]
            return str(owner_id) == str(user_id)
        except Exception:
            return False

    def get_user_records(self, user_id, table_name, owner_column='created_by', limit=100, offset=0):
        """获取用户拥有的记录"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"""
            SELECT * FROM {table_name} 
            WHERE {owner_column} = ? AND deleted_at IS NULL
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset))
        
        return [dict(row) for row in cursor.fetchall()]

    def get_user_record_count(self, user_id, table_name, owner_column='created_by'):
        """获取用户拥有的记录总数"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"""
            SELECT COUNT(*) FROM {table_name} 
            WHERE {owner_column} = ? AND deleted_at IS NULL
        """, (user_id,))
        
        return cursor.fetchone()[0]


# 软删除装饰器
def require_soft_delete_permission(permission_name):
    """软删除权限装饰器"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 验证用户权限
            if not g.current_user or permission_name not in g.current_user.get('permissions', []):
                return jsonify({
                    "code": 403,
                    "message": f"Insufficient permissions: {permission_name}",
                    "data": {},
                    "traceId": request.headers.get('X-Trace-Id', 'unknown')
                }), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# 回收站服务
class RecycleBinService:
    def __init__(self, db_connection, soft_delete_service):
        self.db = db_connection
        self.soft_delete_service = soft_delete_service

    def get_deleted_items(self, table_name, user_id=None, days_old=None, limit=50, offset=0):
        """获取回收站中的项目"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        conditions = ["deleted_at IS NOT NULL"]
        params = []
        
        if table_name:
            conditions.append("table_name = ?")
            params.append(table_name)
        
        if user_id:
            # 假设有个字段记录操作者
            conditions.append("deleted_by = ?")
            params.append(user_id)
        
        if days_old:
            conditions.append("deleted_at >= datetime('now', '-{} days')".format(days_old))
        
        where_clause = " AND ".join(conditions)
        
        query = f"""
            SELECT * FROM resources
            WHERE {where_clause}
            ORDER BY deleted_at DESC
            LIMIT ? OFFSET ?
        """
        cursor.execute(query, params + [limit, offset])
        items = [dict(row) for row in cursor.fetchall()]
        
        # 获取总数
        count_query = f"SELECT COUNT(*) FROM resources WHERE {where_clause}"
        cursor.execute(count_query, params)
        total_count = cursor.fetchone()[0]
        
        return {
            "items": items,
            "pagination": {
                "page": (offset // limit) + 1,
                "limit": limit,
                "total": total_count,
                "pages": (total_count + limit - 1) // limit
            }
        }

    def restore_item(self, table_name, item_id, user_id):
        """从回收站恢复项目"""
        return self.soft_delete_service.restore(table_name, item_id, user_id)

    def empty_recycle_bin(self, table_name, user_id=None, days_old=30):
        """清空回收站（永久删除超过指定天数的项目）"""
        conn = self.db.get_connection()
        cursor = conn.cursor()
        
        conditions = ["deleted_at IS NOT NULL"]
        params = []
        
        if table_name:
            conditions.append("table_name = ?")
            params.append(table_name)
        
        if user_id:
            conditions.append("deleted_by = ?")
            params.append(user_id)
        
        conditions.append("deleted_at <= datetime('now', '-{} days')".format(days_old))
        
        where_clause = " AND ".join(conditions)
        
        # 获取要永久删除的记录ID
        cursor.execute(f"SELECT id FROM resources WHERE {where_clause}")
        ids_to_delete = [row[0] for row in cursor.fetchall()]
        
        # 永久删除记录
        if ids_to_delete:
            placeholders = ','.join(['?' for _ in ids_to_delete])
            cursor.execute(f"DELETE FROM resources WHERE id IN ({placeholders})", ids_to_delete)
            conn.commit()
        
        return {
            "deleted_count": len(ids_to_delete),
            "message": f"Permanently deleted {len(ids_to_delete)} items from recycle bin"
        }


# 初始化软删除和审计服务
def init_soft_delete_services(app, db_connection):
    """初始化软删除和审计服务"""
    soft_delete_service = SoftDeleteService(db_connection)
    audit_service = AuditService(db_connection)
    data_isolation_service = DataIsolationService(db_connection)
    recycle_bin_service = RecycleBinService(db_connection, soft_delete_service)
    
    # 将服务实例存储到应用配置中
    app.soft_delete_service = soft_delete_service
    app.audit_service = audit_service
    app.data_isolation_service = data_isolation_service
    app.recycle_bin_service = recycle_bin_service
    
    # 注入到全局对象
    @app.before_request
    def inject_services():
        g.soft_delete_service = soft_delete_service
        g.audit_service = audit_service
        g.data_isolation_service = data_isolation_service
        g.recycle_bin_service = recycle_bin_service


if __name__ == "__main__":
    print("Soft Delete and Audit Services initialized")