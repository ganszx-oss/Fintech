import logging
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from enum import Enum
from backend.database import get_db_connection

logger = logging.getLogger("BEA-DataHub.Audit")


class AuditAction(str, Enum):
    """审计动作类型"""
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    UPLOAD = "UPLOAD"
    QUERY_TREE = "QUERY_TREE"
    QUERY_TABLE = "QUERY_TABLE"
    SEARCH_FIELDS = "SEARCH_FIELDS"
    VIEW_DASHBOARD = "VIEW_DASHBOARD"
    AI_SCHEMA = "AI_SCHEMA"


def log_audit(
    action: AuditAction,
    username: str,
    details: Optional[Dict[str, Any]] = None,
    success: bool = True,
    error_message: Optional[str] = None
):
    """
    记录审计日志
    
    参数:
      action: 动作类型
      username: 用户名（可为匿名 "anonymous"）
      details: 详细信息字典
      success: 操作是否成功
      error_message: 错误信息（失败时）
    """
    try:
        details_json = json.dumps(details) if details else "{}"
        timestamp = datetime.now().isoformat()
        log_id = str(uuid.uuid4())
        
        with get_db_connection(read_only=False) as con:
            con.execute("""
                INSERT INTO hub_audit_log 
                (id, timestamp, action, username, details, success, error_message, ip_address)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [log_id, timestamp, action.value, username, details_json, success, error_message, "127.0.0.1"])
            
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")


def get_audit_logs(
    username: Optional[str] = None,
    action: Optional[AuditAction] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 100
):
    """
    查询审计日志
    
    参数:
      username: 用户名过滤
      action: 动作类型过滤
      start_date: 开始日期 (ISO 格式)
      end_date: 结束日期 (ISO 格式)
      limit: 返回记录数限制
      
    返回:
      审计日志列表
    """
    try:
        with get_db_connection(read_only=True) as con:
            where_conditions = []
            params = []
            
            if username:
                where_conditions.append("username = ?")
                params.append(username)
            
            if action:
                where_conditions.append("action = ?")
                params.append(action.value)
            
            if start_date:
                where_conditions.append("timestamp >= ?")
                params.append(start_date)
            
            if end_date:
                where_conditions.append("timestamp <= ?")
                params.append(end_date)
            
            where_clause = " AND ".join(where_conditions) if where_conditions else "1=1"
            params.append(limit)
            
            query = f"""
                SELECT * FROM hub_audit_log 
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ?
            """
            
            df = con.execute(query, params).df()
            return df.to_dict(orient="records")
            
    except Exception as e:
        logger.error(f"Failed to query audit logs: {e}")
        return []