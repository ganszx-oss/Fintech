import os
import time
import sys
import pandas as pd
from datetime import datetime

# 设置控制台编码为 UTF-8
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter("utf-8")(sys.stderr.buffer, 'strict')

# ==========================================
# 配置參數
# ==========================================
# Excel 來源資料夾（可選：本地或網絡共享）
# SHARED_EXCEL_DIR = r"\\HKNASMC01\CROSS Department\C360-Project\Data Lake Project\BEA\CRM\BEA_DataHub\excel_sources_backup"
SHARED_EXCEL_DIR = r"D:\01_Projects\02 - BEA Easy Data(Onpermise) - BackupVersion\excel_sources_backup"

# 增量檢測緩存文件
LAST_SYNC_CACHE = ".last_sync.cache"

# ==========================================
# 核心引擎：直接數據庫批量導入（跳過 HTTP）
# ==========================================
def parse_excel_file(filepath):
    """
    解析 Excel 文件，返回表和字段的 DataFrame
    
    返回: (df_tables, df_fields) 或 None if failed
    """
    try:
        from backend.excel_utils import (
            find_target_sheet, 
            autodetect_header_and_read, 
            adaptive_metadata_cleanse
        )
        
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
        
        xl = pd.ExcelFile(filepath)
        
        # 解析表定義 Sheet
        t_sheet = find_target_sheet(xl.sheet_names, ['tableview'])
        df_tables = adaptive_metadata_cleanse(
            autodetect_header_and_read(xl, t_sheet, {'system', 'datazone', 'tableviewname'}), 
            TABLE_COLS, 
            'table_view_name'
        )
        
        # 解析字段定義 Sheet
        f_sheet = find_target_sheet(xl.sheet_names, ['datafield', 'fielddict'])
        df_fields = adaptive_metadata_cleanse(
            autodetect_header_and_read(xl, f_sheet, {'system', 'tableviewname', 'tableviewfieldname'}), 
            FIELD_COLS, 
            'table_view_field_name'
        )
        
        return df_tables, df_fields
        
    except Exception as e:
        print(f"  解析錯誤: {str(e)}")
        return None, None


def batch_sync_fast(incremental=True):
    """
    批量同步主程式（高性能版本）
    
    参数:
      incremental: 是否啟用增量檢測（跳過未修改文件）
    """
    print("="*60)
    print(" BEA DataHub - 高性能批量同步引擎 (直連數據庫模式)")
    print("="*60)
    
    if not os.path.exists(SHARED_EXCEL_DIR):
        print(f"❌ 錯誤: 找不到共享文件夾！\n請檢查路徑: {SHARED_EXCEL_DIR}")
        return

    # 讀取增量檢測緩存
    last_sync_times = {}
    if incremental and os.path.exists(LAST_SYNC_CACHE):
        with open(LAST_SYNC_CACHE, 'r', encoding='utf-8') as f:
            for line in f:
                if ':' in line:
                    filename, mtime = line.strip().split(':')
                    last_sync_times[filename] = float(mtime)

    # 動態讀取並過濾
    excel_files = [
        f for f in os.listdir(SHARED_EXCEL_DIR) 
        if f.endswith(('.xlsx', '.xls')) and not f.startswith('~$')
    ]
    
    if not excel_files:
        print(f"⚠️ 在目錄中沒有找到任何有效的 Excel 文件。")
        return

    # 增量檢測：過濾未修改的文件
    files_to_process = []
    skipped_count = 0
    
    for filename in excel_files:
        filepath = os.path.join(SHARED_EXCEL_DIR, filename)
        current_mtime = os.path.getmtime(filepath)
        
        if incremental and filename in last_sync_times:
            if abs(current_mtime - last_sync_times[filename]) < 1.0:  # 修改時間無變化
                skipped_count += 1
                continue
        
        files_to_process.append((filename, filepath, current_mtime))
    
    print(f"發現 {len(excel_files)} 個 Excel 字典")
    if incremental and skipped_count > 0:
        print(f"📋 增量檢測：跳過 {skipped_count} 個未修改文件，僅處理 {len(files_to_process)} 個文件")
    print(f"開始批量導入...\n")
    
    if not files_to_process:
        print("✅ 所有文件已是最新，無需同步！")
        return

    # 批量收集所有數據
    all_tables = []
    all_fields = []
    failed_files = []
    total_tables_count = 0
    
    start_time = time.time()

    # 第一階段：並行解析所有 Excel 文件
    print("📊 階段 1/3: 解析 Excel 文件...")
    parse_start = time.time()
    
    for filename, filepath, mtime in files_to_process:
        print(f"  解析: {filename} ...", end=" ")
        
        df_tables, df_fields = parse_excel_file(filepath)
        
        if df_tables is None or df_fields is None:
            print("❌ 失敗")
            failed_files.append(filename)
            continue
        
        if df_tables.empty and df_fields.empty:
            print("⚠️ 空文件")
            continue
        
        # 收集目標表（用於增量覆蓋）
        unique_targets = set()
        if not df_tables.empty:
            unique_targets.update(zip(df_tables['system'], df_tables['table_view_name']))
            all_tables.append(df_tables)
        if not df_fields.empty:
            unique_targets.update(zip(df_fields['system'], df_fields['table_view_name']))
            all_fields.append(df_fields)
        
        print(f"✅ ({len(unique_targets)} 表)")
        total_tables_count += len(unique_targets)

    parse_time = time.time() - parse_start
    print(f"✅ 解析完成！耗時: {round(parse_time, 2)} 秒，處理 {total_tables_count} 個表\n")

    if not all_tables and not all_fields:
        print("❌ 沒有有效數據可導入")
        return

    # 第二階段：批量數據庫操作（單次事務）
    print("💾 階段 2/3: 批量寫入數據庫...")
    db_start = time.time()
    
    try:
        from backend.database import get_db_connection
        from backend.services.version_service import save_version
        from backend.services.audit_service import log_audit, AuditAction
        
        username = "batch_sync"
        
        # 合併所有 DataFrame
        merged_tables = pd.concat(all_tables, ignore_index=True) if all_tables else pd.DataFrame()
        merged_fields = pd.concat(all_fields, ignore_index=True) if all_fields else pd.DataFrame()
        
        # 提取所有唯一目標表
        all_unique_targets = set()
        if not merged_tables.empty:
            all_unique_targets.update(zip(merged_tables['system'], merged_tables['table_view_name']))
        if not merged_fields.empty:
            all_unique_targets.update(zip(merged_fields['system'], merged_fields['table_view_name']))
        
        with get_db_connection(read_only=False) as con:
            con.execute("BEGIN TRANSACTION")
            
            try:
                # 批量備份和刪除
                for sys_val, tbl_val in all_unique_targets:
                    # 備份舊數據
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
                            change_reason="Batch sync from Excel files"
                        )
                    
                    # 刪除舊數據
                    con.execute("DELETE FROM hub_tables WHERE system = ? AND table_view_name = ?", [sys_val, tbl_val])
                    con.execute("DELETE FROM hub_fields WHERE system = ? AND table_view_name = ?", [sys_val, tbl_val])
                
                # 批量插入新數據
                if not merged_tables.empty:
                    con.execute("INSERT INTO hub_tables SELECT * FROM merged_tables")
                if not merged_fields.empty:
                    con.execute("INSERT INTO hub_fields SELECT * FROM merged_fields")
                
                con.execute("COMMIT")
                
            except Exception as e:
                con.execute("ROLLBACK")
                raise e
        
        db_time = time.time() - db_start
        print(f"✅ 數據庫寫入完成！耗時: {round(db_time, 2)} 秒\n")
        
        # 第三階段：單次審計日誌
        print("📝 階段 3/3: 記錄審計日誌...")
        log_audit(
            AuditAction.UPLOAD,
            username,
            {
                "mode": "batch_sync",
                "files_processed": len(files_to_process),
                "tables_refreshed": list(all_unique_targets),
                "total_tables": len(all_unique_targets)
            },
            True
        )
        print("✅ 審計日誌已記錄\n")
        
        # 更新緩存文件
        if incremental:
            with open(LAST_SYNC_CACHE, 'w', encoding='utf-8') as f:
                for filename, _, mtime in files_to_process:
                    f.write(f"{filename}:{mtime}\n")
        
        # 總結
        total_time = time.time() - start_time
        success_count = len(files_to_process) - len(failed_files)
        
        print("="*60)
        print(f"🎉 批量同步完成！總耗時: {round(total_time, 2)} 秒")
        print(f"   解析: {round(parse_time, 2)} 秒 ({round(parse_time/total_time*100)}%)")
        print(f"   數據庫: {round(db_time, 2)} 秒 ({round(db_time/total_time*100)}%)")
        print(f"   審計: {round(total_time - parse_time - db_time, 2)} 秒")
        print(f"✅ 成功刷新: {success_count} 個文件 ({total_tables_count} 個表)")
        if failed_files:
            print(f"❌ 失敗: {len(failed_files)} 個文件")
            for f in failed_files[:5]:  # 只顯示前 5 個
                print(f"   - {f}")
        if skipped_count > 0:
            print(f"📋 跳過: {skipped_count} 個未修改文件")
        print("="*60)
        
    except Exception as e:
        print(f"❌ 批量操作失敗: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # 使用增量檢測（默認）
    batch_sync_fast(incremental=True)
    
    # 如需強制全量同步，運行:
    # batch_sync_fast(incremental=False)