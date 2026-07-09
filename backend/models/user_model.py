from pydantic import BaseModel
from typing import Optional
from enum import Enum


class RoleType(str, Enum):
    """角色枚举"""
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"
    VIEWER = "VIEWER"


class User(BaseModel):
    """用户模型"""
    username: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    role: RoleType
    is_active: bool = True


class UserRole(BaseModel):
    """用户角色映射模型"""
    username: str
    role: RoleType


class LoginRequest(BaseModel):
    """登录请求模型"""
    username: str
    password: str


class LoginResponse(BaseModel):
    """登录响应模型"""
    success: bool
    token: Optional[str] = None
    user: Optional[User] = None
    message: str