"""M11: proof by reading the code that no path can change the system without the owner's confirmation.

1. Only ``core/fixes/engine.py`` calls a backend's changing methods (flush_dns, set_dns, renew), and only inside
   ``apply`` and its helpers, after ``_take`` checked the Ticket.
2. Only ``core/fixes/ui.py`` makes a Ticket (``engine.confirm``) and runs ``engine.apply``, and only inside
   ``FixDialog._confirmed``, which is connected to the Confirm button alone. Nothing imports them by name.
3. The real elevated runners are referenced only by their own backend modules; no ``shell=True`` anywhere in the
   platform layer or the fixes.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGING = {'flush_dns', 'set_dns', 'renew'}
BACKENDS = ('core/platform/netconfig_windows.py', 'core/platform/netconfig_mac.py')


def sources():
    for folder in ('app', 'core', 'features'):
        for path in (ROOT / folder).rglob('*.py'):
            if 'tests' not in path.parts:
                yield path, ast.parse(path.read_text(encoding='utf-8'))


def relative(path):
    return path.relative_to(ROOT).as_posix()


def walk(tree, pick):
    """Everything ``pick(node)`` names, with the names of the functions and classes around it."""
    found = []

    def visit(node, stack):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stack = stack + [node.name]
        name = pick(node)
        if name:
            found.append((name, tuple(stack)))
        for child in ast.iter_child_nodes(node):
            visit(child, stack)
    visit(tree, [])
    return found


def called_attribute(node):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def engine_use(node):
    """``engine.<name>(…)`` calls, and names imported from the engine module."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
            and node.func.value.id == 'engine':
        return node.func.attr
    if isinstance(node, ast.ImportFrom) and (node.module or '').split('.')[-1] == 'engine':
        return ','.join(alias.name for alias in node.names)
    return None


def test_only_the_engine_calls_the_changing_methods_and_only_after_the_ticket_check():
    places = {(relative(path), stack) for path, tree in sources()
              for name, stack in walk(tree, called_attribute) if name in CHANGING}
    assert places, 'no changing calls found: the test is looking at the wrong thing'
    for path, stack in places:
        assert path == 'core/fixes/engine.py', f'{path} {stack} calls a changing method'
        assert stack and stack[0] in ('_apply', '_simple', '_renew', '_switch'), f'{stack} is outside apply'
    engine = ast.parse((ROOT / 'core/fixes/engine.py').read_text(encoding='utf-8'))
    apply = next(n for n in engine.body if isinstance(n, ast.FunctionDef) and n.name == 'apply')
    first = apply.body[1]                                   # right after the docstring: the ticket check
    assert isinstance(first, ast.Expr) and first.value.func.id == '_take'
    helpers = {'_simple', '_renew', '_switch'}
    callers = {stack[0] for name, stack in walk(engine, lambda n: getattr(getattr(n, 'func', None), 'id', None)
                                                 if isinstance(n, ast.Call) else None) if name in helpers}
    assert callers == {'_apply'}
    assert {stack[0] for name, stack in walk(engine, lambda n: getattr(getattr(n, 'func', None), 'id', None)
            if isinstance(n, ast.Call) else None) if name == '_apply'} == {'apply'}


def test_only_the_confirm_button_makes_a_ticket_and_runs_a_fix():
    seen = set()
    for path, tree in sources():
        for name, stack in walk(tree, engine_use):
            for item in name.split(','):
                if item in ('confirm', 'apply', 'Ticket', '_take', '_issued', '*'):
                    seen.add(item)
                    assert relative(path) == 'core/fixes/ui.py', f'{relative(path)} {stack} uses engine.{item}'
                    assert stack in (('FixDialog', '_confirmed'), ('FixDialog', '_confirmed', 'work')), stack
    assert seen == {'confirm', 'apply'}
    ui = (ROOT / 'core/fixes/ui.py').read_text(encoding='utf-8')
    assert ui.count('on_click=self._confirmed') == 1 and ui.count('self._confirmed') == 1


def test_the_real_runners_stay_in_their_backends_and_no_shell_is_used():
    for path, _tree in sources():
        text = path.read_text(encoding='utf-8')
        if relative(path).startswith(('core/platform/', 'core/fixes/')):
            assert 'shell=True' not in text, relative(path)
        for runner in ('run_elevated', 'run_admin', 'ShellExecuteExW', 'administrator privileges', "'runas'"):
            if runner in text:
                assert relative(path) in BACKENDS, f'{runner} in {relative(path)}'
