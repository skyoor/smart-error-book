"""智能错题本 v2 — FastAPI 主入口（纯标签，支持拍照录入）"""
import sys, os, json, re
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import init_db, get_db
from crud import (
    get_all_tags,
    get_problems, get_problem, create_problem, update_problem, delete_problem,
    get_due_reviews, get_review, update_review_score,
    get_active_llm_config, get_llm_configs, create_or_update_llm_config,
    set_active_llm_config, delete_llm_config,
    get_stats, get_tag_distribution,
    save_practice_attempt, get_practice_history, get_practice_stats,
    get_error_type_stats, get_tag_mastery, get_overall_progress,
)
import llm as llm_module

app = FastAPI(title="智能错题本", version="2.0.0")
templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def startup():
    init_db()


app.mount("/static", StaticFiles(directory="static"), name="static")


# ---- 模板上下文 ----
def ctx(request: Request, db: Session, **kwargs):
    return {
        "request": request,
        "all_tags": get_all_tags(db),
        "due_today": len(get_due_reviews(db)),
        "today_str": str(date.today()),
        **kwargs,
    }


# ================================================================
# 首页
# ================================================================
@app.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    stats = get_stats(db)
    recent = get_problems(db)[:5]
    return templates.TemplateResponse("index.html", ctx(request, db, stats=stats, recent_problems=recent))


# ================================================================
# 错题 CRUD
# ================================================================
@app.get("/problems", response_class=HTMLResponse)
def problems_list(
    request: Request,
    search: str = None,
    tag: str = None,
    db: Session = Depends(get_db),
):
    problems = get_problems(db, tag=tag, search=search)
    return templates.TemplateResponse(
        "problems.html", ctx(request, db, problems=problems, current_tag=tag))


@app.get("/problems/add", response_class=HTMLResponse)
def problem_add_form(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        "problem_form.html", ctx(request, db, is_edit=False, problem={}))


@app.post("/problems/add")
def problem_add(
    title: str = Form(...),
    content: str = Form(""),
    answer: str = Form(""),
    my_answer: str = Form(""),
    error_reason: str = Form(""),
    difficulty: int = Form(3),
    tags: str = Form(""),
    db: Session = Depends(get_db),
):
    data = {
        "title": title, "content": content, "answer": answer,
        "my_answer": my_answer, "error_reason": error_reason,
        "difficulty": difficulty, "tags": tags,
    }
    create_problem(db, data)
    return RedirectResponse(url="/problems", status_code=303)


@app.get("/problems/{problem_id}/edit", response_class=HTMLResponse)
def problem_edit_form(problem_id: int, request: Request, db: Session = Depends(get_db)):
    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")
    return templates.TemplateResponse(
        "problem_form.html", ctx(request, db, is_edit=True, problem=p))


@app.post("/problems/{problem_id}/edit")
def problem_edit(
    problem_id: int,
    title: str = Form(...),
    content: str = Form(""),
    answer: str = Form(""),
    my_answer: str = Form(""),
    error_reason: str = Form(""),
    difficulty: int = Form(3),
    tags: str = Form(""),
    db: Session = Depends(get_db),
):
    data = {
        "title": title, "content": content, "answer": answer,
        "my_answer": my_answer, "error_reason": error_reason,
        "difficulty": difficulty, "tags": tags,
    }
    update_problem(db, problem_id, data)
    return RedirectResponse(url="/problems", status_code=303)


@app.post("/problems/{problem_id}/delete")
def problem_delete(problem_id: int, db: Session = Depends(get_db)):
    ok = delete_problem(db, problem_id)
    if not ok:
        raise HTTPException(404, "错题不存在")
    return ""


# ================================================================
# 复习
# ================================================================
@app.get("/review", response_class=HTMLResponse)
def review_page(request: Request, db: Session = Depends(get_db)):
    items = get_due_reviews(db)
    return templates.TemplateResponse("review.html", ctx(request, db, review_items=items))


@app.post("/review/{problem_id}/rate")
async def review_rate(problem_id: int, request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    score = body.get("score", 0)
    result = update_review_score(db, problem_id, score)
    if not result:
        raise HTTPException(404, "复习记录不存在")
    return JSONResponse(result)


# ================================================================
# LLM AI 功能
# ================================================================
def _get_llm_params(db: Session):
    """获取 LLM 的所有参数（文本和视觉统一用一个模型）"""
    cfg = get_active_llm_config(db)
    if not cfg:
        raise HTTPException(400, "请先在设置页配置 LLM API！")
    return cfg.api_type, cfg.api_base, cfg.api_key, cfg.model


@app.post("/ai/explain/{problem_id}")
async def ai_explain(problem_id: int, db: Session = Depends(get_db)):
    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")
    try:
        api_type, api_base, api_key, model = _get_llm_params(db)
        result = llm_module.explain_problem(api_type, api_base, api_key, model, p)
        return HTMLResponse(f'<div class="ai-result-box">{result}</div>')
    except Exception as e:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">AI 调用失败: {e}</div>')


@app.post("/ai/diagnose/{problem_id}")
async def ai_diagnose(problem_id: int, db: Session = Depends(get_db)):
    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")
    if not p.get("my_answer"):
        return HTMLResponse('<div class="text-gray-400 text-sm">请先录入你的错误答案</div>')
    try:
        api_type, api_base, api_key, model = _get_llm_params(db)
        result = llm_module.diagnose_error(api_type, api_base, api_key, model, p)
        return HTMLResponse(f'<div class="ai-result-box">{result}</div>')
    except Exception as e:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">AI 调用失败: {e}</div>')


@app.post("/ai/similar/{problem_id}")
async def ai_similar(problem_id: int, db: Session = Depends(get_db)):
    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")
    try:
        api_type, api_base, api_key, model = _get_llm_params(db)
        result = llm_module.generate_similar(api_type, api_base, api_key, model, p)
        return HTMLResponse(f'<div class="ai-result-box">{result}</div>')
    except Exception as e:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">AI 调用失败: {e}</div>')


@app.post("/ai/analyze")
async def ai_analyze(db: Session = Depends(get_db)):
    problems = get_problems(db)
    if not problems:
        return HTMLResponse('<div class="text-gray-400 text-sm">还没有错题</div>')
    text_parts = []
    for p in problems:
        text_parts.append(
            f"【{p['title']}】\n我的答案: {p['my_answer']}\n正确: {p['answer']}\n"
            f"错误原因: {p['error_reason'] or '未填写'}\n标签: {p['tags']}\n"
        )
    try:
        api_type, api_base, api_key, model = _get_llm_params(db)
        result = llm_module.analyze_weak_points(api_type, api_base, api_key, model, "\n---\n".join(text_parts))
        return HTMLResponse(f'<div class="ai-result-box">{result}</div>')
    except Exception as e:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">AI 调用失败: {e}</div>')


# ================================================================
# AI 分析题目（用户输入 → AI 自动填空）
# ================================================================
@app.post("/ai/analyze-problem")
async def ai_analyze_problem(request: Request, db: Session = Depends(get_db)):
    """用户输入题目后，AI 分析并返回答案、错因、难度、标签"""
    try:
        body = await request.json()
        title = body.get("title", "").strip()
        content = body.get("content", "").strip()
        my_answer = body.get("my_answer", "").strip()

        if not title and not content:
            return JSONResponse({"error": "请先输入题目内容"}, status_code=400)

        api_type, api_base, api_key, model = _get_llm_params(db)
        result = llm_module.analyze_problem(api_type, api_base, api_key, model,
                                            title, content, my_answer)
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# ================================================================
# 练习模式
# ================================================================
@app.get("/practice", response_class=HTMLResponse)
def practice_page(request: Request, db: Session = Depends(get_db)):
    problems = get_problems(db)
    history = get_practice_history(db, limit=20)
    practice_stats = get_practice_stats(db)
    return templates.TemplateResponse(
        "practice.html", ctx(request, db,
                             problems=problems, practice_stats=practice_stats,
                             history=history, current_problem=None))


@app.get("/practice/{problem_id}", response_class=HTMLResponse)
def practice_problem(problem_id: int, request: Request, db: Session = Depends(get_db)):
    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")
    history = get_practice_history(db, problem_id=problem_id, limit=10)
    return templates.TemplateResponse(
        "practice.html", ctx(request, db, current_problem=p, history=history))


@app.post("/practice/{problem_id}/submit")
async def practice_submit(problem_id: int, request: Request, db: Session = Depends(get_db)):
    body = await request.form()
    user_answer = body.get("user_answer", "")
    if not user_answer.strip():
        return HTMLResponse('<div class="text-red-500 text-sm">请输入你的答案</div>')

    p = get_problem(db, problem_id)
    if not p:
        raise HTTPException(404, "错题不存在")

    try:
        api_type, api_base, api_key, model = _get_llm_params(db)
        feedback = llm_module.judge_answer(api_type, api_base, api_key, model, p, user_answer)

        is_correct = False
        if "正确" in feedback and "错误" not in feedback.split("【判断】")[-1].split("\n")[0]:
            is_correct = True

        error_type = _extract_error_type(feedback) if not is_correct else ""
        save_practice_attempt(db, problem_id, user_answer, is_correct, feedback, error_type)

        result_class = "border-green-300 bg-green-50" if is_correct else "border-red-300 bg-red-50"
        icon = "✅ 回答正确！" if is_correct else "❌ 回答错误"
        return HTMLResponse(f'''
        <div class="practice-result {result_class} border rounded-lg p-4 mt-3">
            <div class="font-bold text-lg mb-2">{icon}</div>
            <div class="text-sm leading-relaxed whitespace-pre-wrap">{feedback}</div>
            <div class="mt-3 flex gap-2">
                <a href="/practice/{problem_id}" class="text-xs text-indigo-500 hover:underline">再练一次</a>
                <a href="/practice" class="text-xs text-gray-400 hover:underline">换一道题</a>
            </div>
        </div>
        ''')
    except Exception as e:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">AI 调用失败: {e}</div>')


def _extract_error_type(feedback: str) -> str:
    match = re.search(r'【错误类型】\s*(.+)', feedback)
    if match:
        return match.group(1).strip()
    for kw in ["概念不清", "计算失误", "审题不清", "方法错误", "步骤遗漏"]:
        if kw in feedback:
            return kw
    return "未分类"


# ================================================================
# 进度追踪 + 统计
# ================================================================
@app.get("/progress", response_class=HTMLResponse)
def progress_page(request: Request, db: Session = Depends(get_db)):
    progress = get_overall_progress(db)
    error_types = get_error_type_stats(db)
    error_max = max(error_types.values()) if error_types else 0
    return templates.TemplateResponse(
        "progress.html", ctx(request, db,
                             progress=progress, error_types=error_types,
                             error_max=error_max))


@app.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request, db: Session = Depends(get_db)):
    stats = get_stats(db)
    hotmap_total = sum(h["count"] for h in stats["review_hotmap"])
    practice_stats = get_practice_stats(db)
    error_types = get_error_type_stats(db)
    return templates.TemplateResponse(
        "stats.html", ctx(request, db,
                          stats=stats, hotmap_total=hotmap_total,
                          practice_stats=practice_stats, error_types=error_types))


# ================================================================
# 设置
# ================================================================
@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db)):
    configs = get_llm_configs(db)
    return templates.TemplateResponse("settings.html", ctx(request, db, configs=configs, edit_config=None))


@app.post("/settings")
def settings_save(
    name: str = Form(...), api_type: str = Form("anthropic"),
    api_base: str = Form(...), api_key: str = Form(...),
    model: str = Form(...),
    config_id: int = Form(None), db: Session = Depends(get_db),
):
    data = {"name": name, "api_type": api_type, "api_base": api_base, "api_key": api_key, "model": model, "is_active": True}
    create_or_update_llm_config(db, config_id, data)
    return RedirectResponse(url="/settings", status_code=303)


@app.post("/settings/activate/{config_id}")
def settings_activate(config_id: int, db: Session = Depends(get_db)):
    set_active_llm_config(db, config_id)
    return RedirectResponse(url="/settings", status_code=303)


@app.post("/settings/delete/{config_id}")
def settings_delete(config_id: int, db: Session = Depends(get_db)):
    delete_llm_config(db, config_id)
    return RedirectResponse(url="/settings", status_code=303)


@app.post("/settings/test")
async def settings_test(request: Request, db: Session = Depends(get_db)):
    body = await request.form()
    api_type = body.get("api_type", "anthropic")
    api_base = body.get("api_base", "")
    api_key = body.get("api_key", "")
    model = body.get("model", "")
    ok, msg = llm_module.test_connection(api_type, api_base, api_key, model)
    if ok:
        return HTMLResponse(f'<div class="text-green-600 text-sm mt-2">✅ {msg}</div>')
    else:
        return HTMLResponse(f'<div class="text-red-500 text-sm mt-2">❌ {msg}</div>')


# ================================================================
# 启动
# ================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
