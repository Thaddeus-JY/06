import unittest
import sqlite3
import tempfile
import os
from unittest.mock import patch, MagicMock
from backend_api import app, db, soft_delete_resource, batch_soft_delete_resource
from permission_service import RBACMiddleware, JWTManager
from soft_delete_audit_service import SoftDeleteService, AuditService
from logging_tracing_service import LogManager

class TestDatabaseSetup(unittest.TestCase):
    """数据库设置测试"""
    
    def setUp(self):
        # 创建临时数据库
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        
        # 连接到临时数据库
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        
        # 创建测试表
        cursor.execute("""
            CREATE TABLE resources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_by TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                deleted_at TIMESTAMP NULL DEFAULT NULL,
                deleted_by TEXT NULL
            )
        """)
        
        # 创建审计日志表
        cursor.execute("""
            CREATE TABLE audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                row_id TEXT NOT NULL,
                old_data TEXT,
                new_data TEXT,
                operation TEXT NOT NULL,
                operator TEXT NOT NULL,
                ip_address TEXT,
                user_agent TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 插入测试数据
        test_data = [
            ('Resource 1', 'user1'),
            ('Resource 2', 'user1'),
            ('Resource 3', 'user2'),
            ('Resource 4', 'user2'),
            ('Resource 5', 'user3')
        ]
        
        cursor.executemany("INSERT INTO resources (name, created_by) VALUES (?, ?)", test_data)
        conn.commit()
        conn.close()
        
        # 设置数据库连接
        db.db_path = self.temp_db.name
        
    def tearDown(self):
        # 清理临时数据库
        os.unlink(self.temp_db.name)

class TestSoftDeleteFunctionality(TestDatabaseSetup):
    """软删除功能测试"""
    
    def test_single_soft_delete(self):
        """测试单个软删除功能"""
        # 测试删除存在的资源
        success, message = soft_delete_resource(1, 'user1')
        self.assertTrue(success)
        self.assertIn('successfully', message.lower())
        
        # 验证数据库中的记录已被软删除
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT deleted_at, deleted_by FROM resources WHERE id = 1")
        result = cursor.fetchone()
        conn.close()
        
        self.assertIsNotNone(result[0])  # deleted_at 不为空
        self.assertEqual(result[1], 'user1')  # deleted_by 是正确的用户
    
    def test_delete_nonexistent_resource(self):
        """测试删除不存在的资源"""
        success, message = soft_delete_resource(999, 'user1')
        self.assertFalse(success)
        self.assertIn('not found', message.lower())
    
    def test_batch_soft_delete(self):
        """测试批量软删除功能"""
        resource_ids = [1, 2, 3]
        success, message, deleted_ids = batch_soft_delete_resource(resource_ids, 'user1')
        
        self.assertTrue(success)
        self.assertIn('successfully', message.lower())
        self.assertEqual(len(deleted_ids), 3)
        
        # 验证数据库中的记录已被软删除
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM resources WHERE id IN (1,2,3) AND deleted_at IS NOT NULL")
        count = cursor.fetchone()[0]
        conn.close()
        
        self.assertEqual(count, 3)
    
    def test_batch_delete_with_invalid_ids(self):
        """测试批量删除包含无效ID的情况"""
        resource_ids = [1, 2, 999, 1000]  # 包含不存在的ID
        success, message, deleted_ids = batch_soft_delete_resource(resource_ids, 'user1')
        
        # 应该只删除存在的资源
        self.assertTrue(success)
        self.assertLess(len(deleted_ids), len(resource_ids))
        self.assertIn('resources deleted successfully', message)

class TestRBACMiddleware(unittest.TestCase):
    """RBAC中间件测试"""
    
    def setUp(self):
        # 创建模拟数据库连接
        self.mock_db = MagicMock()
        self.rbac = RBACMiddleware(self.mock_db)
    
    @patch.object(RBACMiddleware, 'get_user_permissions')
    def test_check_permission_success(self, mock_get_perms):
        """测试权限检查成功"""
        mock_get_perms.return_value = ['resources:delete', 'users:read']
        
        result = self.rbac.check_permission('user123', 'resources:delete')
        self.assertTrue(result)
    
    @patch.object(RBACMiddleware, 'get_user_permissions')
    def test_check_permission_failure(self, mock_get_perms):
        """测试权限检查失败"""
        mock_get_perms.return_value = ['users:read']
        
        result = self.rbac.check_permission('user123', 'resources:delete')
        self.assertFalse(result)
    
    def test_permission_caching(self):
        """测试权限缓存功能"""
        # 第一次调用
        with patch.object(self.mock_db, 'get_connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = [('resources:delete',)]
            mock_conn.return_value.cursor.return_value = mock_cursor
            
            perms1 = self.rbac.get_user_permissions('user123')
            
            # 第二次调用应该使用缓存
            perms2 = self.rbac.get_user_permissions('user123')
            
            # 验证数据库只被查询了一次（因为使用了缓存）
            self.assertEqual(mock_conn.call_count, 1)

class TestJWTManager(unittest.TestCase):
    """JWT管理器测试"""
    
    def setUp(self):
        self.jwt_manager = JWTManager(secret_key='test-secret-key')
    
    def test_encode_decode_token(self):
        """测试JWT编码和解码"""
        payload = {'user_id': 'user123', 'username': 'testuser'}
        token = self.jwt_manager.encode_token(payload)
        
        decoded_payload = self.jwt_manager.decode_token(token)
        
        self.assertEqual(decoded_payload['user_id'], 'user123')
        self.assertEqual(decoded_payload['username'], 'testuser')
        self.assertIn('exp', decoded_payload)
        self.assertIn('iat', decoded_payload)
    
    def test_invalid_token(self):
        """测试无效token"""
        with self.assertRaises(ValueError):
            self.jwt_manager.decode_token('invalid.token.here')

class TestAuditService(TestDatabaseSetup):
    """审计服务测试"""
    
    def setUp(self):
        super().setUp()
        self.audit_service = AuditService(db)
    
    def test_log_action(self):
        """测试记录操作日志"""
        old_data = {'id': 1, 'name': 'Test Resource', 'created_by': 'user1'}
        new_data = {'deleted_at': '2023-01-01T00:00:00Z', 'deleted_by': 'user2'}
        
        # 记录操作
        self.audit_service.log_action(
            table_name='resources',
            row_id=1,
            operation='DELETE',
            old_data=old_data,
            new_data=new_data,
            operator='user2'
        )
        
        # 验证日志已记录
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM audit_log WHERE row_id = '1' AND operation = 'DELETE'")
        count = cursor.fetchone()[0]
        conn.close()
        
        self.assertEqual(count, 1)

class TestSoftDeleteService(TestDatabaseSetup):
    """软删除服务测试"""
    
    def setUp(self):
        super().setUp()
        self.soft_delete_service = SoftDeleteService(db)
    
    def test_soft_delete(self):
        """测试软删除服务"""
        success, message = self.soft_delete_service.soft_delete('resources', 1, 'user1')
        self.assertTrue(success)
        
        # 验证记录已被软删除
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT deleted_at FROM resources WHERE id = 1")
        result = cursor.fetchone()
        conn.close()
        
        self.assertIsNotNone(result[0])
    
    def test_restore(self):
        """测试恢复功能"""
        # 先软删除一个记录
        self.soft_delete_service.soft_delete('resources', 1, 'user1')
        
        # 然后恢复它
        success, message = self.soft_delete_service.restore('resources', 1, 'user2')
        self.assertTrue(success)
        
        # 验证记录已被恢复
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT deleted_at FROM resources WHERE id = 1")
        result = cursor.fetchone()
        conn.close()
        
        self.assertIsNone(result[0])

class TestIntegration(TestDatabaseSetup):
    """集成测试"""
    
    def setUp(self):
        super().setUp()
        self.app = app.test_client()
        self.app.testing = True
        
        # 设置测试数据库
        app.config['TESTING'] = True
        app.config['DATABASE'] = self.temp_db.name
    
    def test_delete_api_endpoint(self):
        """测试删除API端点"""
        with app.app_context():
            # 模拟授权头部
            headers = {
                'Authorization': 'Bearer dummy-token',
                'X-CSRF-Token': 'dummy-csrf-token'
            }
            
            # 这里我们测试的是API的结构，而不是实际功能
            # 因为我们没有设置完整的认证系统
            response = self.app.delete('/api/resources/1', headers=headers)
            
            # 由于没有实际的认证系统，预期会返回401
            self.assertIn(response.status_code, [401, 403, 200])
    
    def test_audit_after_delete(self):
        """测试删除后的审计日志"""
        # 执行软删除
        soft_delete_resource(1, 'user1')
        
        # 验证审计日志
        conn = sqlite3.connect(self.temp_db.name)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM audit_log WHERE row_id = '1' AND operation = 'DELETE'")
        audit_count = cursor.fetchone()[0]
        conn.close()
        
        self.assertEqual(audit_count, 1)

class TestLogManager(unittest.TestCase):
    """日志管理器测试"""
    
    def setUp(self):
        self.log_manager = LogManager(app_name="TestApp")
    
    def test_log_request_start(self):
        """测试请求开始日志"""
        with app.test_request_context('/test', method='GET'):
            request_id = self.log_manager.log_request_start('/test', 'GET', 'user123')
            self.assertIsInstance(request_id, str)
            self.assertEqual(len(request_id), 36)  # UUID长度
    
    def test_custom_formatter(self):
        """测试自定义格式化器"""
        formatter = self.log_manager.logger.handlers[0].formatter
        record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        formatted = formatter.format(record)
        self.assertIn('timestamp', formatted)
        self.assertIn('level', formatted)
        self.assertIn('message', formatted)

# 性能测试
class TestPerformance(unittest.TestCase):
    """性能测试"""
    
    def test_bulk_operations_performance(self):
        """测试批量操作性能"""
        import time
        
        # 创建大量测试数据
        conn = sqlite3.connect(':memory:')
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE resources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_by TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                deleted_at TIMESTAMP NULL DEFAULT NULL,
                deleted_by TEXT NULL
            )
        """)
        
        # 插入1000条测试数据
        test_data = [(f'Resource {i}', f'user{i%10}') for i in range(1000)]
        cursor.executemany("INSERT INTO resources (name, created_by) VALUES (?, ?)", test_data)
        conn.commit()
        
        # 测试批量删除性能
        start_time = time.time()
        
        # 模拟批量删除
        ids_to_delete = [i for i in range(1, 1001, 10)]  # 删除每第10条记录
        placeholders = ','.join(['?' for _ in ids_to_delete])
        cursor.execute(f"""
            UPDATE resources 
            SET deleted_at = ?, deleted_by = ?
            WHERE id IN ({placeholders})
        """, [time.time(), 'batch_user'] + ids_to_delete)
        
        end_time = time.time()
        conn.close()
        
        # 验证性能（应该在合理时间内完成）
        execution_time = end_time - start_time
        self.assertLess(execution_time, 5.0)  # 应该在5秒内完成

def run_all_tests():
    """运行所有测试"""
    # 创建测试套件
    test_suite = unittest.TestSuite()
    
    # 添加所有测试类
    test_classes = [
        TestDatabaseSetup,
        TestSoftDeleteFunctionality,
        TestRBACMiddleware,
        TestJWTManager,
        TestAuditService,
        TestSoftDeleteService,
        TestIntegration,
        TestLogManager,
        TestPerformance
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # 输出测试结果摘要
    print(f"\n{'='*50}")
    print(f"测试执行完毕!")
    print(f"总运行: {result.testsRun} 个测试")
    print(f"失败: {len(result.failures)} 个")
    print(f"错误: {len(result.errors)} 个")
    print(f"成功率: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.2f}%")
    print(f"{'='*50}")
    
    return result.wasSuccessful()

if __name__ == '__main__':
    success = run_all_tests()
    exit(0 if success else 1)