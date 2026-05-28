"""Pydantic schemas for API request/response models."""
from pydantic import BaseModel, Field
from typing import Optional


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProtectResponse(BaseModel):
    status: str = "success"
    watermark_metrics: dict
    ai_analysis: dict
    ipfs: dict
    blockchain: dict


class VerifyResponse(BaseModel):
    cid: str
    exists: bool
    owner: Optional[str] = None
    watermarkHash: Optional[str] = None
    timestamp: Optional[int] = None


class RegisterRequest(BaseModel):
    cid: str = Field(..., min_length=1)
    watermarkHash: str = Field(..., min_length=64, max_length=64)
    timestamp: Optional[int] = None


class HealthResponse(BaseModel):
    status: str
    blockchain_connected: bool
    version: str = "1.0.0"
