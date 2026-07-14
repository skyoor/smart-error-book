"""LLM 调用封装 — 同时支持 OpenAI 和 Anthropic 格式 API"""
import json
import httpx
from openai import OpenAI


# ==================== 底层请求 ====================

def _openai_chat(api_base: str, api_key: str, model: str,
                 system_prompt: str, user_message, temperature: float = 0.7,
                 max_tokens: int = 2000) -> str:
    """OpenAI 格式 API 调用"""
    client = OpenAI(
        base_url=api_base.rstrip("/") if api_base.rstrip("/").endswith("/v1") else api_base.rstrip("/") + "/v1",
        api_key=api_key,
    )
    # 兼容 vision 请求（user_message 是 list）和文本请求（user_message 是 str）
    if isinstance(user_message, list):
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
    else:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
    response = client.chat.completions.create(
        model=model, messages=messages,
        temperature=temperature, max_tokens=max_tokens,
    )
    return response.choices[0].message.content


def _anthropic_chat(api_base: str, api_key: str, model: str,
                    system_prompt: str, user_message, temperature: float = 0.7,
                    max_tokens: int = 2000) -> str:
    """Anthropic 格式 API 调用（用 httpx 原始请求）"""
    base = api_base.rstrip("/")
    url = f"{base}/messages"

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    # 构建 anthropic messages 格式
    if isinstance(user_message, list):
        # Vision 请求 — user_message 是 content 数组
        anthropic_content = []
        for part in user_message:
            if part["type"] == "text":
                anthropic_content.append({"type": "text", "text": part["text"]})
            elif part["type"] == "image_url":
                # 解析 base64 data URL
                url_data = part["image_url"]["url"]
                # 格式: data:image/jpeg;base64,xxxxx
                media_type = "image/jpeg"
                b64_data = url_data
                if url_data.startswith("data:"):
                    header, b64_data = url_data.split(",", 1)
                    if ":" in header and ";" in header:
                        media_type = header.split(":")[1].split(";")[0]
                anthropic_content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": b64_data,
                    }
                })
        messages = [{"role": "user", "content": anthropic_content}]
    else:
        messages = [{"role": "user", "content": user_message}]

    body = {
        "model": model,
        "messages": messages,
        "system": system_prompt,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    resp = httpx.post(url, headers=headers, json=body, timeout=60.0)
    if resp.status_code != 200:
        raise Exception(f"API 错误 {resp.status_code}: {resp.text[:300]}")
    data = resp.json()
    # 兼容不同响应格式
    if "content" in data:
        # Anthropic 格式 — 可能有 thinking + text 混合
        text_parts = []
        for item in data["content"]:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    text_parts.append(item.get("text", ""))
                elif item.get("type") == "thinking":
                    # 跳过 thinking 块
                    continue
        if text_parts:
            return "\n".join(text_parts)
        # 如果 content 存在但没有 text 类型（只有 thinking）
        if data.get("stop_reason") == "max_tokens":
            raise Exception("模型思考用完了所有 token，没来得及输出文本。请增大 max_tokens 参数。")
    elif "choices" in data:
        # OpenAI 格式
        return data["choices"][0]["message"]["content"]
    elif "text" in data:
        return data["text"]
    raise Exception(f"无法解析 API 响应: {json.dumps(data, ensure_ascii=False)[:300]}")


# ==================== 统一入口 ====================

def chat(api_type: str, api_base: str, api_key: str, model: str,
         system_prompt: str, user_message, temperature: float = 0.7,
         max_tokens: int = 2000) -> str:
    """统一聊天接口，根据 api_type 分发"""
    if api_type == "anthropic":
        return _anthropic_chat(api_base, api_key, model, system_prompt,
                               user_message, temperature, max_tokens)
    else:
        return _openai_chat(api_base, api_key, model, system_prompt,
                            user_message, temperature, max_tokens)


# ==================== 上层功能 ====================

def get_client(api_base: str, api_key: str):
    """获取 OpenAI 客户端（仅 OpenAI 格式用）"""
    return OpenAI(
        base_url=api_base.rstrip("/") + "/v1" if not api_base.rstrip("/").endswith("/v1") else api_base.rstrip("/"),
        api_key=api_key,
    )


def explain_problem(api_type: str, api_base: str, api_key: str, model: str, problem: dict) -> str:
    system = "你是一位耐心的老师，擅长讲解题目。请用中文回答。"
    user = f"""## 题目
{problem['title']}

{problem['content']}

## 正确答案
{problem['answer']}

## 我的错误答案
{problem['my_answer']}

请讲解：1.正确解法 2.我错在哪里 3.以后注意什么"""
    return chat(api_type, api_base, api_key, model, system, user, temperature=0.7)


def diagnose_error(api_type: str, api_base: str, api_key: str, model: str, problem: dict) -> str:
    system = """你是学习诊断专家。分析学生的错误答案，判断根本原因。
按以下格式输出（用中文）：
【错误类型】从以下选1-2个：概念不清 / 计算失误 / 审题不清 / 方法错误 / 步骤遗漏
【具体诊断】一句话指出错在哪一步
【改进建议】一条可操作的改进方法"""
    user = f"""## 题目
{problem['title']}
{problem['content']}

## 正确答案
{problem['answer']}

## 学生的错误答案
{problem['my_answer']}

请诊断为什么会做错。"""
    return chat(api_type, api_base, api_key, model, system, user, temperature=0.3)


def generate_similar(api_type: str, api_base: str, api_key: str, model: str, problem: dict) -> str:
    system = "你是一位出题老师。根据用户的错题，生成 3 道类似但数值/条件不同的变式练习题。每道题都要有题目和答案。用中文回答。"
    user = f"""## 原题
{problem['title']}
{problem['content']}

## 正确答案
{problem['answer']}

## 知识点标签
{problem['tags'] or '未标注'}

请生成 3 道变式题，每题含题目和答案。"""
    return chat(api_type, api_base, api_key, model, system, user)


def analyze_weak_points(api_type: str, api_base: str, api_key: str, model: str, problems_text: str) -> str:
    system = "你是学习分析专家。根据所有错题记录，分析薄弱知识环节，给出学习建议。用中文回答。"
    user = f"""以下是我的所有错题记录：
{problems_text}

请分析：1.哪些知识点反复出错 2.错误类型规律 3.具体的补强计划"""
    return chat(api_type, api_base, api_key, model, system, user, max_tokens=3000)


def summarize_knowledge(api_type: str, api_base: str, api_key: str, model: str, category_name: str, problems_text: str) -> str:
    system = "你是知识管理专家。根据某个标签下的所有错题，提炼核心知识点清单。用中文回答。"
    user = f"""## 标签：{category_name}
以下是该标签下的所有错题：
{problems_text}

请总结：1.核心知识点 2.最常考/易错的知识点"""
    return chat(api_type, api_base, api_key, model, system, user, max_tokens=2000)


def judge_answer(api_type: str, api_base: str, api_key: str, model: str, problem: dict, user_answer: str) -> str:
    system = """你是严格的阅卷老师。判断学生答案是否正确，给出反馈。
格式（中文）：
【判断】✅ 正确 / ⚠️ 部分正确 / ❌ 错误
【解析】指出对错，给出正确解法
【知识点】涉及的关键知识点（1-3个）"""
    user = f"""## 题目
{problem['title']}
{problem['content']}

## 标准答案
{problem['answer']}

## 学生的回答
{user_answer}

请评判并解析。"""
    return chat(api_type, api_base, api_key, model, system, user, temperature=0.3)


def analyze_problem(api_type: str, api_base: str, api_key: str, model: str,
                    title: str, content: str, my_answer: str) -> dict:
    """根据用户输入的题目，AI 给出答案、错因、难度、标签"""
    system = "你是专业的错题分析助手。用户录入了一道错题，请帮他分析。只输出 JSON，不要其他文字。"
    user = f"""## 题目
{title}

{content}

## 用户写的错误答案
{my_answer if my_answer else '（用户未填写）'}

请根据题目内容，返回以下 JSON（每个字段都必须填）：
{{
  "answer": "这道题的正确答案和详细解法",
  "error_reason": "分析用户为什么会做错（概念不清/计算失误/审题不清/方法错误/步骤遗漏等），给出针对性的诊断",
  "difficulty": 3,
  "tags": "建议的知识标签，逗号分隔（如：二次函数,最值问题,易错）"
}}

注意：difficulty 是数字 1-5（1最简单 5最难）。只输出 JSON。"""

    try:
        text = chat(api_type, api_base, api_key, model, system, user,
                    temperature=0.3, max_tokens=2000)
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[:-3]
        result = json.loads(text)
        return {
            "answer": str(result.get("answer", "")),
            "error_reason": str(result.get("error_reason", "")),
            "difficulty": int(result.get("difficulty", 3)),
            "tags": str(result.get("tags", "")),
        }
    except Exception as e:
        return {
            "answer": "", "error_reason": f"AI 分析失败: {e}",
            "difficulty": 3, "tags": "",
        }


def test_connection(api_type: str, api_base: str, api_key: str, model: str) -> tuple[bool, str]:
    """测试 LLM 连接"""
    try:
        result = chat(api_type, api_base, api_key, model,
                      "你是一个助手。", "回复: ok", temperature=0, max_tokens=500)
        return True, f"连接成功！回复: {result[:60]}"
    except Exception as e:
        return False, f"连接失败: {str(e)}"
