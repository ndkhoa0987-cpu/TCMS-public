"""Environment configuration shared by API and operations."""
import os
from typing import Literal

from pydantic import BaseModel, Field

TARGETS = {"dev": "TCMS_DEV", "test": "TCMS_TEST", "prod": "TCMS_DB"}


class DatabaseConfig(BaseModel):
    environment: Literal["dev", "test", "prod"]
    database: str = Field(min_length=1)
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    encrypt: Literal["yes", "no"]
    trust_server_certificate: Literal["yes", "no"]

    @classmethod
    def from_environment(cls):
        config = cls(
            environment=os.environ["APP_ENV"],
            database=os.environ["DB_NAME"],
            host=os.environ["DB_HOST"],
            port=os.environ.get("DB_PORT", "1433"),
            encrypt=os.environ.get("DB_ENCRYPT", "yes"),
            trust_server_certificate=os.environ.get("DB_TRUST_SERVER_CERTIFICATE", "no"),
        )
        if TARGETS[config.environment] != config.database:
            raise RuntimeError("Database does not match the TCMS environment")
        if config.environment == "prod" and (
            config.encrypt != "yes" or config.trust_server_certificate != "no"
        ):
            raise RuntimeError("PROD requires encryption and certificate verification")
        return config
