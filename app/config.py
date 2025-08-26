import os
from dotenv import load_dotenv; load_dotenv()
from pydantic import BaseModel, Field
class Settings(BaseModel):
    bot_token: str = Field(default_factory=lambda: os.getenv("BOT_TOKEN",""))
    admin_ids: list[int] = Field(default_factory=lambda: [int(x) for x in os.getenv("ADMIN_IDS","0").split(",") if x.strip().isdigit()])
    database_url: str = Field(default_factory=lambda: os.getenv("DATABASE_URL","sqlite+aiosqlite:///bot.db"))
    pay_channel: str = Field(default_factory=lambda: os.getenv("PAY_CHANNEL",""))
    syriatel_number: str = Field(default_factory=lambda: os.getenv("SYRIATEL_NUMBER",""))
    alfaore_api_base: str = Field(default_factory=lambda: os.getenv("ALFAORE_API_BASE",""))
    alfaore_api_token: str = Field(default_factory=lambda: os.getenv("ALFAORE_API_TOKEN",""))
settings = Settings()
