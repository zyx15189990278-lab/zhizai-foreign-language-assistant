# 智在记录·外语课堂学习助手｜代码说明（README）

## 1. 项目形态

- **前端**：`index.html`，单文件 HTML + CSS + 原生 JavaScript，无构建步骤。
- **后端**：`server.py`，Python 标准库实现，负责托管页面、代理 AI 与阿里云文件转写。
- **启动**：`启动.bat` → `启动.ps1`，在终端安全输入 Key（不写入页面），启动 `http://127.0.0.1:8765`。
- **数据**：课程、生词、词库、课件、设置保存在浏览器 `localStorage`；录音保存在 `IndexedDB`。
- **Key 原则**：页面不保存、不读取、不发送任何 API Key；Key 只存在后端进程的环境变量中。

## 2. 快速运行

### 2.1 一键启动（推荐）

双击：

```text
启动.bat
```

按提示输入：

1. DeepSeek API Key（可留空，留空则 AI 用规则模板）
2. 阿里云百炼 API Key（可留空，留空则云端文件转写不可用）

脚本会自动打开：

```text
http://127.0.0.1:8765/
```

### 2.2 手动启动

```powershell
$env:LLM_API_KEY="你的 DeepSeek Key"
$env:DASHSCOPE_API_KEY="你的阿里云百炼 Key"
python server.py --port 8765 --open
```

也可以不设 Key，仅使用浏览器实时识别、在线翻译、OCR 和本地记录。

### 2.3 只开前端（无 AI/云端转写）

```powershell
python -m http.server 8080 --bind 127.0.0.1
```

访问 `http://localhost:8080`。此时：

- 可以录音、实时识别、手动补录、查词、复盘（规则模板）、导出；
- AI 总结/问答、AI 翻译、云端文件转写不可用；
- 页面会显示“未连接后端”。

## 3. 目录与代码分区

```text
外语翻译/
├─ index.html      前端单文件
├─ server.py       后端代理（页面 + API）
├─ 启动.bat        双击启动
├─ 启动.ps1        输入 Key、启动后端
└─ 交付材料/       文档、截图、测试报告、压缩包
```

前端仍按注释分区：工具、数据迁移、IndexedDB、路由、翻译、文稿、录音、播放、生词、课件、复盘、精听、归档、设置、自测。

## 4. 后端接口

| 接口 | 方法 | 作用 | Key |
|---|---|---|---|
| `/api/health` | GET | 返回 `llm`/`asr` 是否可用、模型名 | 不返回 Key |
| `/api/chat` | POST | 代理 OpenAI 兼容 `chat/completions` | `LLM_API_KEY` |
| `/api/translate` | POST | 翻译代理 | `LLM_API_KEY` |
| `/api/transcribe` | POST | multipart 音频 → 阿里云 `qwen3-asr-flash` | `DASHSCOPE_API_KEY` |

### 4.1 `/api/health`

```json
{"ok":true,"llm":true,"asr":true,"llm_model":"deepseek-chat","asr_model":"qwen3-asr-flash"}
```

### 4.2 `/api/chat`

请求：

```json
{"messages":[{"role":"user","content":"..."}]}
```

响应：

```json
{"content":"...","model":"deepseek-chat"}
```

### 4.3 `/api/translate`

```json
{"text":"hello","source":"en","target":"zh-CN"}
```

返回 `{"translation":"..."}`。

### 4.4 `/api/transcribe`

`multipart/form-data`：

- `file`：音频/视频文件（≤5 分钟，Base64 后 ≤10MB）
- `language`：`en` / `ja` / `ko` / `fr` / `de` / `es` / `ru` 等

返回：

```json
{
  "text": "Hello world. This is a test.",
  "segments": [{"start":0,"end":0,"text":"Hello world."}],
  "duration": 12.0,
  "language": "en"
}
```

后端把 Key 放在 `Authorization: Bearer ...`，页面只发文件到自己的后端。

## 5. 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `LLM_API_KEY` | 空 | DeepSeek/OpenAI 兼容 Key；空则 AI 不可用 |
| `LLM_BASE` | `https://api.deepseek.com/v1` | OpenAI 兼容地址 |
| `LLM_MODEL` | `deepseek-chat` | 模型名 |
| `DASHSCOPE_API_KEY` | 空 | 阿里云百炼 Key；空则云端转写不可用 |
| `DASHSCOPE_BASE` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | 百炼兼容地址 |
| `ASR_MODEL` | `qwen3-asr-flash` | 转写模型 |

## 6. 数据模型

```js
{
  version: 4,
  sessions: [],      // 课程（含草稿/演示）
  words: [],         // 生词本
  dicts: [],         // 专业词库
  materials: [],     // 课件记录
  currentId, reviewId, practiceId,
  settings: { ... }, // 不含任何 Key
  meta: { createdAt, lastBackup }
}
```

- 课程：`id/name/type/language/target/status/isDemo/audio/createdAt/endedAt/duration/lines/summary/quiz/qa`
- 逐句：`id/speaker/original/translation/t/trState/flagged`
- 生词：`word/phonetic/pos/meaning/example/sessionId/srs`
- 词库：`name/words[]`，同名词库合并，同词去重、新释义覆盖

`normalizeState()` 会主动删除历史版本可能残留的 `llmKey`、`asrKey`、`asrProxy`，避免旧 Key 继续留在浏览器。

## 7. 前端调用链

```text
页面启动
→ checkService()
→ GET /api/health
→ service.connected / service.llm / service.asr
→ 设置页显示“后端已连接/未连接”
→ AI 总结/问答 → llmChat() → POST /api/chat
→ 文件转写 → transcribeSession() → POST /api/transcribe
```

页面不再包含 `directChat()` 的实际调用；即使有人在 DevTools 里取消隐藏旧输入框并填入 Key，`llmConfigured()` 也恒为 `false`，AI 只走后端。

## 8. 外部能力

| 能力 | 实现 |
|---|---|
| 录音 | `getUserMedia` + `MediaRecorder`（HTTPS/localhost） |
| 实时识别 | `SpeechRecognition` / `webkitSpeechRecognition` |
| 朗读 | `speechSynthesis` |
| 在线翻译 | MyMemory / Google（免费接口） |
| AI | 后端代理 DeepSeek 等 OpenAI 兼容接口 |
| 云端转写 | 后端代理阿里云 `qwen3-asr-flash` |
| 图片 OCR | Tesseract.js（CDN） |
| PDF/PPTX/DOCX | PDF.js / JSZip（CDN） |
| 导出 | Blob + download |

## 9. 部署边界

- **本地后端**：`启动.bat`，8765，支持录音 + AI + 云端转写。
- **纯静态 HTTPS**（Netlify/GitHub Pages）：支持录音、浏览器识别、在线翻译、OCR、本地记录；**AI/云端转写不可用**，因为静态托管不能运行 `server.py`。
- **公网 AI**：把 `server.py` 部署到 Render/Railway/Fly/VPS 等支持 Python 的平台，页面“后端服务地址”填公网 URL；Key 放平台环境变量。
- **不要**把 Key 写进 HTML、部署包、Git 仓库或分享文件。

## 10. 已知限制

1. `file://` 不能录音，需 HTTPS 或 localhost。
2. 纯静态托管无后端，AI/云端转写不可用。
3. 阿里云 `qwen3-asr-flash` 单文件 ≤5 分钟、Base64 ≤10MB；长音频需异步 Filetrans。
4. 浏览器实时识别依赖 Chrome/Edge 云服务。
5. 扫描版 PDF 无文字层，需 OCR 截图或粘贴。
6. 没有账号/云同步，换设备需 JSON 备份。
7. 后端是单进程同步代理，适合个人/小规模；高并发需换 FastAPI + 任务队列。

## 11. 自测

页面支持 `?selftest=1`；后端无 Key 时自测通过，AI 走规则模板。  
后端接口用本地 mock 上游验证过 `/api/health`、`/api/chat`、`/api/translate`、`/api/transcribe` 的请求格式与响应解析。

## 12. 安全清单

- 页面源码搜索不到 `sk-` Key。
- Key 只在 `启动.ps1` 的终端输入和后端环境变量中。
- 公开部署前确认 `index.html` 无 Key，`发布_公开版` 无后端 Key。
- 定期轮换 DeepSeek/阿里云 Key。
