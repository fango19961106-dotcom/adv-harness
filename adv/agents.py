"""Agent adapters: pluggable execution backends.

Any OpenAI-compatible endpoint, any CLI agent, any function.
The harness does not care what runs your agents.
"""
from __future__ import annotations
import json, os, shlex, subprocess
from typing import Callable, Optional, Protocol


class AgentAdapter(Protocol):
    def run(self, prompt: str) -> str: ...


class FnAgent:
    """Wrap any callable: FnAgent(lambda p: f"echo: {p}")"""
    def __init__(self, fn: Callable[[str], str]):
        self.fn = fn
    def run(self, prompt: str) -> str:
        return self.fn(prompt)


class ShellAgent:
    """Run a CLI agent command with the prompt as {prompt}.

    Example (hermes one-shot):
        ShellAgent("hermes chat -q {prompt} -m glm-5.2:cloud "
                   "--provider ollama-cloud --max-turns 8 --yolo")
    Example (claude code):
        ShellAgent("claude -p {prompt} --output-format text")
    The prompt is safely single-quoted; {prompt} placeholder required.
    """
    def __init__(self, cmd_template: str, timeout: int = 600):
        if "{prompt}" not in cmd_template:
            raise ValueError("cmd_template must contain {prompt}")
        self.cmd_template = cmd_template
        self.timeout = timeout

    def run(self, prompt: str) -> str:
        cmd = self.cmd_template.replace("{prompt}", shlex.quote(prompt))
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True,
                               text=True, timeout=self.timeout)
            return (r.stdout or "") + (r.stderr or "")
        except subprocess.TimeoutExpired:
            return "VERDICT: REJECT\nREASON: agent timeout"


class OpenAICompatAgent:
    """Any OpenAI-compatible chat endpoint (ollama, vllm, lmstudio, api keys)."""
    def __init__(self, base_url: str, model: str,
                 api_key: Optional[str] = None, timeout: int = 300):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.timeout = timeout

    def run(self, prompt: str) -> str:
        import urllib.request
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 400,
        }).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.api_key}"} if self.api_key
                    else {"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                d = json.loads(resp.read())
            return d["choices"][0]["message"]["content"]
        except Exception as e:
            return f"VERDICT: REJECT\nREASON: agent error: {e}"
