from fastapi import APIRouter, HTTPException, Query, Header
from backend.database import get_db_connection
from backend.services.audit_service import AuditAction, log_audit
import logging

logger = logging.getLogger("BEA-DataHub.Catalog")
router = APIRouter()

@router.get("/tree")
def get_navigation_tree(x_username: str = Header("anonymous")):
    """
    获取左侧目录树结构
    
    返回格式: {"tree": {system: {zone: [table1, table2, ...]}}}
    """
    try:
        with get_db_connection(read_only=True) as con:
             df = con.execute("SELECT DISTINCT system, data_zone, table_view_name FROM hub_tables").df()
        log_audit(AuditAction.QUERY_TREE, x_username, {"success": True}, True)
    except Exception as e:
        logger.error(f"Tree API Error: {e}")
        log_audit(AuditAction.QUERY_TREE, x_username, {"success": False}, False, str(e))
        return {"tree": {}}
        
    tree = {}
    for _, row in df.iterrows():
        sys_val = str(row['system']).strip()
        zone = str(row['data_zone']).strip()
        tbl = str(row['table_view_name']).strip()
        
        # 过滤无效数据
        if not sys_val or sys_val.lower() == 'nan' or 'mandatory' in sys_val.lower() or 'optional' in sys_val.lower(): 
            continue
        
        # 清理 Zone 名称
        zone_clean = zone.upper().replace(" ZONE", "").strip()
        if not zone_clean or zone_clean.lower() == 'nan': 
            continue 
            
        # 构建树结构
        if sys_val not in tree: 
            tree[sys_val] = {}
        if zone_clean not in tree[sys_val]: 
            tree[sys_val][zone_clean] = []
        if tbl not in tree[sys_val][zone_clean]: 
            tree[sys_val][zone_clean].append(tbl)
        
    return {"tree": tree}


@router.get("/tables")
def get_table_details(table_name: str, system: str = Query(...), zone: str = Query(...), x_username: str = Header("anonymous")):
    """
    获取单张表的详细元数据和字段列表
    
    参数:
      table_name: 表名
      system: 系统
      zone: 数据区域 (如 "Silver", "Gold")
    """
    try:
        with get_db_connection(read_only=True) as con:
            zone_pattern = f"{zone}%"
            
            table_meta = con.execute(
                 "SELECT * FROM hub_tables WHERE table_view_name = ? AND system = ? AND data_zone ILIKE ?", 
                [table_name, system, zone_pattern]
            ).df()
            
            fields_meta = con.execute(
                 "SELECT * FROM hub_fields WHERE table_view_name = ? AND system = ? AND data_zone ILIKE ?", 
                [table_name, system, zone_pattern]
            ).df()

            if table_meta.empty:
                log_audit(AuditAction.QUERY_TABLE, x_username, {"table": table_name, "system": system, "zone": zone}, False, "Table not found")
                raise HTTPException(status_code=404, detail="Table not found")

            log_audit(AuditAction.QUERY_TABLE, x_username, {"table": table_name, "system": system, "zone": zone}, True)
            
            return {
                "table": table_meta.fillna("").to_dict(orient="records")[0],
                "fields": fields_meta.fillna("").to_dict(orient="records")
            }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching table {table_name}: {e}")
        log_audit(AuditAction.QUERY_TABLE, x_username, {"table": table_name, "system": system, "zone": zone}, False, str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve table details")


@router.get("/fields")
def search_fields_api(q: str = Query(...), x_username: str = Header("anonymous")):
    """
    顶部全局模糊搜索
    
    参数:
      q: 搜索关键词（匹配表名、字段名、字段描述）
      
    返回: 最多 100 条匹配结果
    """
    try:
        with get_db_connection(read_only=True) as con:
            pattern = f"%{q}%"
            df = con.execute("""
                SELECT DISTINCT system, data_zone, table_view_name, table_view_field_name, table_view_field_short_description
                FROM hub_fields 
                WHERE table_view_field_name ILIKE ? OR table_view_field_short_description ILIKE ? OR table_view_name ILIKE ?
                LIMIT 100
            """, [pattern, pattern, pattern]).df()
            
            log_audit(AuditAction.SEARCH_FIELDS, x_username, {"query": q, "results_count": len(df)}, True)
            return {"fields": df.fillna("").to_dict(orient="records")}
    except Exception as e:
        logger.error(f"Error searching fields: {e}")
        log_audit(AuditAction.SEARCH_FIELDS, x_username, {"query": q}, False, str(e))
        return {"fields": []}


@router.get("/ai/schema-prompt")
def get_schema_for_ai(table_name: str, system: str, zone: str, x_username: str = Header("anonymous")):
    """
    生成 AI 友好的 DDL/Prompt 格式
    
    用于将表结构传递给 LLM 生成 SQL 或其他任务
    """
    try:
        with get_db_connection(read_only=True) as con:
            zone_pattern = f"{zone}%"
            fields = con.execute(
                "SELECT table_view_field_name, data_type, table_view_field_short_description FROM hub_fields WHERE table_view_name = ? AND system = ? AND data_zone ILIKE ?", 
                [table_name, system, zone_pattern]
            ).df()
            
            # 拼接成 AI 最易理解的 Pseudo-DDL
            prompt_parts = [f"Table: {table_name}", f"System: {system} | Zone: {zone}", "Columns:"]
            for _, row in fields.iterrows():
                desc = row['table_view_field_short_description'] or "No description"
                prompt_parts.append(f"  - {row['table_view_field_name']} ({row['data_type'] or 'VARCHAR'}) : {desc}")
                
            log_audit(AuditAction.AI_SCHEMA, x_username, {"table": table_name, "system": system, "zone": zone}, True)
            return {"markdown_schema": "\n".join(prompt_parts)}
    except Exception as e:
        logger.error(f"Error generating AI schema for {table_name}: {e}")
        log_audit(AuditAction.AI_SCHEMA, x_username, {"table": table_name, "system": system, "zone": zone}, False, str(e))
        raise HTTPException(status_code=500, detail="Failed to generate schema prompt")
