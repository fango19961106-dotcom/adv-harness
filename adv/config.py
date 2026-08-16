"""Config: resolve the default agent from env/config file, zero ceremony.

Resolution order:
  1. ADV_AGENT=shell:<cmd with {prompt}>     e.g. shell:claude -p {prompt}
  2. ADV_AGENT=openai:<base_url>|<model>     e.g. openai:http://localhost:11434/v1|qwen3
  3. config file ./adv/agent.json            {"type": "shell"|"openai", ...}
  4. default: ollama localhost               (works out of the box if installed)
"""
from __future__ import annotations
import json, os
from .agents import AgentAdapter, ShellAgent, OpenAICompatAgent, FnAgent

DEFAULT_CONFIG = {
    "type": "openai",
    "base_url": "http://localhost:11434/v1",
    "model": os.environ.get("ADV_MODEL", "qwen3:8b"),
}


def load_agent() -> AgentAdapter:
    env = os.environ.get("ADV_AGENT", "")
    if env.startswith("shell:"):
        return ShellAgent(env[6:])
    if env.startswith("openai:"):
        base, _, model = env[6:].partition("|")
        return OpenAICompatAgent(base, model or DEFAULT_CONFIG["model"])

    cfg_path = os.path.join(os.environ.get("ADV_HOME", "./adv"), "agent.json")
    cfg = DEFAULT_CONFIG
    if os.path.exists(cfg_path):
        cfg = json.load(open(cfg_path))

    if cfg["type"] == "shell":
        return ShellAgent(cfg["cmd"])
    if cfg["type"] == "openai":
        return OpenAICompatAgent(cfg["base_url"], cfg.get("model", DEFAULT_CONFIG["model"]))
    if cfg["type"] == "fn":
        return FnAgent(eval(cfg["fn"]))  # trusted local config only
    raise ValueError(f"unknown agent type: {cfg['type']}")
