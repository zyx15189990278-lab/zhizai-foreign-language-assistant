#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智在记录 · 外语课堂学习助手 后端代理
- 托管 index.html
- /api/health       能力检测
- /api/chat         AI 总结/问答/翻译（OpenAI 兼容，Key 从环境变量读取）
- /api/translate    翻译代理
- /api/transcribe   阿里云百炼 qwen3-asr-flash 文件转写（Key 从环境变量读取）

Key 只存在后端进程的环境变量中，页面不会拿到。
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "index.html"

LLM_BASE = os.environ.get("LLM_BASE", "https://api.deepseek.com/v1").rstrip("/")
LLM_KEY = os.environ.get("LLM_API_KEY", "").strip()
LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat").strip()

DASHSCOPE_BASE = os.environ.get(
    "DASHSCOPE_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1"
).rstrip("/")
DASHSCOPE_KEY = os.environ.get("DASHSCOPE_API_KEY", "").strip()
ASR_MODEL = os.environ.get("ASR_MODEL", "qwen3-asr-flash").strip()

MAX_BODY = 60 * 1024 * 1024
MIME = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.end_headers()
    handler.wfile.write(raw)


def http_json(url: str, body: dict, headers: dict, timeout: int = 120) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    for key, value in headers.items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = {}
        message = (
            (payload.get("error") or {}).get("message")
            if isinstance(payload.get("error"), dict)
            else payload.get("message")
        )
        raise ApiError(exc.code, message or f"上游接口 HTTP {exc.code}")
    except urllib.error.URLError as exc:
        raise ApiError(502, f"无法连接上游接口：{exc.reason}")


def llm_endpoint() -> str:
    if LLM_BASE.endswith("/chat/completions"):
        return LLM_BASE
    return LLM_BASE + "/chat/completions"


def llm_chat(messages: list, temperature: float = 0.3) -> str:
    if not LLM_KEY:
        raise ApiError(503, "后端未配置 LLM_API_KEY，请在启动脚本中填写 DeepSeek Key")
    payload = http_json(
        llm_endpoint(),
        {"model": LLM_MODEL, "messages": messages, "temperature": temperature, "stream": False},
        {"Authorization": "Bearer " + LLM_KEY},
        timeout=120,
    )
    content = (
        payload.get("choices", [{}])[0].get("message", {}).get("content")
        if payload.get("choices")
        else ""
    )
    if isinstance(content, list):
        content = "".join(str((x or {}).get("text", "")) for x in content)
    if not content:
        raise ApiError(502, "AI 返回为空")
    return str(content)


def split_sentences(text: str, seconds: float = 0.0) -> list:
    text = (text or "").strip()
    if not text:
        return []
    parts = re.findall(r"[^.!?。！？\n]+[.!?。！？]?", text)
    parts = [p.strip() for p in parts if p.strip()]
    if not parts:
        parts = [text]
    total = sum(len(p) for p in parts) or 1
    acc = 0
    segments = []
    for part in parts:
        start = round(seconds * acc / total, 2) if seconds else 0
        acc += len(part)
        segments.append({"start": start, "end": 0, "text": part})
    return segments


def transcribe_audio(audio: bytes, filename: str, language: str) -> dict:
    if not DASHSCOPE_KEY:
        raise ApiError(503, "后端未配置 DASHSCOPE_API_KEY，请填写阿里云百炼 Key")
    ext = Path(filename or "").suffix.lower()
    mime = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".aac": "audio/aac",
        ".ogg": "audio/ogg",
        ".opus": "audio/opus",
        ".webm": "audio/webm",
        ".flac": "audio/flac",
        ".amr": "audio/amr",
    }.get(ext, "audio/wav")
    encoded = base64.b64encode(audio).decode("ascii")
    data_url = f"data:{mime};base64,{encoded}"
    if len(data_url) > 10 * 1024 * 1024:
        raise ApiError(413, "音频 Base64 后超过 10MB，请截取 5 分钟以内或压缩后再试")
    url = DASHSCOPE_BASE + "/chat/completions"
    payload = http_json(
        url,
        {
            "model": ASR_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "input_audio", "input_audio": {"data": data_url}}
                    ],
                }
            ],
            "stream": False,
            "asr_options": {"language": language or "en", "enable_itn": True},
        },
        {"Authorization": "Bearer " + DASHSCOPE_KEY},
        timeout=180,
    )
    content = (
        payload.get("choices", [{}])[0].get("message", {}).get("content")
        if payload.get("choices")
        else ""
    )
    if isinstance(content, list):
        content = "".join(str((x or {}).get("text", "")) for x in content)
    text = str(content or "").strip()
    if not text:
        raise ApiError(422, "云端没有返回识别文字")
    seconds = float((payload.get("usage") or {}).get("seconds") or 0)
    segments = split_sentences(text, seconds)
    return {"text": text, "segments": segments, "duration": seconds, "language": language or "en"}


def parse_multipart(content_type: str, body: bytes) -> dict:
    match = re.search(r'boundary="?([^";]+)"?', content_type or "")
    if not match:
        raise ApiError(400, "缺少 multipart boundary")
    boundary = b"--" + match.group(1).encode("ascii")
    fields = {}
    for part in body.split(boundary):
        if not part or part in (b"--", b"--\r\n"):
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        head, sep, data = part.partition(b"\r\n\r\n")
        if not sep:
            continue
        headers = head.decode("latin-1", "ignore")
        name_match = re.search(r'name="([^"]+)"', headers)
        if not name_match:
            continue
        name = name_match.group(1)
        file_match = re.search(r'filename="([^"]*)"', headers)
        fields[name] = {
            "filename": file_match.group(1) if file_match else "",
            "data": data,
        }
    return fields


class Handler(BaseHTTPRequestHandler):
    server_version = "ZhizaiBackend/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/api/health":
            json_response(
                self,
                200,
                {
                    "ok": True,
                    "llm": bool(LLM_KEY),
                    "asr": bool(DASHSCOPE_KEY),
                    "llm_model": LLM_MODEL if LLM_KEY else "",
                    "asr_model": ASR_MODEL if DASHSCOPE_KEY else "",
                    "version": "1.0",
                },
            )
            return
        if path.startswith("/api/"):
            json_response(self, 404, {"detail": "接口不存在"})
            return
        if path in ("", "/"):
            path = "/index.html"
        file_path = (ROOT / path.lstrip("/")).resolve()
        try:
            file_path.relative_to(ROOT)
        except ValueError:
            json_response(self, 403, {"detail": "禁止访问"})
            return
        if not file_path.is_file():
            json_response(self, 404, {"detail": "文件不存在"})
            return
        mime = MIME.get(file_path.suffix.lower()) or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        raw = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.cors()
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            json_response(self, 413, {"detail": "请求体为空或过大"})
            return
        body = self.rfile.read(length)
        try:
            if path == "/api/chat":
                payload = json.loads(body.decode("utf-8"))
                messages = payload.get("messages") or []
                if not isinstance(messages, list) or not messages:
                    raise ApiError(400, "messages 不能为空")
                content = llm_chat(messages)
                json_response(self, 200, {"content": content, "model": LLM_MODEL})
                return
            if path == "/api/translate":
                payload = json.loads(body.decode("utf-8"))
                text = str(payload.get("text") or "").strip()
                if not text:
                    raise ApiError(400, "text 不能为空")
                source = str(payload.get("source") or "auto")
                target = str(payload.get("target") or "zh-CN")
                content = llm_chat(
                    [
                        {"role": "system", "content": "你是专业翻译，只输出译文，不要解释。"},
                        {
                            "role": "user",
                            "content": f"把下面的文本从 {source} 翻译成 {target}：\n{text}",
                        },
                    ]
                )
                json_response(self, 200, {"translation": content, "model": LLM_MODEL})
                return
            if path == "/api/transcribe":
                fields = parse_multipart(self.headers.get("Content-Type", ""), body)
                file_info = fields.get("file")
                if not file_info or not file_info.get("data"):
                    raise ApiError(400, "缺少 file 字段")
                language_info = fields.get("language")
                language = (
                    language_info["data"].decode("utf-8", "ignore").strip()
                    if language_info
                    else "en"
                )
                result = transcribe_audio(
                    file_info["data"], file_info.get("filename", ""), language
                )
                json_response(self, 200, result)
                return
            json_response(self, 404, {"detail": "接口不存在"})
        except ApiError as exc:
            json_response(self, exc.status, {"detail": exc.message})
        except json.JSONDecodeError:
            json_response(self, 400, {"detail": "JSON 格式错误"})
        except Exception as exc:  # pragma: no cover
            json_response(self, 500, {"detail": f"后端异常：{exc}"})


def main():
    parser = argparse.ArgumentParser(description="智在记录后端")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="启动后打开浏览器")
    args = parser.parse_args()

    if not INDEX.exists():
        print("未找到 index.html，请把 server.py 与 index.html 放在同一目录。")
        return 1

    try:
        httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as exc:
        print(f"端口 {args.port} 启动失败：{exc}")
        return 1

    url = f"http://{args.host}:{args.port}/"
    print("=" * 64)
    print("智在记录后端已启动")
    print(f"页面：{url}")
    print(f"AI：{'已配置 ' + LLM_MODEL if LLM_KEY else '未配置 Key（规则模板）'}")
    print(f"文件转写：{'已配置 ' + ASR_MODEL if DASHSCOPE_KEY else '未配置 Key'}")
    print("按 Ctrl+C 停止")
    print("=" * 64)
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止…")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
