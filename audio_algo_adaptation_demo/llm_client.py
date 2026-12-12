"""
零外部依赖的 OpenAI 兼容大模型客户端（纯 Python 3 标准库）。
原生适配：
- DeepSeek 官方 API (https://api.deepseek.com/v1, deepseek-chat / deepseek-reasoner)
- 企业内网自部署模型（vLLM / SGLang / Ollama / One-API / LiteLLM，如 Qwen2.5/Qwen3 / DeepSeek 私有化版）
- 通义千问百炼 / Azure OpenAI / OpenAI 等任意兼容端点

自动读取同目录下的 .env 文件（若存在），优先级：系统环境变量 > .env 文件。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


class OpenAICompatClient:
    def __init__(self, base_dir: Path | None = None) -> None:
        if base_dir is not None:
            load_dotenv(base_dir / ".env")

        # 同时兼容 DEEPSEEK_API_KEY 与通用 LLM_API_KEY
        self.api_key = (
            os.environ.get("LLM_API_KEY", "").strip()
            or os.environ.get("DEEPSEEK_API_KEY", "").strip()
        )
        self.base_url = os.environ.get(
            "LLM_BASE_URL", "https://api.deepseek.com/v1"
        ).rstrip("/")
        self.model = os.environ.get("LLM_MODEL", "deepseek-chat").strip()

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        json_mode: bool = False,
        temperature: float = 0.1,
        timeout: int = 60,
    ) -> str:
        if not self.enabled:
            raise RuntimeError("未配置 LLM_API_KEY 或 DEEPSEEK_API_KEY")

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {e.code}: {body[:300]}") from e

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        raw = self.chat(
            system_prompt, user_prompt, json_mode=True, temperature=temperature
        ).strip()
        # 兼容部分自部署模型可能包裹 ```json ... ``` 代码块的情况
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.startswith("json"):
                raw = raw[4:].strip()
        return json.loads(raw)
