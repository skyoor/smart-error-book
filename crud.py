"""数据库增删改查操作（v2 — 标签维度）"""
from datetime import date, datetime
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Problem, ReviewRecord, LLMConfig, PracticeAttempt


# ==================== 错题 CRUD ====================
def get_all_tags(db: Session):
    """获取所有标签（去重）"""
    problems = db.query(Problem.tags).all()
    tag_set = set()
    for (tags_str,) in problems:
        if tags_str:
            for t in tags_str.split(","):
                t = t.strip()
                if t:
                    tag_set.add(t)
    return sorted(tag_set)


def get_problems(db: Session, tag: str = None, search: str = None):
    query = db.query(Problem)

    if tag:
        query = query.filter(Problem.tags.contains(tag))
    if search:
        query = query.filter(
            Problem.title.contains(search) | Problem.content.contains(search)
        )

    problems = query.order_by(Problem.updated_at.desc()).all()
    result = []
    for p in problems:
        review = db.query(ReviewRecord).filter(ReviewRecord.problem_id == p.id).first()
        result.append(_problem_dict(p, review))
    return result


def _problem_dict(p: Problem, review: ReviewRecord = None) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "content": p.content,
        "answer": p.answer,
        "my_answer": p.my_answer,
        "error_reason": p.error_reason,
        "difficulty": p.difficulty,
        "tags": p.tags,
        "created_at": p.created_at,
        "updated_at": p.updated_at,
        "next_review_date": str(review.next_review_date) if review else None,
    }


def get_problem(db: Session, problem_id: int):
    p = db.query(Problem).filter(Problem.id == problem_id).first()
    if not p:
        return None
    review = db.query(ReviewRecord).filter(ReviewRecord.problem_id == p.id).first()
    return _problem_dict(p, review)


def create_problem(db: Session, data: dict):
    p = Problem(**data)
    db.add(p)
    db.commit()
    db.refresh(p)
    review = ReviewRecord(problem_id=p.id, next_review_date=date.today())
    db.add(review)
    db.commit()
    return get_problem(db, p.id)


def update_problem(db: Session, problem_id: int, data: dict):
    p = db.query(Problem).filter(Problem.id == problem_id).first()
    if not p:
        return None
    for key, value in data.items():
        if value is not None:
            setattr(p, key, value)
    db.commit()
    return get_problem(db, problem_id)


def delete_problem(db: Session, problem_id: int):
    p = db.query(Problem).filter(Problem.id == problem_id).first()
    if p:
        db.delete(p)
        db.commit()
        return True
    return False


# ==================== 复习 ====================
def get_due_reviews(db: Session):
    today = date.today()
    records = (
        db.query(ReviewRecord)
        .filter(ReviewRecord.next_review_date <= today)
        .order_by(ReviewRecord.next_review_date.asc())
        .all()
    )
    result = []
    for r in records:
        p = db.query(Problem).filter(Problem.id == r.problem_id).first()
        if p:
            result.append({
                "review_id": r.id,
                "problem_id": p.id,
                "title": p.title,
                "content": p.content,
                "answer": p.answer,
                "my_answer": p.my_answer,
                "error_reason": p.error_reason,
                "difficulty": p.difficulty,
                "tags": p.tags,
                "ease_factor": r.ease_factor,
                "interval_days": r.interval_days,
                "repetitions": r.repetitions,
                "next_review_date": str(r.next_review_date),
            })
    return result


def get_review(db: Session, problem_id: int):
    r = db.query(ReviewRecord).filter(ReviewRecord.problem_id == problem_id).first()
    if not r:
        return None
    p = db.query(Problem).filter(Problem.id == problem_id).first()
    if not p:
        return None
    return {
        "review_id": r.id,
        "problem_id": p.id,
        "title": p.title, "content": p.content, "answer": p.answer,
        "my_answer": p.my_answer, "error_reason": p.error_reason,
        "difficulty": p.difficulty, "tags": p.tags,
        "ease_factor": r.ease_factor, "interval_days": r.interval_days,
        "repetitions": r.repetitions, "next_review_date": str(r.next_review_date),
    }


def update_review_score(db: Session, problem_id: int, score: int):
    from spaced_repeat import sm2_update
    r = db.query(ReviewRecord).filter(ReviewRecord.problem_id == problem_id).first()
    if not r:
        return None
    new_interval, new_ef, new_reps = sm2_update(
        quality=score, interval=r.interval_days,
        ease_factor=r.ease_factor, repetitions=r.repetitions,
    )
    r.ease_factor = new_ef
    r.interval_days = new_interval
    r.repetitions = new_reps
    r.mastery_level = score
    r.last_review_date = date.today()
    from datetime import timedelta
    r.next_review_date = date.today() + timedelta(days=new_interval)
    db.commit()
    return {"interval": new_interval, "ease_factor": new_ef, "repetitions": new_reps}


# ==================== LLM 配置 ====================
def get_active_llm_config(db: Session):
    return db.query(LLMConfig).filter(LLMConfig.is_active == True).first()

def get_llm_configs(db: Session):
    return db.query(LLMConfig).order_by(LLMConfig.id).all()

def create_or_update_llm_config(db: Session, config_id: int = None, data: dict = None):
    if config_id:
        cfg = db.query(LLMConfig).filter(LLMConfig.id == config_id).first()
        if cfg:
            for k, v in data.items():
                if v is not None:
                    setattr(cfg, k, v)
            db.commit()
            return cfg
    if data and data.get("is_active"):
        others = db.query(LLMConfig).filter(LLMConfig.is_active == True).all()
        for o in others:
            o.is_active = False
    cfg = LLMConfig(**data)
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg

def set_active_llm_config(db: Session, config_id: int):
    cfgs = db.query(LLMConfig).all()
    for c in cfgs:
        c.is_active = (c.id == config_id)
    db.commit()

def delete_llm_config(db: Session, config_id: int):
    cfg = db.query(LLMConfig).filter(LLMConfig.id == config_id).first()
    if cfg:
        db.delete(cfg)
        db.commit()
        return True
    return False


# ==================== 练习记录 ====================
def save_practice_attempt(db: Session, problem_id: int, user_answer: str,
                          is_correct: bool, ai_feedback: str = "", error_type: str = ""):
    attempt = PracticeAttempt(
        problem_id=problem_id, user_answer=user_answer,
        is_correct=is_correct, ai_feedback=ai_feedback, error_type=error_type,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    score = 4 if is_correct else 0
    update_review_score(db, problem_id, score)
    return attempt


def get_practice_history(db: Session, problem_id: int = None, limit: int = 50):
    q = db.query(PracticeAttempt).order_by(PracticeAttempt.created_at.desc())
    if problem_id:
        q = q.filter(PracticeAttempt.problem_id == problem_id)
    return q.limit(limit).all()


def get_practice_stats(db: Session):
    total = db.query(func.count(PracticeAttempt.id)).scalar() or 0
    correct = (
        db.query(func.count(PracticeAttempt.id))
        .filter(PracticeAttempt.is_correct == True).scalar() or 0
    )
    from datetime import timedelta
    week_ago = datetime.utcnow() - timedelta(days=7)
    recent = (
        db.query(func.count(PracticeAttempt.id))
        .filter(PracticeAttempt.created_at >= week_ago).scalar() or 0
    )
    return {
        "total_attempts": total,
        "correct_count": correct,
        "accuracy": round(correct / total * 100, 1) if total > 0 else 0,
        "recent_7days": recent,
    }


def get_error_type_stats(db: Session):
    attempts = db.query(PracticeAttempt).filter(PracticeAttempt.error_type != "").all()
    error_types = {}
    for a in attempts:
        for et in a.error_type.split(","):
            et = et.strip()
            if et:
                error_types[et] = error_types.get(et, 0) + 1
    return error_types


# ==================== 进度追踪（标签维度） ====================
def get_tag_mastery(db: Session):
    """按标签计算掌握率"""
    all_tags = get_all_tags(db)
    result = []
    for tag in all_tags:
        # 该标签下的总题数
        total = (
            db.query(func.count(Problem.id))
            .filter(Problem.tags.contains(tag)).scalar() or 0
        )
        if total == 0:
            continue
        # SM-2 掌握的题数 (mastery >= 3)
        mastered = (
            db.query(func.count(ReviewRecord.id))
            .join(Problem, ReviewRecord.problem_id == Problem.id)
            .filter(Problem.tags.contains(tag))
            .filter(ReviewRecord.mastery_level >= 3).scalar() or 0
        )
        # 练习正确率
        practice_total = (
            db.query(func.count(PracticeAttempt.id))
            .join(Problem, PracticeAttempt.problem_id == Problem.id)
            .filter(Problem.tags.contains(tag)).scalar() or 0
        )
        practice_correct = (
            db.query(func.count(PracticeAttempt.id))
            .join(Problem, PracticeAttempt.problem_id == Problem.id)
            .filter(Problem.tags.contains(tag))
            .filter(PracticeAttempt.is_correct == True).scalar() or 0
        )
        result.append({
            "tag": tag,
            "total": total,
            "mastered": mastered,
            "mastery_rate": round(mastered / total * 100, 1),
            "practice_total": practice_total,
            "practice_accuracy": round(practice_correct / practice_total * 100, 1) if practice_total > 0 else 0,
        })
    # 按题数排序，取 Top 8
    result.sort(key=lambda x: x["total"], reverse=True)
    return result[:8]


def get_overall_progress(db: Session):
    total = db.query(func.count(Problem.id)).scalar() or 0
    mastered = (
        db.query(func.count(ReviewRecord.id))
        .filter(ReviewRecord.mastery_level >= 3).scalar() or 0
    )
    practice_stats = get_practice_stats(db)
    tag_mastery = get_tag_mastery(db)
    return {
        "total_problems": total,
        "mastered_problems": mastered,
        "mastery_rate": round(mastered / total * 100, 1) if total > 0 else 0,
        "practice_accuracy": practice_stats["accuracy"],
        "total_practice": practice_stats["total_attempts"],
        "tag_mastery": tag_mastery,
    }


# ==================== 统计 ====================
def get_tag_distribution(db: Session):
    """标签分布（用于统计页图表）"""
    all_tags = get_all_tags(db)
    result = []
    for tag in all_tags:
        cnt = (
            db.query(func.count(Problem.id))
            .filter(Problem.tags.contains(tag)).scalar() or 0
        )
        result.append({"name": tag, "count": cnt})
    result.sort(key=lambda x: x["count"], reverse=True)
    return result[:10]  # Top 10


def get_stats(db: Session):
    total = db.query(func.count(Problem.id)).scalar() or 0
    today = date.today()
    due_today = (
        db.query(func.count(ReviewRecord.id))
        .filter(ReviewRecord.next_review_date <= today).scalar() or 0
    )
    difficulty_dist = {}
    for d in range(1, 6):
        difficulty_dist[d] = (
            db.query(func.count(Problem.id))
            .filter(Problem.difficulty == d).scalar() or 0
        )
    from datetime import timedelta
    hotmap = []
    for i in range(29, -1, -1):
        d = today - timedelta(days=i)
        cnt = (
            db.query(func.count(ReviewRecord.id))
            .filter(ReviewRecord.last_review_date == d).scalar() or 0
        )
        hotmap.append({"date": str(d), "count": cnt})

    return {
        "total_problems": total,
        "due_today": due_today,
        "difficulty_distribution": difficulty_dist,
        "tag_distribution": get_tag_distribution(db),
        "review_hotmap": hotmap,
    }
