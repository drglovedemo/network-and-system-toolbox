"""Finds the tools: every ``features/<name>/feature.py``. A tool that fails to load is still listed, with the error,
so the window shows an error page for it and everything else keeps working. Deleting a tool's folder just removes it.
"""
from __future__ import annotations

import importlib
import traceback
from dataclasses import dataclass
from pathlib import Path

from core import paths
from core.errors import explain


@dataclass
class Tool:
    id: str
    title: str
    order: int
    module: object | None           # the feature.py module, None when it failed to load
    error: str = ''                 # plain message when it failed
    details: str = ''               # the traceback, for a bug report

    def build(self, ctx):
        return self.module.build(ctx)


def features_dir() -> Path:
    return paths.code_dir() / 'features'


def discover(folder: Path | None = None, package: str = 'features') -> list[Tool]:
    folder = folder or features_dir()
    tools = []
    for entry in sorted(folder.iterdir()) if folder.is_dir() else []:
        if not (entry / 'feature.py').is_file() or entry.name.startswith(('_', '.')):
            continue
        try:
            module = importlib.import_module(f'{package}.{entry.name}.feature')
            tools.append(Tool(module.ID, module.title(), getattr(module, 'ORDER', 100), module))
        except Exception as error:
            tools.append(Tool(entry.name, entry.name.replace('_', ' ').title(), 1000, None, explain(error),
                              traceback.format_exc()))
    return sorted(tools, key=lambda tool: (tool.order, tool.title))
