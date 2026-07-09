import os
import sys
import logging
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# 引入重构后的模块
from backend.config import settings
from backend.database import init_db
from backend.api import upload_router, catalog_router, dashboard_router

# 配置日志
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
logger = logging.getLogger("BEA-DataHub")

# 创建 FastAPI 应用
app = FastAPI(
    title="BEA DataHub Enterprise", 
    version="2.1",
    description="企业级数据字典元数据管理平台"
)

# 初始化数据库
init_db()

# ==========================================
# 静态文件适配 (兼容 PyInstaller 打包路径)
# ==========================================
def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

STATIC_DIR = get_resource_path("static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ==========================================
# 注册 API 路由
# ==========================================
app.include_router(upload_router.router, prefix="/api", tags=["Upload"])
app.include_router(catalog_router.router, prefix="/api", tags=["Catalog"])
app.include_router(dashboard_router.router, prefix="/api", tags=["Dashboard"])

# ==========================================
# 根路由: 服务首页
# ==========================================
@app.get("/")
def serve_home():
    """返回应用首页"""
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

# ==========================================
# 健康检查端点
# ==========================================
@app.get("/health")
def health_check():
    """健康检查端点，用于监控服务状态"""
    return {
        "status": "healthy",
        "app_mode": settings.APP_MODE,
        "version": "2.1"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="info")