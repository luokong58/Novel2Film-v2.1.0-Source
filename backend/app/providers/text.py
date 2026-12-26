"""No credentials in the API schema. Remote generation needs two explicit opt-ins."""

import os, json, re, urllib.request
from app.services.chapters import ChapterError

import sys
from pathlib import Path
from dotenv import dotenv_values

_config_dir = (
    Path(os.environ["LOCALAPPDATA"]) / "Novel2Film" / "config"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[3]
)
_defaults = dotenv_values(_config_dir / ".env", interpolate=False)


def config(key, default=""):
    return os.environ.get(key, _defaults.get(key) or default)


NAMES = ["mock", "local", "openai", "gemini", "claude"]


def profile(name):
    if name not in NAMES:
        raise ChapterError(422, "PROVIDER", "未知模型渠道")
    if name == "mock":
        return dict(name=name, model="Mock · 规则演示", configured=True)
    model = config(name.upper() + "_MODEL", "")
    enabled = name == "local" or (
        config("N2F_ALLOW_CLOUD") == "1" and bool(config(name.upper() + "_API_KEY"))
    )
    valid = bool(re.fullmatch(r"[\w.:-]{1,120}", model))
    return dict(
        name=name, model=model if valid else "", configured=bool(valid and enabled)
    )


def choose(name, consent, stage="analysis", size=0):
    if name == "auto":
        preferred = config("N2F_AUTO_" + stage.upper(), "local")
        try:
            limit = int(config("LOCAL_CHAR_LIMIT", "30000"))
        except ValueError:
            limit = 0
        name = (
            "local"
            if preferred == "local" and size <= limit and profile("local")["configured"]
            else "mock"
        )
        reason = "按阶段设置、原文字数上限及本地配置选择，不自动付费"
    else:
        reason = "用户指定"
    p = profile(name)
    if not p["configured"] or (name not in ("mock", "local") and not consent):
        raise ChapterError(409, "DISABLED", "渠道未配置或尚未授权外发及费用")
    return dict(**p, reason=reason)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def generate(p, prompt):
    name = p["name"]
    model = p["model"]
    key = config(name.upper() + "_API_KEY", "")
    headers = {"Content-Type": "application/json"}
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if name == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers["x-goog-api-key"] = key
        body = {"contents": [{"parts": [{"text": prompt}]}]}
    elif name == "claude":
        url = "https://api.anthropic.com/v1/messages"
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        body["max_tokens"] = 8192
    elif name == "local":
        url = "http://127.0.0.1:1234/v1/chat/completions"
    elif name == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers["Authorization"] = "Bearer " + key
    else:
        raise ValueError
    req = urllib.request.Request(
        url, json.dumps(body, ensure_ascii=False).encode(), headers
    )
    with urllib.request.build_opener(
        urllib.request.ProxyHandler({}), NoRedirect()
    ).open(req, timeout=60) as response:
        obj = json.loads(response.read(2_000_000))
    if name == "gemini":
        answer = obj["candidates"][0]["content"]["parts"][0]["text"]
    elif name == "claude":
        answer = obj["content"][0]["text"]
    else:
        answer = obj["choices"][0]["message"]["content"]
    return json.loads(answer.strip().removeprefix("```json").removesuffix("```"))
