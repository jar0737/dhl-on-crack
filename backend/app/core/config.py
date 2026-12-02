from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://tracker_user:tracker_password@localhost:5432/package_tracker"
    cors_origins: list[str] = ["http://localhost:5173"]
    # Auto-simulation: seconds between steps, and whether it starts running with the server.
    simulation_interval_seconds: float = 2.0
    simulation_autostart: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
