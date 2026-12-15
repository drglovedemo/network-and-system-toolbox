"""Finds the tools: every ``features/<name>/feature.py``. A tool that fails to load is still listed, with the error,
so the window shows an error page for it and everything else keeps working. Deleting a tool's folder just removes it.

Sidebar place: a tool may say ``GROUP`` ('top', 'network' or 'computer') and ``ICON`` (a Lucide name in
``core/assets/icons``) in its feature.py; tools that don't are placed by ``GROUPS`` / ``ICONS`` below, and an unknown
tool goes under This computer with the generic icon.
"""
from __future__ import annotations

import importlib
import traceback
from dataclasses import dataclass
from pathlib import Path

from core import paths
from core.errors import explain


GROUP_ORDER = ('top', 'network', 'computer')     # 'top' has no heading (Overview, Slow internet)
DEFAULT_GROUP = 'computer'
DEFAULT_ICON = 'activity'
GROUPS = {'overview': 'top', 'wizard': 'top',
          'latency': 'network', 'dns': 'network', 'speedtest': 'network', 'traceroute': 'network',
          'public_ip': 'network', 'connections': 'network', 'wifi': 'network', 'lan_devices': 'network',
          'disk_health': 'computer', 'battery': 'computer', 'storage': 'computer', 'startup_apps': 'computer'}
ICONS = {'overview': 'activity', 'wizard': 'stethoscope', 'latency': 'timer', 'dns': 'signpost',
         'speedtest': 'arrow-down-up', 'traceroute': 'route', 'public_ip': 'globe-lock', 'connections': 'cable',
         'wifi': 'wifi', 'lan_devices': 'router', 'disk_health': 'hard-drive', 'battery': 'battery-medium',
         'storage': 'folder-tree', 'startup_apps': 'power'}


@dataclass
class Tool:
    id: str
    title: str
    order: int
    module: object | None           # the feature.py module, None when it failed to load
    error: str = ''                 # plain message when it failed
    details: str = ''               # the traceback, for a bug report

    @property
    def group(self) -> str:
        group = getattr(self.module, 'GROUP', None) or GROUPS.get(self.id, DEFAULT_GROUP)
        return group if group in GROUP_ORDER else DEFAULT_GROUP

    @property
    def icon(self) -> str:
        return getattr(self.module, 'ICON', None) or ICONS.get(self.id, DEFAULT_ICON)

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
