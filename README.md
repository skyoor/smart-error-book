# 📖 智能错题本

一个 AI 驱动的错题管理和复习系统，帮助你告别重复犯错。

## 功能

- ✍️ **错题录入** — 记录题目、答案、错误原因，按分类和标签管理
- 🤖 **AI 错因分析** — LLM 自动诊断你为什么会做错（概念不清/计算失误/审题不清/方法错误）
- 📝 **AI 习题生成** — 根据错题自动生成同类变式练习题
- ✅ **练习与批改** — 像考试一样答题，AI 评判对错并给出详细解析
- 🔄 **间隔复习** — 基于 SM-2 算法（Anki 同款），科学安排复习时间
- 📈 **进度追踪** — 雷达图、掌握率、错误类型分布，全面了解学习状态

## 使用方法（给朋友）

### 方式一：双击启动（推荐）

1. 确保电脑安装了 **Python 3.9+**（[下载地址](https://www.python.org/downloads/)，安装时勾选 "Add Python to PATH"）
2. 把整个 `smart-error-book` 文件夹复制过去
3. 双击 `启动.bat`
4. 浏览器会自动打开 `http://localhost:8000`
5. 先进入「⚙️ LLM 设置」配置 API Key，然后就能用了

### 方式二：命令行启动

```bash
cd smart-error-book
pip install -r requirements.txt
python main.py
```

浏览器打开 http://localhost:8000

## 配置 LLM API

支持所有 OpenAI 兼容接口，常用：

| 角色 | 服务 | API 地址 | 模型名 |
|------|------|---------|--------|
| 文本 | **DeepSeek V4 Pro** | https://api.deepseek.com/v1 | deepseek-chat |
| 视觉(OCR) | 通义千问 VL | https://dashscope.aliyuncs.com/compatible-mode/v1 | qwen-vl-plus |
| 文本 | 智谱 GLM | https://open.bigmodel.cn/api/paas/v4 | glm-4-flash |
| 文本+视觉 | OpenAI | https://api.openai.com/v1 | gpt-4o |

## 发送给朋友

把整个文件夹打包成 `.zip` 发过去即可。

⚠️ 数据库文件 `error_book.db` 包含你的错题数据，发给朋友之前建议先删掉它，让他从零开始。
