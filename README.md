# 智在记录 · 外语课堂学习助手

把每一堂外语课，变成可复习、可积累的学习资料。

一个面向外语课堂的本地优先学习工具：**课堂录音 / 导入音频 → 双语逐句转写 → 生词与专业词库 → 课件解析 → 课后复盘 → 精听跟读 → 课程归档**。

前端是单文件 `index.html`，后端是 Python 标准库单文件 `server.py`。**页面不保存任何 API Key，AI 与云端转写 Key 只存在后端环境变量。**

![学习概览](docs/screenshots/01_学习概览.png)

## 功能

- **课堂实时记录**：麦克风录音、浏览器实时识别、手动补录、导入音频/视频。
- **双语文稿**：逐句原文 + 中文翻译，时间戳、播放、循环、重译、编辑、标记。
- **点词查询**：点击英文单词，查询英文释义并翻译为中文，保存到生词本或专业词库。
- **生词复习**：按间隔重复安排复习，支持忘记 / 模糊 / 记得 / 简单。
- **课件与词库**：图片 OCR、PDF / PPTX / DOCX / TXT 文字提取，查看文字并点词；同名词库自动合并。
- **课后复盘**：课堂提纲、重点表达、文化拓展、作业、生词、自测题、AI 问答。
- **听力与口语**：逐句播放、循环、慢速、TTS 示范、跟读文本匹配度。
- **课程归档**：搜索、筛选、Markdown / TXT / SRT / JSON 导出，JSON 备份恢复。
- **可降级**：没有 AI/网络/Key 时，自动使用规则模板、浏览器识别、手动补录。
- **响应式**：桌面、平板、手机可用。

## 项目截图

| 课堂实时记录 | AI 课后复盘 |
|---|---|
| ![](docs/screenshots/02_课堂实时记录.png) | ![](docs/screenshots/03_AI课后复盘.png) |

| 课件与词库 | 服务与数据 |
|---|---|
| ![](docs/screenshots/04_课件与词库.png) | ![](docs/screenshots/05_服务与数据.png) |

## 技术栈

| 部分 | 实现 |
|---|---|
| 前端 | 单文件 HTML + CSS + 原生 JavaScript，无构建步骤 |
| 后端 | Python 标准库 `http.server`，OpenAI 兼容代理 |
| 数据 | `localStorage`（课程/生词/词库/设置）+ `IndexedDB`（录音） |
| 语音 | Web Speech API、MediaRecorder、SpeechSynthesis |
| AI | DeepSeek / OpenAI 兼容 `chat/completions`（后端） |
| 文件转写 | 阿里云百炼 `qwen3-asr-flash`（后端） |
| 文档解析 | PDF.js、JSZip、Tesseract.js（CDN） |
| 导出 | Blob 下载：TXT / Markdown / SRT / CSV / JSON |

## 快速开始

### 1. 环境

- Windows 10/11
- Python 3.8+
- Chrome / Edge 最新版

不需要安装第三方 Python 包。

### 2. 启动

双击：

```text
启动.bat
```

按提示输入（可留空）：

1. DeepSeek API Key（AI 总结/问答/翻译）
2. 阿里云百炼 API Key（云端文件转写）

然后浏览器打开：

```text
http://127.0.0.1:8765/
```

Key 只在终端输入，保存在后端进程环境变量，不写入网页。

### 3. 手动启动

```powershell
$env:LLM_API_KEY="你的 DeepSeek Key"
$env:DASHSCOPE_API_KEY="你的阿里云百炼 Key"
python server.py --port 8765 --open
```

不设置 Key 也可以运行：AI 用规则模板，文件转写不可用，浏览器实时识别和本地功能正常。

### 4. 只开静态前端

```powershell
python -m http.server 8080 --bind 127.0.0.1
```

访问 `http://localhost:8080`。此时没有后端，AI / 云端转写不可用；页面会显示“未连接后端”。

## 后端接口

| 接口 | 方法 | 作用 | Key |
|---|---|---|---|
| `/api/health` | GET | 返回 AI/转写是否可用 | 不返回 Key |
| `/api/chat` | POST | OpenAI 兼容对话代理 | `LLM_API_KEY` |
| `/api/translate` | POST | 翻译代理 | `LLM_API_KEY` |
| `/api/transcribe` | POST | 音频转写（multipart） | `DASHSCOPE_API_KEY` |

环境变量：

```text
LLM_API_KEY=...
LLM_BASE=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
DASHSCOPE_API_KEY=...
DASHSCOPE_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
ASR_MODEL=qwen3-asr-flash
```

## 目录结构

```text
.
├─ index.html          前端单文件
├─ server.py           后端代理（页面 + API）
├─ 启动.bat            双击启动
├─ 启动.ps1            终端输入 Key、启动后端
├─ docs/
│  ├─ 项目说明文档.docx / .pdf
│  ├─ 需求文档.md
│  ├─ 原型说明.md
│  ├─ 测试用例与测试报告.xlsx
│  ├─ 部署说明.md
│  ├─ 演示视频脚本.md
│  ├─ 经验复盘.md
│  └─ screenshots/
└─ README.md
```

## 数据与隐私

- 课程、生词、词库、课件、设置：浏览器 `localStorage`（键 `zhizai.v4`）。
- 录音：IndexedDB（`zhizai-audio`），不上传。
- 只有主动使用在线翻译、AI、云端转写时，必要文本/音频才发送到后端及对应服务商。
- 页面源码中没有任何 API Key；历史版本残留的 `llmKey` / `asrKey` / `asrProxy` 会在启动时清除。

## 部署

### 本地 / 课堂演示

使用 `启动.bat`，地址 `http://127.0.0.1:8765`。麦克风需要 localhost 或 HTTPS。

### 纯静态 HTTPS

把 `index.html` 部署到 Netlify / GitHub Pages / Cloudflare Pages：

- 可以录音、浏览器实时识别、在线翻译、OCR、本地记录；
- **不能**使用 AI 总结、AI 问答、云端文件转写（静态托管不能运行 Python 后端）。

### 公网后端 + 静态前端

把 `server.py` 部署到 Render / Railway / Fly.io / VPS，配置环境变量，页面“服务与数据 → 后端服务地址”填公网 URL，即可在公开页面使用 AI/转写。

## 测试

- 页面内置 `?selftest=1` 初始化自测。
- 后端 `/api/health`、`/api/chat`、`/api/translate`、`/api/transcribe` 已用本地 mock 上游验证。
- 真实麦克风、真实 DeepSeek/阿里云调用受网络与 Key 限制，需在目标环境复测。
- 详细用例见 [测试报告](docs/05_测试用例与测试报告.xlsx)。

## 已知限制

- `file://` 不能录音，需 HTTPS 或 localhost。
- 浏览器实时识别主要依赖 Chrome/Edge 的云服务。
- `qwen3-asr-flash` 单文件 ≤5 分钟、Base64 后 ≤10MB；更长音频需异步 Filetrans。
- 纯静态部署没有后端，AI/转写不可用。
- 没有账号/云同步，换设备需 JSON 备份。

## 文档

- [项目说明文档（Word）](docs/项目说明文档.docx)
- [项目说明文档（PDF）](docs/项目说明文档.pdf)
- [需求文档](docs/02_需求文档.md)
- [原型说明](docs/03_原型说明.md)
- [代码说明](docs/04_代码说明_README.md)
- [部署说明](docs/06_部署说明.md)
- [操作手册（Word）](docs/09_操作手册_智在记录.docx)
- [操作手册（PDF）](docs/09_操作手册_智在记录.pdf)
- [操作手册（Markdown）](docs/09_操作手册.md)
- [经验复盘](docs/08_经验复盘.md)
- [经验复盘（Word）](docs/08_经验复盘_智在记录.docx)

## 说明

本项目用于课程学习与作品展示。使用第三方 API 时请遵守对应服务条款；不要把他人的 Key 写入公开仓库。
