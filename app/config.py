"""应用配置模块"""
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    """应用配置"""

    # 应用信息
    APP_NAME: str = "Sub Manager One"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = "sqlite:///./data/subscriptions.db"

    # 服务器
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # 定时任务
    UPDATE_INTERVAL_MINUTES: int = 30
    REQUEST_TIMEOUT_SECONDS: int = 10

    # 路径
    BASE_DIR: Path = Path(__file__).parent.parent
    DATA_DIR: Path = BASE_DIR / "data"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()

# 确保数据目录存在
settings.DATA_DIR.mkdir(exist_ok=True)
