from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Header
from backend.config import settings
from backend.database import get_db_connection
from backend.excel_utils import find_target_sheet, autodetect_header_and_read, adaptive_metadata_cleanse
from backend.services.audit_service import AuditAction, log_audit
from backend.services.version_service import save_version
import pandas as pd
import io
import logging

logger = logging.getLogger("BEA-DataHub.Upload")
router = APIRouter()

# 定义列名常量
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

def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    """验证 API Key，防止未授权上传"""
    if x_api_key != settings.API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid API Key")

@router.post("/upload", dependencies=[Depends(verify_api_key)])
async def upload_excel(file: UploadFile = File(...), x_username: str = Header("anonymous")):
    """
    上传 Excel 数据字典文件，解析并增量覆盖数据库
    
    请求头需包含: 
      - X-API-Key: {API_SECRET_KEY}
      - X-Username: {username} (可选，默认为 "anonymous")
    """
    username = x_username or "anonymous"
    
    if settings.IS_READ_ONLY:
        log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, "Read-only mode")
        raise HTTPException(status_code=403, detail="Read-only mode: Cannot modify database")
    
    if not file.filename.endswith(('.xlsx', '.xls')):
        log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, "Invalid file format")
        raise HTTPException(status_code=400, detail="Invalid file format. Only .xlsx and .xls files are supported")
    
    try:
        contents = await file.read()
        xl = pd.ExcelFile(io.BytesIO(contents))
        
        # 解析表定义 Sheet
        t_sheet = find_target_sheet(xl.sheet_names, ['tableview'])
        df_tables = adaptive_metadata_cleanse(
            autodetect_header_and_read(xl, t_sheet, {'system', 'datazone', 'tableviewname'}), 
            TABLE_COLS, 
            'table_view_name'
        )
        
        # 解析字段定义 Sheet
        f_sheet = find_target_sheet(xl.sheet_names, ['datafield', 'fielddict'])
        df_fields = adaptive_metadata_cleanse(
            autodetect_header_and_read(xl, f_sheet, {'system', 'tableviewname', 'tableviewfieldname'}), 
            FIELD_COLS, 
            'table_view_field_name'
        )

        # 提取唯一的目标表（System + Table_Name）
        unique_targets = set()
        if not df_tables.empty:
            unique_targets.update(zip(df_tables['system'], df_tables['table_view_name']))
        if not df_fields.empty:
            unique_targets.update(zip(df_fields['system'], df_fields['table_view_name']))

        if not unique_targets:
            log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, "No valid tables found")
            raise HTTPException(status_code=400, detail="No valid 'system' and 'table_view_name' found in Excel file")

        # 增量覆盖：先备份旧数据，再删除旧数据，插入新数据
        with get_db_connection(read_only=False) as con:
            con.execute("BEGIN TRANSACTION")
            try:
                for sys_val, tbl_val in unique_targets:
                    # 备份旧数据到版本历史
                    old_tables = con.execute(
                        "SELECT * FROM hub_tables WHERE system = ? AND table_view_name = ?",
                        [sys_val, tbl_val]
                    ).df()
                    old_fields = con.execute(
                        "SELECT * FROM hub_fields WHERE system = ? AND table_view_name = ?",
                        [sys_val, tbl_val]
                    ).df()
                    
                    if not old_tables.empty or not old_fields.empty:
                        save_version(
                            username=username,
                            system=sys_val,
                            table_view_name=tbl_val,
                            old_tables=old_tables.to_dict(orient="records") if not old_tables.empty else None,
                            old_fields=old_fields.to_dict(orient="records") if not old_fields.empty else None,
                            change_reason=f"Excel upload: {file.filename}"
                        )
                    
                    # 删除旧数据
                    con.execute("DELETE FROM hub_tables WHERE system = ? AND table_view_name = ?", [sys_val, tbl_val])
                    con.execute("DELETE FROM hub_fields WHERE system = ? AND table_view_name = ?", [sys_val, tbl_val])
                
                # 插入新数据
                if not df_tables.empty:
                    con.execute("INSERT INTO hub_tables SELECT * FROM df_tables")
                if not df_fields.empty:
                    con.execute("INSERT INTO hub_fields SELECT * FROM df_fields")
                
                con.execute("COMMIT")
            except Exception as e:
                con.execute("ROLLBACK")
                logger.error(f"Database transaction failed: {e}")
                log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, str(e))
                raise HTTPException(status_code=500, detail="Database operation failed")
        
        updated_tables = [t[1] for t in unique_targets]
        logger.info(f"Upload success: {file.filename}, tables refreshed: {updated_tables}")
        
        log_audit(AuditAction.UPLOAD, username, {
            "file": file.filename,
            "tables_refreshed": updated_tables,
            "tables_count": len(updated_tables)
        }, True)
        
        return {"status": "success", "file": file.filename, "tables_refreshed": updated_tables}
    
    except ValueError as e:
        # Excel 解析错误
        logger.error(f"Excel parsing error in {file.filename}: {e}")
        log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, "Invalid Excel structure")
        raise HTTPException(status_code=400, detail="Invalid Excel file format or structure")
    
    except HTTPException:
        raise
    except Exception as e:
        # 其他未预期错误
        logger.error(f"Unexpected error in {file.filename}: {e}", exc_info=True)
        log_audit(AuditAction.UPLOAD, username, {"file": file.filename}, False, "Internal error")
        raise HTTPException(status_code=500, detail="Internal server error during file processing")