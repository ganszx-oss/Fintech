import duckdb
import logging
import threading
from contextlib import contextmanager
from .config import settings

logger = logging.getLogger("BEA-DataHub.DB")

# 写操作专用锁，读操作无需加锁（DuckDB 支持多线程并发读）
write_lock = threading.Lock()

TABLE_COLS = [
    'system', 'project_name', 'data_zone', 'data_mart', 'data_domain', 'data_owner', 
    'table_view', 'table_view_name', 'table_view_short_description', 'table_view_long_description', 
    'pii_indicator', 'pci_indicator', 'trust_source_system', 'frequency', 'table_view_status', 
    'history_preservation', 'retention_period', 'last_update_date', 'last_update_by', 'remarks'
]

FIELD_COLS = [
    'system', 'project_name', 'data_zone', 'data_mart', 'data_domain', 'data_owner', 
    'table_view_name', 'table_view_field_name', 'table_view_field_short_description', 
    'table_view_field_detail_description', 'data_type', 'pii_flag', 'pci_flag', 'data_classification', 
    'primary_key_indicator', 'clustering_key_indicator', 'partition_key_indicator', 'partition_by', 
    'possible_value', 'mandatory_field_flag', 'trust_source_system', 'mtb_derived_indicator', 
    'mtb_derivation_formula', 'last_update_date', 'last_update_by', 'remarks'
]

@contextmanager
def get_db_connection(read_only=True):
    """
    获取数据库连接
    
    参数:
      read_only: 是否只读模式。只读模式下无需加锁，支持并发。
      
    注意:
      写操作会自动获取 write_lock，确保只有一个写操作同时执行。
    """
    con = None
    acquired_lock = False
    
    try:
        if not read_only:
            write_lock.acquire()
            acquired_lock = True
            
        # con = duckdb.connect(settings.DB_PATH, read_only=read_only)
        con = duckdb.connect(settings.DB_PATH)
        yield con
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        raise
    finally:
        if con:
            con.close()
        if acquired_lock:
            write_lock.release()


def init_db():
    """初始化数据库表结构"""
    if settings.IS_READ_ONLY:
        logger.info("Read-only mode: Skipping database initialization")
        return
    
    try:
        with get_db_connection(read_only=False) as con:
            # 核心表
            con.execute("CREATE TABLE IF NOT EXISTS hub_tables (" + ", ".join([f"{col} VARCHAR" for col in TABLE_COLS]) + ")")
            con.execute("CREATE TABLE IF NOT EXISTS hub_fields (" + ", ".join([f"{col} VARCHAR" for col in FIELD_COLS]) + ")")
            
            # 审计日志表
            con.execute("""
                CREATE TABLE IF NOT EXISTS hub_audit_log (
                    id VARCHAR NOT NULL,
                    timestamp VARCHAR NOT NULL,
                    action VARCHAR NOT NULL,
                    username VARCHAR NOT NULL,
                    details TEXT,
                    success BOOLEAN DEFAULT TRUE,
                    error_message TEXT,
                    ip_address VARCHAR,
                    PRIMARY KEY (id)
                )
            """)
            
            # 版本历史表
            con.execute("""
                CREATE TABLE IF NOT EXISTS hub_version_history (
                    id VARCHAR NOT NULL,
                    version_id VARCHAR NOT NULL UNIQUE,
                    timestamp VARCHAR NOT NULL,
                    username VARCHAR NOT NULL,
                    system VARCHAR NOT NULL,
                    table_view_name VARCHAR NOT NULL,
                    record_type VARCHAR NOT NULL,
                    data_json TEXT NOT NULL,
                    change_reason VARCHAR,
                    PRIMARY KEY (id)
                )
            """)
            
            # 用户表
            con.execute("""
                CREATE TABLE IF NOT EXISTS hub_users (
                    username VARCHAR PRIMARY KEY,
                    full_name VARCHAR,
                    email VARCHAR,
                    password_hash VARCHAR NOT NULL,
                    role VARCHAR NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at VARCHAR NOT NULL
                )
            """)
            
            logger.info("Database schemas initialized successfully.")
    except Exception as e:
        logger.error(f"DB Init failed: {e}")
        raise
