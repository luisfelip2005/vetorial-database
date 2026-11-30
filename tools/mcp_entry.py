#!/usr/bin/env python3
"""Entrada do MCP project_memory para allowlist corporativa do Antigravity.

A allowlist enterprise aceita apenas `command` e `args`. Este launcher fixa
cwd, PYTHONPATH e cache do HuggingFace dentro do projeto antes de iniciar o
servidor, sem depender de `env` ou `cwd` na configuração do host.
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".opencode" / "knowledge-stack"
CACHE = ROOT / ".cache" / "huggingface"

os.chdir(ROOT)
os.environ["PYTHONPATH"] = str(RUNTIME) + (
    os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""
)
os.environ.setdefault("HF_HOME", str(CACHE))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
sys.path.insert(0, str(RUNTIME))

runpy.run_module("vector_memory.mcp_server", run_name="__main__")
