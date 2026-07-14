"""数据库模型定义（v2 — 无分类，纯标签）"""
from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, Date, ForeignKey
)
from sqlalchemy.orm import relationship
from database import Base


class Problem(Base):
    __tablename__ = "problems"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    content = Column(Text, default="")
    answer = Column(Text, default="")
    my_answer = Column(Text, default="")
    error_reason = Column(Text, default="")
    difficulty = Column(Integer, default=3)  # 1-5
    tags = Column(String(500), default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    review_records = relationship("ReviewRecord", back_populates="problem", cascade="all, delete-orphan")


class ReviewRecord(Base):
    __tablename__ = "review_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False, unique=True)
    ease_factor = Column(Float, default=2.5)
    interval_days = Column(Integer, default=0)
    repetitions = Column(Integer, default=0)
    next_review_date = Column(Date, default=date.today)
    last_review_date = Column(Date, nullable=True)
    mastery_level = Column(Integer, default=0)  # 0-4 SM-2 评分

    problem = relationship("Problem", back_populates="review_records")


class PracticeAttempt(Base):
    """每次练习答题的记录"""
    __tablename__ = "practice_attempts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    problem_id = Column(Integer, ForeignKey("problems.id"), nullable=False)
    user_answer = Column(Text, default="")
    is_correct = Column(Boolean, nullable=True)
    ai_feedback = Column(Text, default="")
    error_type = Column(String(100), default="")
    created_at = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem")


class LLMConfig(Base):
    __tablename__ = "llm_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, default="DeepSeek V4 Pro")
    api_type = Column(String(20), nullable=False, default="anthropic")  # "openai" 或 "anthropic"
    api_base = Column(String(300), nullable=False, default="https://api.deepseek.com/anthropic")
    api_key = Column(String(500), nullable=False, default="")
    model = Column(String(100), nullable=False, default="deepseek-v4-pro")  # 统一模型（需支持视觉）
    is_active = Column(Boolean, default=True)
