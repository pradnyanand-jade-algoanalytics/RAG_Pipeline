from pydantic_settings import SettingsConfigDict,BaseSettings

class Settings(BaseSettings):
    APP_NAME : str
    GROQ_API_KEY: str
    GROQ_MODEL: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )
    
settings = Settings()