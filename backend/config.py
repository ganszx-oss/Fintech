import os

class Settings:
    # 應用模式
    APP_MODE = os.getenv("APP_MODE", "ADMIN")
    IS_READ_ONLY = (APP_MODE == "USER")
    
    # 路徑配置
    # SHARED_DRIVE_DIR = os.getenv("SHARED_DRIVE_DIR", r"\\HKNASMC01\CROSS Department\C360-Project\Data Lake Project\BEA\CRM\BEA_DataHub")
    SHARED_DRIVE_DIR = os.getenv("SHARED_DRIVE_DIR", r"D:\01_Projects\02 - BEA Easy Data(Onpermise) - BackupVersion")
    
    DB_PATH = os.path.join(SHARED_DRIVE_DIR, "hub_metadata.db")
    
    # 🌟 新增：API 安全密鑰 (防止惡意寫入)
    API_SECRET_KEY = os.getenv("API_SECRET_KEY", "BEA-DATAHUB-TOKEN-2026")
    
    # 🌟 新增：多用户配置
    DEFAULT_ADMIN_USERNAME = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")

settings = Settings()
os.makedirs(settings.SHARED_DRIVE_DIR, exist_ok=True)
