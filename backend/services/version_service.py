import logging
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List
from backend.database import get_db_connection

logger = logging.getLogger("BEA-DataHub.Version")


def save_version(
    username: str,
    system: str,
    table_view_name: str,
    old_tables: Optional[list] = None,
    old_fields: Optional[list] = None,
    change_reason: str = "Incremental Update"
):
    """
    保存数据变更历史版本
    
    参数:
      username: 用户名
      system: 系统名
      table_view_name: 表名
      old_tables: 旧表数据列表
      old_fields: 旧字段数据列表
      change_reason: 变更原因
    """
    try:
        timestamp = datetime.now().isoformat()
        
        with get_db_connection(read_only=False) as con:
            # 生成版本号
            version_count = con.execute(
                "SELECT COUNT(*) FROM hub_version_history WHERE system = ? AND table_view_name = ?",
                [system, table_view_name]
            ).fetchone()[0]
            
            version_id = f"{system}_{table_view_name}_v{version_count + 1}_{int(datetime.now().timestamp())}"
            
            # 保存表版本
            if old_tables:
                for table_row in old_tables:
                    record_id = str(uuid.uuid4())
                    con.execute("""
                        INSERT INTO hub_version_history 
                        (id, version_id, timestamp, username, system, table_view_name, 
                         record_type, data_json, change_reason)
                        VALUES (?, ?, ?, ?, ?, ?, 'TABLE', ?, ?)
                    """, [record_id, version_id, timestamp, username, system, table_view_name, 
                          json.dumps(table_row), change_reason])
            
            # 保存字段版本
            if old_fields:
                for field_row in old_fields:
                    record_id = str(uuid.uuid4())
                    con.execute("""
                        INSERT INTO hub_version_history 
                        (id, version_id, timestamp, username, system, table_view_name, 
                         record_type, data_json, change_reason)
                        VALUES (?, ?, ?, ?, ?, ?, 'FIELD', ?, ?)
                    """, [record_id, version_id, timestamp, username, system, table_view_name, 
                          json.dumps(field_row), change_reason])
            
            logger.info(f"Version saved: {version_id}")
            return version_id
            
    except Exception as e:
        logger.error(f"Failed to save version: {e}")
        return None


def get_version_history(
    system: Optional[str] = None,
    table_view_name: Optional[str] = None,
    limit: int = 50
):
    """
    查询版本历史
    
    参数:
      system: 系统名过滤
      table_view_name: 表名过滤
      limit: 返回记录数限制
      
    返回:
      版本历史列表
    """
    try:
        with get_db_connection(read_only=True) as con:
            where_conditions = []
            params = []
            
            if system:
                where_conditions.append("system = ?")
                params.append(system)
            
            if table_view_name:
                where_conditions.append("table_view_name = ?")
                params.append(table_view_name)
            
            where_clause = " AND ".join(where_conditions) if where_conditions else "1=1"
            params.append(limit)
            
            query = f"""
                SELECT * FROM hub_version_history 
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ?
            """
            
            df = con.execute(query, params).df()
            return df.to_dict(orient="records")
            
    except Exception as e:
        logger.error(f"Failed to query version history: {e}")
        return []


def get_version_detail(version_id: str):
    """
    获取特定版本的详细数据
    
    参数:
      version_id: 版本 ID
      
    返回:
      版本详细信息（包含表和字段数据）
    """
    try:
        with get_db_connection(read_only=True) as con:
            df = con.execute(
                "SELECT * FROM hub_version_history WHERE version_id = ?",
                [version_id]
            ).df()
            
            if df.empty:
                return None
            
            # 按记录类型分组
            tables = []
            fields = []
            
            for _, row in df.iterrows():
                data = json.loads(row['data_json'])
                if row['record_type'] == 'TABLE':
                    tables.append(data)
                elif row['record_type'] == 'FIELD':
                    fields.append(data)
            
            return {
                "version_id": version_id,
                "timestamp": df.iloc[0]['timestamp'],
                "username": df.iloc[0]['username'],
                "system": df.iloc[0]['system'],
                "table_view_name": df.iloc[0]['table_view_name'],
                "change_reason": df.iloc[0]['change_reason'],
                "tables": tables,
                "fields": fields
            }
            
    except Exception as e:
        logger.error(f"Failed to get version detail: {e}")
        return None