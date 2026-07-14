"""Pydantic 请求/响应模型"""
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


# ========== 分类 ==========
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str = ""

class CategoryOut(BaseModel):
    id: int
    name: str
    description: str
    created_at: datetime
    problem_count: int = 0

    class Config:
        from_attributes = True


# ========== 错题 ==========
class ProblemCreate(BaseModel):
    category_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=200)
    content: str = ""
    answer: str = ""
    my_answer: str = ""
    error_reason: str = ""
    difficulty: int = Field(default=3, ge=1, le=5)
    tags: str = ""

class ProblemOut(BaseModel):
    id: int
    category_id: Optional[int] = None
    title: str
    content: str
    answer: str
    my_answer: str
    error_reason: str
    difficulty: int
    tags: str
    created_at: datetime
    updated_at: datetime
    category_name: str = ""
    next_review_date: Optional[str] = None

    class Config:
        from_attributes = True


# ========== 复习评分 ==========
class ReviewRate(BaseModel):
    score: int = Field(..., ge=0, le=4)  # 0=全忘, 4=秒杀


# ========== LLM 配置 ==========
class LLMConfigCreate(BaseModel):
    name: str = "My LLM"
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-3.5-turbo"

class LLMConfigOut(BaseModel):
    id: int
    name: str
    api_base: str
    api_key: str  # 允许返回查看（实际使用时可加脱敏）
    model: str
    is_active: bool

    class Config:
        from_attributes = True
