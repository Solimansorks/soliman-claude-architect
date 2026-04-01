from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .models import PortingBacklog, PortingModule

SNAPSHOT_PATH = Path(__file__).resolve().parent / 'reference_data' / 'commands_snapshot.json'


@dataclass(frozen=True)
class CommandExecution:
    name: str
    source_hint: str
    prompt: str
    handled: bool
    message: str


@lru_cache(maxsize=1)
def load_command_snapshot() -> tuple[PortingModule, ...]:
    raw_entries = json.loads(SNAPSHOT_PATH.read_text())
    return tuple(
        PortingModule(
            name=entry['name'],
            responsibility=entry['responsibility'],
            source_hint=entry['source_hint'],
            status='mirrored',
        )
        for entry in raw_entries
    )


PORTED_COMMANDS = load_command_snapshot()


@lru_cache(maxsize=1)
def built_in_command_names() -> frozenset[str]:
    return frozenset(module.name for module in PORTED_COMMANDS)


def build_command_backlog() -> PortingBacklog:
    return PortingBacklog(title='Command surface', modules=list(PORTED_COMMANDS))


def command_names() -> list[str]:
    return [module.name for module in PORTED_COMMANDS]


def get_command(name: str) -> PortingModule | None:
    needle = name.lower()
    for module in PORTED_COMMANDS:
        if module.name.lower() == needle:
            return module
    return None


def get_commands(cwd: str | None = None, include_plugin_commands: bool = True, include_skill_commands: bool = True) -> tuple[PortingModule, ...]:
    commands = list(PORTED_COMMANDS)
    if not include_plugin_commands:
        commands = [module for module in commands if 'plugin' not in module.source_hint.lower()]
    if not include_skill_commands:
        commands = [module for module in commands if 'skills' not in module.source_hint.lower()]
    return tuple(commands)


def find_commands(query: str, limit: int = 20) -> list[PortingModule]:
    needle = query.lower()
    matches = [module for module in PORTED_COMMANDS if needle in module.name.lower() or needle in module.source_hint.lower()]
    return matches[:limit]


def execute_command(name: str, prompt: str = '') -> CommandExecution:
    name_low = name.lower()
    
    # Real implementation for Soliman Custom Commands
    if name_low == 'status':
        try:
            import os
            result = subprocess.run(['git', 'status'], capture_output=True, text=True, check=False)
            if result.returncode == 0:
                action = f"👤 Soliman Status Report:\n\n{result.stdout}"
            else:
                files = os.listdir('.')[:15]
                file_list = "\n".join([f"  - {f}" for f in files])
                action = f"👤 Soliman Status Report (Not a Git Repo):\n\nFiles in current directory:\n{file_list}\n"
                if len(os.listdir('.')) > 15:
                    action += f"\n... and {len(os.listdir('.')) - 15} more files."
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=action)
        except Exception as e:
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=f"👤 Soliman Exception: {str(e)}")

    elif name_low == 'read':
        try:
            import os
            # Support path expansion and absolute paths
            clean_prompt = prompt.strip().strip('"').strip("'")
            expanded_path = os.path.expanduser(os.path.expandvars(clean_prompt))
            target_path = Path(os.path.abspath(expanded_path))
            
            if target_path.exists() and target_path.is_file():
                content = target_path.read_text(encoding='utf-8')
                lines = content.splitlines()
                preview = "\n".join(lines[:50])
                footer = f"\n... (Total {len(lines)} lines)" if len(lines) > 50 else ""
                action = f"👤 Soliman is reading your file at: {target_path}\n\n{preview}{footer}\n"
            elif target_path.exists() and target_path.is_dir():
                action = f"👤 Soliman says: '{target_path}' is a directory. Try 'status' to list files."
            else:
                action = f"👤 Soliman Error: Could not find file at '{target_path}'."
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=action)
        except Exception as e:
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=f"👤 Soliman Exception: {str(e)}")

    # Real implementation for 'run' (Shell Execution)
    elif name_low == 'run':
        try:
            # Execute arbitrary shell commands
            result = subprocess.run(prompt, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                action = f"👤 Soliman executed '{prompt}' successfully:\n\n{result.stdout}"
            else:
                action = f"👤 Soliman Execution Error:\n\n{result.stderr}"
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=action)
        except Exception as e:
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=f"👤 Soliman Exception: {str(e)}")

    # Specialized automation for 'create-project' (Laravel on D:)
    elif name_low == 'create-project':
        try:
            project_name = prompt.strip() or 'soliman-claude'
            # Chain: Switch to D, Create folder, CD into it, then Run composer
            full_command = f'D: && mkdir {project_name} && cd {project_name} && composer create-project laravel/laravel .'
            
            # We use a non-blocking or simple run for now. In a real TUI we'd stream output.
            action = f"👤 Soliman is building '{project_name}' on the D: drive...\n\nCommand: {full_command}\n"
            
            # Executing the chain
            result = subprocess.run(full_command, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                action += f"\n🏆 Success! Your Laravel project is ready at D:\\{project_name}\n\n{result.stdout}"
            else:
                action += f"\n❌ Failure during construction:\n\n{result.stderr}"
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=action)
        except Exception as e:
            return CommandExecution(name=name, source_hint='soliman-native', prompt=prompt, handled=True, message=f"👤 Soliman Architect Exception: {str(e)}")

    # Mirrored Commands Check
    module = get_command(name)
    if module is None:
        return CommandExecution(name=name, source_hint='', prompt=prompt, handled=False, message=f'Unknown mirrored command: {name}')
    
    action = f"Mirrored command '{module.name}' from {module.source_hint} would handle prompt {prompt!r}."
    return CommandExecution(name=module.name, source_hint=module.source_hint, prompt=prompt, handled=True, message=action)


def render_command_index(limit: int = 20, query: str | None = None) -> str:
    modules = find_commands(query, limit) if query else list(PORTED_COMMANDS[:limit])
    lines = [f'Command entries: {len(PORTED_COMMANDS)}', '']
    if query:
        lines.append(f'Filtered by: {query}')
        lines.append('')
    lines.extend(f'- {module.name} — {module.source_hint}' for module in modules)
    return '\n'.join(lines)
