import pandas as pd
import logging

logger = logging.getLogger("BEA-DataHub.Services")

def find_target_sheet(sheet_names, keywords):
    """
    在 Excel 的 Sheet 名称中查找包含指定关键词的 Sheet
    
    参数:
      sheet_names: 所有 Sheet 名称列表
      keywords: 关键词列表（优先匹配）
      
    返回:
      找到的 Sheet 名称
      
    抛出:
      ValueError: 未找到匹配的 Sheet
    """
    for name in sheet_names:
        name_clean = name.lower().replace(' ', '').replace('-', '').replace('_', '')
        for kw in keywords:
            if kw.lower().replace(' ', '').replace('-', '').replace('_', '') in name_clean:
                return name
    raise ValueError(f"Missing required Sheet. Keywords: {keywords}")


def autodetect_header_and_read(xl, sheet_name, anchors, max_scan_rows=15):
    """
    自动探测表头行位置并读取 Excel Sheet
    
    参数:
      xl: pd.ExcelFile 对象
      sheet_name: Sheet 名称
      anchors: 表头特征关键词集合（用于匹配表头行）
      max_scan_rows: 最多扫描的行数
      
    返回:
      pd.DataFrame: 读取的 DataFrame（已设置正确的 header）
      
    抛出:
      ValueError: 无法自动探测到表头
    """
    preview_df = pd.read_excel(xl, sheet_name=sheet_name, header=None, nrows=max_scan_rows)
    best_row_idx, max_match_count = None, 0
    
    for idx, row in preview_df.iterrows():
        cells_clean = {str(cell).strip().lower().replace('_', '').replace(' ', '') for cell in row if pd.notna(cell)}
        matches = len(cells_clean.intersection(anchors))
        if matches > max_match_count:
            max_match_count, best_row_idx = matches, idx
    
    if best_row_idx is None or max_match_count < 3:
        raise ValueError(f"Failed to auto-detect header in sheet '{sheet_name}'.")
    
    return pd.read_excel(xl, sheet_name=sheet_name, header=best_row_idx)


def adaptive_metadata_cleanse(df, standard_cols, primary_col):
    """
    清洗和标准化 DataFrame 数据
    
    参数:
      df: 原始 DataFrame
      standard_cols: 标准列名列表
      primary_col: 主键列名（用于验证）
      
    返回:
      pd.DataFrame: 清洗后的 DataFrame（只包含 standard_cols）
      
    抛出:
      ValueError: 缺少主键列
    """
    if df.empty: 
        return pd.DataFrame(columns=standard_cols)
    
    # 标准化列名：去除空白、换行符，转小写，用下划线替代空格
    df.columns = [str(col).strip().lower().replace('\n', '').replace(' ', '_') for col in df.columns]
    
    # 验证主键列存在
    if primary_col not in df.columns: 
        raise ValueError(f"Missing Primary Column '{primary_col}'")
    
    # 移除主键为空的行
    df = df.dropna(subset=[primary_col])
    df = df[df[primary_col].astype(str).str.strip() != '']
    df = df[df[primary_col].astype(str).str.lower() != 'nan']
    
    # 填充缺失的列为空字符串
    for col in standard_cols:
        if col not in df.columns: 
            df[col] = ""
    
    # 只保留标准列，并转换为字符串
    result = df[standard_cols].astype(str).fillna("")
    
    # 清理数据：移除浮点数后缀、替换 nan 字符串
    result = result.replace(r'\.0$', '', regex=True)
    result = result.replace('nan', '')
    
    return result