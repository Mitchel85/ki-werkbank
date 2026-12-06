#!/usr/bin/env python3
"""Aktualisiert models.json fuer BrowserForge automatisch aus dem oeffentlichen
OpenRouter-Modellkatalog (kein API-Schluessel erforderlich).

Aufruf:
    python3 scripts/update_models.py
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "models.json"
OPENROUTER_URL = "https://openrouter.ai/api/v1/models"

EXCLUDE_SUBSTRINGS = (
    ":",
    "embed",
    "whisper",
    "tts",
    "dall-e",
    "sora",
    "moderation",
    "guard",
    "rerank",
    "realtime",
    "audio",
    "imagen",
    "veo",
    "lyria",
    "safeguard",
    "transcribe",
    "search-preview",
)

PROVIDER_MAP = {
    "openai": {"prefix": "openai/", "url": "https://api.openai.com/v1", "apiStyle": "openai", "limit": 6},
    "gemini": {"prefix": "google/", "url": "https://generativelanguage.googleapis.com/v1beta", "apiStyle": "gemini", "limit": 6},
    "anthropic": {"prefix": "anthropic/", "url": "https://api.anthropic.com/v1", "apiStyle": "anthropic", "limit": 6},
    "xai": {"prefix": "x-ai/", "url": "https://api.x.ai/v1", "apiStyle": "openai", "limit": 5},
    "mistral": {"prefix": "mistralai/", "url": "https://api.mistral.ai/v1", "apiStyle": "openai", "limit": 5},
    "deepseek": {"prefix": "deepseek/", "url": "https://api.deepseek.com/v1", "apiStyle": "openai", "limit": 5},
    "qwen": {"prefix": "qwen/", "url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "apiStyle": "openai", "limit": 5},
    "kimi": {"prefix": "moonshotai/", "url": "https://api.moonshot.cn/v1", "apiStyle": "openai", "limit": 5},
}

STATIC_PROVIDERS = {
    "groq": {
        "url": "https://api.groq.com/openai/v1",
        "apiStyle": "openai",
        "models": [
            {"value": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B Versatile"},
            {"value": "meta-llama/llama-4-scout-17b-16e-instruct", "label": "Llama 4 Scout 17B"},
            {"value": "qwen-qwq-32b", "label": "Qwen QwQ 32B"},
            {"value": "deepseek-r1-distill-llama-70b", "label": "DeepSeek R1 Distill 70B"},
            {"value": "llama-3.1-8b-instant", "label": "Llama 3.1 8B Instant"},
        ],
    },
    "ollama": {
        "url": "http://127.0.0.1:11434",
        "apiStyle": "ollama",
        "models": [
            {"value": "qwen3:14b", "label": "Qwen 3 14B (Local)"},
            {"value": "qwen2.5-coder:14b", "label": "Qwen 2.5 Coder 14B"},
            {"value": "llama3.3", "label": "Llama 3.3"},
            {"value": "gemma3:12b", "label": "Gemma 3 12B"},
            {"value": "deepseek-r1:14b", "label": "DeepSeek R1 14B"},
            {"value": "mistral", "label": "Mistral"},
        ],
    },
    "lmstudio": {
        "url": "http://localhost:1234/v1",
        "apiStyle": "openai",
        "models": [
            {"value": "local-model", "label": "Loaded Model (auto-detect)"},
        ],
    },
    "custom": {
        "url": "http://localhost:8080/v1",
        "apiStyle": "openai",
        "models": [
            {"value": "custom-model", "label": "Custom Model"},
        ],
    },
}


def is_chat_model(model_id: str) -> bool:
    low = model_id.lower()
    if any(tok in low for tok in EXCLUDE_SUBSTRINGS):
        return False
    return True


def clean_label(raw_name: str, is_first: bool = False) -> str:
    label = re.sub(r"^[^:]+:\s*", "", raw_name).strip()
    return f"⭐ {label}" if is_first else label


def main() -> None:
    req = urllib.request.Request(OPENROUTER_URL, headers={"User-Agent": "BrowserForge-ModelUpdater/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        catalog = json.loads(resp.read().decode("utf-8")).get("data", [])

    providers: dict[str, dict] = {}
    openrouter_picks: list[dict[str, str]] = []

    for key, cfg in PROVIDER_MAP.items():
        prefix = cfg["prefix"]
        matches = [
            m for m in catalog
            if isinstance(m.get("id"), str)
            and m["id"].startswith(prefix)
            and is_chat_model(m["id"])
        ]
        matches.sort(key=lambda m: (m.get("created") or 0, m["id"]), reverse=True)

        models = []
        seen = set()
        for m in matches:
            short_id = m["id"][len(prefix):]
            if short_id in seen:
                continue
            seen.add(short_id)
            models.append({
                "value": short_id,
                "label": clean_label(m.get("name") or short_id, is_first=len(models) == 0),
            })
            if len(models) <= 2 and key in ("openai", "gemini", "anthropic", "xai", "mistral", "deepseek", "qwen", "kimi"):
                openrouter_picks.append({
                    "value": m["id"],
                    "label": clean_label(m.get("name") or m["id"], is_first=len(models) == 1),
                })
            if len(models) >= cfg["limit"]:
                break

        providers[key] = {
            "url": cfg["url"],
            "apiStyle": cfg["apiStyle"],
            "models": models,
        }

    providers["groq"] = STATIC_PROVIDERS["groq"]
    providers["openrouter"] = {
        "url": "https://openrouter.ai/api/v1",
        "apiStyle": "openai",
        "models": openrouter_picks,
    }
    providers["ollama"] = STATIC_PROVIDERS["ollama"]
    providers["lmstudio"] = STATIC_PROVIDERS["lmstudio"]
    providers["custom"] = STATIC_PROVIDERS["custom"]

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": OPENROUTER_URL,
        "providers": providers,
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(providers)} providers, updated {payload['updated_at']})")


if __name__ == "__main__":
    main()
