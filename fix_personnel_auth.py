"""
人员授权凭证修复工具

业务逻辑：
1. 从HTTP API获取所有人员数据（id和idCard的映射）
2. 查询数据库中authorization_credentials='true'的记录
3. 通过user_id关联rbac_sys_user_test表获取phone
4. 根据phone匹配API数据中的idCard，获取对应的id
5. 更新authorization_credentials字段为正确的id值

使用方法:
    # 安全模式（生成SQL文件）
    python fix_personnel_auth.py --mode safe
    
    # 直接执行模式
    python fix_personnel_auth.py --mode direct
"""

import requests
import argparse
import json
import logging
from typing import List, Dict, Any, Tuple
from datetime import datetime
import psycopg2
from psycopg2 import sql

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PersonnelAuthFixer:
    """人员授权凭证修复工具"""
    
    def __init__(self, config_file: str = 'config_personnel_auth.json'):
        """
        初始化工具
        
        Args:
            config_file: 配置文件路径
        """
        with open(config_file, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.api_config = self.config['api']
        self.db_config = self.config['database']
        self.field_config = self.config['fields']
        
        self.connection = None
        self.id_idcard_mapping = {}  # API数据映射: idCard -> id
        
    def fetch_all_api_data(self) -> Dict[str, str]:
        """
        从API获取所有数据，构建idCard到id的映射
        
        Returns:
            idCard -> id 的字典映射
        """
        mapping = {}
        current_page = 1
        page_size = self.api_config['page_size']
        
        logger.info("开始从API获取数据...")
        
        while True:
            params = self.api_config['params'].copy()
            params['current'] = current_page
            params['size'] = page_size
            
            try:
                response = requests.get(
                    self.api_config['url'],
                    params=params,
                    headers=self.api_config.get('headers', {}),
                    timeout=30
                )
                response.raise_for_status()
                
                data = response.json()
                
                # 根据截图的响应格式解析
                if data.get('code') != '10000':
                    logger.error(f"API返回错误: {data.get('message')}")
                    break
                
                content = data.get('content', {})
                records = content.get('records', [])
                total = int(content.get('total', 0))  # 转换为整数
                
                if not records:
                    logger.info(f"数据获取完成，共获取 {len(mapping)} 条记录")
                    break
                
                # 构建映射
                for record in records:
                    id_value = record.get(self.field_config['api_id_field'])
                    idcard_value = record.get(self.field_config['api_idcard_field'])
                    
                    if id_value and idcard_value:
                        mapping[idcard_value] = id_value
                
                logger.info(f"已获取第 {current_page} 页，当前总数: {len(mapping)}/{total}")
                
                # 判断是否获取完毕
                if len(mapping) >= total or len(records) < page_size:
                    logger.info(f"已获取全部 {len(mapping)} 条记录")
                    break
                
                current_page += 1
                
            except requests.RequestException as e:
                logger.error(f"获取第 {current_page} 页数据时出错: {e}")
                raise
        
        return mapping
    
    def connect_database(self):
        """连接PostgreSQL数据库"""
        try:
            self.connection = psycopg2.connect(
                host=self.db_config['host'],
                port=self.db_config.get('port', 5432),
                user=self.db_config['user'],
                password=self.db_config['password'],
                database=self.db_config['database']
            )
            logger.info("数据库连接成功")
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            raise
    
    def fetch_dirty_data(self) -> List[Dict[str, Any]]:
        """
        查询需要修复的脏数据
        
        Returns:
            需要修复的记录列表，每条包含：
            - auth_id: personnel_authorization表的id
            - user_id: 用户ID
            - phone: 手机号
            - current_credentials: 当前的authorization_credentials值
        """
        if not self.connection:
            self.connect_database()
        
        cursor = self.connection.cursor()
        
        # 复杂查询：关联两个表，只获取authorization_credentials='true'的记录
        query = sql.SQL("""
            SELECT 
                pa.id as auth_id,
                pa.user_id,
                u.phone,
                pa.authorization_credentials as current_credentials
            FROM {schema}.{auth_table} pa
            INNER JOIN {schema}.{user_table} u ON pa.user_id = u.id
            WHERE pa.authorization_credentials = 'true'
        """).format(
            schema=sql.Identifier(self.db_config.get('schema', 'public')),
            auth_table=sql.Identifier(self.db_config['target_table']),
            user_table=sql.Identifier(self.db_config['user_table'])
        )
        
        try:
            cursor.execute(query)
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                results.append({
                    'auth_id': row[0],
                    'user_id': row[1],
                    'phone': row[2],
                    'current_credentials': row[3]
                })
            
            logger.info(f"从数据库查询到 {len(results)} 条需要修复的记录")
            return results
            
        except Exception as e:
            logger.error(f"查询数据库失败: {e}")
            raise
        finally:
            cursor.close()
    
    def generate_update_records(
        self, 
        dirty_records: List[Dict[str, Any]], 
        id_idcard_mapping: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        """
        生成需要更新的记录
        
        Args:
            dirty_records: 数据库中的脏数据记录
            id_idcard_mapping: API返回的idCard到id的映射
            
        Returns:
            需要更新的记录列表
        """
        update_records = []
        not_found_count = 0
        
        for record in dirty_records:
            phone = record['phone']
            auth_id = record['auth_id']
            current_credentials = record['current_credentials']
            
            # 通过phone（即idCard）查找对应的正确id
            correct_id = id_idcard_mapping.get(phone)
            
            if correct_id:
                update_records.append({
                    'auth_id': auth_id,
                    'phone': phone,
                    'old_credentials': current_credentials,
                    'new_credentials': correct_id
                })
            else:
                not_found_count += 1
                logger.warning(f"未找到phone={phone}对应的id，跳过auth_id={auth_id}")
        
        logger.info(f"生成 {len(update_records)} 条更新记录，{not_found_count} 条未匹配")
        return update_records
    
    def generate_sql(self, update_records: List[Dict[str, Any]]) -> List[str]:
        """
        生成UPDATE SQL语句
        
        Args:
            update_records: 需要更新的记录
            
        Returns:
            SQL语句列表
        """
        sql_statements = []
        schema = self.db_config.get('schema', 'public')
        table_name = self.db_config['target_table']
        
        for record in update_records:
            auth_id = record['auth_id']
            new_credentials = record['new_credentials']
            
            # 处理SQL注入风险：对值进行转义
            if isinstance(new_credentials, str):
                new_credentials_escaped = new_credentials.replace("'", "''")
                new_credentials_sql = f"'{new_credentials_escaped}'"
            else:
                new_credentials_sql = str(new_credentials)
            
            sql = f"UPDATE {schema}.{table_name} SET authorization_credentials = {new_credentials_sql} WHERE id = {auth_id};"
            sql_statements.append(sql)
        
        return sql_statements
    
    def save_sql_to_file(self, sql_statements: List[str], update_records: List[Dict[str, Any]]):
        """
        保存SQL语句到文件
        
        Args:
            sql_statements: SQL语句列表
            update_records: 更新记录（用于生成审核信息）
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"fix_personnel_auth_{timestamp}.sql"
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("-- 人员授权凭证修复SQL脚本\n")
            f.write(f"-- 生成时间: {datetime.now()}\n")
            f.write(f"-- 总计: {len(sql_statements)} 条语句\n")
            f.write(f"-- 说明: 将authorization_credentials从'true'更新为正确的ID值\n\n")
            
            # 添加审核信息
            f.write("-- 更新记录明细:\n")
            for i, record in enumerate(update_records[:10], 1):  # 只显示前10条
                f.write(f"--   {i}. auth_id={record['auth_id']}, phone={record['phone']}, "
                       f"old='{record['old_credentials']}', new='{record['new_credentials']}'\n")
            if len(update_records) > 10:
                f.write(f"--   ... 还有 {len(update_records) - 10} 条记录\n")
            f.write("\n")
            
            f.write("START TRANSACTION;\n\n")
            
            for sql in sql_statements:
                f.write(sql + "\n")
            
            f.write("\n-- 审核无误后，手动执行 COMMIT;\n")
            f.write("-- COMMIT;\n")
        
        logger.info(f"SQL语句已保存到文件: {filename}")
        return filename
    
    def execute_sql_direct(self, update_records: List[Dict[str, Any]]):
        """
        直接执行SQL更新（使用参数化查询）
        
        Args:
            update_records: 需要更新的记录
        """
        if not self.connection:
            self.connect_database()
        
        cursor = self.connection.cursor()
        schema = self.db_config.get('schema', 'public')
        table_name = self.db_config['target_table']
        
        update_sql = sql.SQL(
            "UPDATE {schema}.{table} SET authorization_credentials = %s WHERE id = %s"
        ).format(
            schema=sql.Identifier(schema),
            table=sql.Identifier(table_name)
        )
        
        success_count = 0
        fail_count = 0
        
        try:
            for record in update_records:
                try:
                    cursor.execute(update_sql, (record['new_credentials'], record['auth_id']))
                    success_count += 1
                except Exception as e:
                    logger.error(f"更新记录失败 auth_id={record['auth_id']}: {e}")
                    fail_count += 1
            
            # 提交事务
            self.connection.commit()
            logger.info(f"数据更新完成 - 成功: {success_count}, 失败: {fail_count}")
            
        except Exception as e:
            self.connection.rollback()
            logger.error(f"执行SQL时出错，已回滚: {e}")
            raise
        finally:
            cursor.close()
    
    def close_connection(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            logger.info("数据库连接已关闭")
    
    def run(self, mode: str = 'safe'):
        """
        运行修复流程
        
        Args:
            mode: 运行模式，'safe'(安全模式-生成SQL) 或 'direct'(直接执行)
        """
        try:
            logger.info("=" * 60)
            logger.info("人员授权凭证修复工具")
            logger.info("=" * 60)
            
            # 1. 从API获取数据
            logger.info("\n步骤1: 从API获取数据...")
            self.id_idcard_mapping = self.fetch_all_api_data()
            
            if not self.id_idcard_mapping:
                logger.warning("未从API获取到任何数据")
                return
            
            # 2. 查询数据库中的脏数据
            logger.info("\n步骤2: 查询数据库中的脏数据...")
            dirty_records = self.fetch_dirty_data()
            
            if not dirty_records:
                logger.info("数据库中没有需要修复的数据")
                return
            
            # 3. 生成更新记录
            logger.info("\n步骤3: 生成更新记录...")
            update_records = self.generate_update_records(dirty_records, self.id_idcard_mapping)
            
            if not update_records:
                logger.info("没有可以更新的记录")
                return
            
            # 4. 根据模式执行
            logger.info(f"\n步骤4: 执行更新（模式: {mode}）...")
            
            if mode == 'safe':
                # 安全模式：生成SQL文件
                sql_statements = self.generate_sql(update_records)
                filename = self.save_sql_to_file(sql_statements, update_records)
                logger.info(f"\n安全模式完成，请检查生成的SQL文件: {filename}")
                
            elif mode == 'direct':
                # 直接执行模式
                logger.warning("\n⚠️  直接执行模式，将立即更新数据库！")
                print(f"\n即将更新 {len(update_records)} 条记录")
                print(f"数据库: {self.db_config['host']}:{self.db_config['port']}/{self.db_config['database']}")
                print(f"表名: {self.db_config.get('schema', 'public')}.{self.db_config['target_table']}")
                
                confirm = input("\n确认继续? (yes/no): ")
                
                if confirm.lower() == 'yes':
                    self.execute_sql_direct(update_records)
                    logger.info("\n✅ 更新完成！")
                else:
                    logger.info("操作已取消")
            
            else:
                raise ValueError(f"未知的运行模式: {mode}")
            
            logger.info("\n" + "=" * 60)
            logger.info("处理完成")
            logger.info("=" * 60)
                
        except Exception as e:
            logger.error(f"\n执行过程中出错: {e}")
            raise
        finally:
            self.close_connection()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='人员授权凭证修复工具')
    parser.add_argument('--mode', choices=['safe', 'direct'], default='safe',
                        help='运行模式: safe(生成SQL文件) 或 direct(直接执行)')
    parser.add_argument('--config', default='config_personnel_auth.json',
                        help='配置文件路径')
    
    args = parser.parse_args()
    
    # 创建工具实例并运行
    fixer = PersonnelAuthFixer(args.config)
    fixer.run(mode=args.mode)


if __name__ == '__main__':
    main()
