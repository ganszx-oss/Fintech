from fastapi import APIRouter
from backend.database import get_db_connection
import logging

logger = logging.getLogger("BEA-DataHub.Dashboard")
router = APIRouter()

@router.get("/dashboard/stats")
def get_dashboard_stats():
    """
    获取仪表盘统计数据
    
    返回:
      totalTables: 总表数
      totalFields: 总字段数
      zones: Zone 分布饼图数据
      frequencies: 更新频率柱图数据
      sources: 源系统排名
      stewards: 数据管家排行榜
    """
    try:
        with get_db_connection(read_only=True) as con:
            # 排除脏数据的通用条件
            base_filter = "system NOT ILIKE '%mandatory%' AND system NOT ILIKE '%optional%'"

            # 1. 总数统计
            total_tables = con.execute(f"SELECT COUNT(*) FROM hub_tables WHERE {base_filter}").fetchone()[0]
            total_fields = con.execute(f"SELECT COUNT(*) FROM hub_fields WHERE {base_filter}").fetchone()[0]

            # 2. Zone 圆饼图数据
            zone_df = con.execute(
                f"SELECT UPPER(REPLACE(data_zone, ' ZONE', '')) as name, COUNT(*) as value "
                f"FROM hub_tables WHERE {base_filter} AND data_zone != '' "
                f"GROUP BY name ORDER BY value DESC"
            ).df()

            # 3. 更新频率长条图 (Top 4)
            freq_df = con.execute(
                f"SELECT COALESCE(frequency, 'Unknown') as name, COUNT(*) as value "
                f"FROM hub_tables WHERE {base_filter} AND frequency != '' "
                f"GROUP BY name ORDER BY value DESC LIMIT 4"
            ).df()

            # 4. 来源系统横向长条图 (Top 4)
            source_df = con.execute(
                f"SELECT COALESCE(trust_source_system, 'Unknown') as name, COUNT(*) as value "
                f"FROM hub_tables WHERE {base_filter} AND trust_source_system != '' AND trust_source_system != 'N/A' "
                f"GROUP BY name ORDER BY value DESC LIMIT 4"
            ).df()

            # 5. 数据管家排行榜 (Last Modified By 出现次数, Top 4)
            steward_df = con.execute(
                f"SELECT last_update_by as name, COUNT(*) as commits "
                f"FROM hub_tables WHERE {base_filter} AND last_update_by != '' "
                f"GROUP BY last_update_by ORDER BY commits DESC LIMIT 4"
            ).df()

            return {
                "totalTables": total_tables,
                "totalFields": total_fields,
                "zones": zone_df.to_dict(orient="records"),
                "frequencies": freq_df.to_dict(orient="records"),
                "sources": source_df.to_dict(orient="records"),
                "stewards": steward_df.to_dict(orient="records")
            }
    except Exception as e:
        logger.error(f"Dashboard Stats API Error: {e}")
        return {
            "totalTables": 0,
            "totalFields": 0,
            "zones": [],
            "frequencies": [],
            "sources": [],
            "stewards": []
        }