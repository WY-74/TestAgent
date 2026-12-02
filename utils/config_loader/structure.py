"""
Do not modify manually.
The config structure will be rewritten from config.ini when you set rewrite_config_structure = true in the config.ini.
"""

from pydantic import BaseModel


class Settings(BaseModel):
    rewrite_config_structure: bool = False


class Agent(BaseModel):
    max_toolcall_rounds: int = 40


class Config(BaseModel):
    settings: Settings = Settings()
    agent: Agent = Agent()
