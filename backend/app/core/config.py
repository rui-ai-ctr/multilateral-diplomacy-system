"""运行配置：依次读取环境变量、项目根目录 .env、默认值。"""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    APP_NAME: str = "多边外交视角下国际会议与外交活动管理系统 V3.0"

    # 数据库：优先 DATABASE_URL；其次 MYSQL_HOST；都未配置时使用内置 SQLite 演示库
    DATABASE_URL: str = ""
    MYSQL_HOST: str = ""
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "diplomacy_db"

    JWT_SECRET_KEY: str = "multilateral-diplomacy-dev-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    # 公报解析：密钥一般在“公报解析”页面填写；也可写在 .env（兼容 OpenAI 格式的接口）
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    LLM_BASE_URL: str = "https://api.deepseek.com"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-flash"
    LLM_CONFIG_FILE: str = ""  # 页面勾选“记住密钥”时的保存位置，默认在用户目录

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def database_url(self) -> str | URL:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        if self.MYSQL_HOST:
            return URL.create(
                "mysql+pymysql",
                username=self.MYSQL_USER,
                password=self.MYSQL_PASSWORD,
                host=self.MYSQL_HOST,
                port=self.MYSQL_PORT,
                database=self.MYSQL_DATABASE,
                query={"charset": "utf8mb4"},
            )
        # 沿用新文件名，不覆盖旧版 local_diplomacy.db
        return f"sqlite:///{(BACKEND_DIR / 'local_diplomacy_v3.db').as_posix()}"

    @property
    def is_sqlite(self) -> bool:
        return str(self.database_url).startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
