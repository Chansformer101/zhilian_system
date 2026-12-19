from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / '.env'


class Settings(BaseSettings):
    DB_USER: str
    DB_PWD: str
    DB_HOST: str
    DB_PORT: int
    DB_NAME: str
    DB_CHARSET: str
    DB_URL: str
    # 自然语言查询使用独立只读账号，不复用上面的读写账号。
    AI_DB_USER: str = ""
    AI_DB_PASSWORD: str = ""
    # 模型密钥只放在 .env，默认空字符串，避免写进代码。
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    model_config = SettingsConfigDict(env_file=ENV_FILE)


settings = Settings()

