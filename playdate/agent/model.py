"""Structured decisions through the user's saved Codex CLI authentication."""
import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from pydantic import BaseModel, Field, model_validator


class AgentError(RuntimeError):
    pass


class ToolCall(BaseModel):
    name: str
    arguments_json: str


class Decision(BaseModel):
    tool_calls: list[ToolCall] = Field(max_length=3)
    reply: str | None

    @model_validator(mode='after')
    def one_action(self):
        if bool(self.tool_calls) == bool(self.reply):
            raise ValueError('Return tool calls or a nonempty reply')
        return self


def strict_schema(value):
    if isinstance(value, list):
        return [strict_schema(v) for v in value]
    if not isinstance(value, dict):
        return value
    value = {k: strict_schema(v) for k, v in value.items() if k != 'default'}
    if value.get('type') == 'object':
        value['additionalProperties'] = False
        value['required'] = list(value.get('properties', {}))
    return value


def executable():
    configured = os.getenv('CODEX_BIN', '')
    found = shutil.which(configured or 'codex')
    if found:
        return found
    arch = 'aarch64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x86_64'
    system = {'Darwin': 'macos', 'Linux': 'linux', 'Windows': 'windows'}.get(platform.system())
    binary = 'codex.exe' if system == 'windows' else 'codex'
    for editor in ('.vscode', '.vscode-insiders'):
        matches = sorted((Path.home() / editor / 'extensions').glob(f'openai.chatgpt-*/bin/{system}-{arch}/{binary}'), reverse=True)
        for candidate in matches:
            if candidate.is_file():
                return str(candidate)
    raise AgentError('Codex CLI was not found. Install it or set CODEX_BIN, then run codex login.')


def decide(prompt):
    with tempfile.TemporaryDirectory(prefix='little-plans-') as directory:
        root = Path(directory)
        schema, output = root / 'schema.json', root / 'answer.json'
        schema.write_text(json.dumps(strict_schema(Decision.model_json_schema())))
        command = [executable(), 'exec', '--ignore-user-config', '--ignore-rules', '--ephemeral',
                   '--sandbox', 'read-only', '--skip-git-repo-check', '--color', 'never',
                   '--output-schema', str(schema), '--output-last-message', str(output)]
        if os.getenv('CODEX_MODEL'):
            command += ['--model', os.environ['CODEX_MODEL']]
        command += ['--disable', 'shell_tool', '--disable', 'apps', '--disable', 'browser_use',
                    '--disable', 'computer_use', '--disable', 'multi_agent', '--disable', 'code_mode_host',
                    '-c', 'web_search="disabled"', '-']
        environment = {k: v for k, v in os.environ.items() if not k.endswith('API_KEY')}
        try:
            result = subprocess.run(command, input=prompt, text=True, capture_output=True,
                                    cwd=root, env=environment, timeout=120)
        except subprocess.TimeoutExpired:
            raise AgentError('Codex took too long. Your conversation is saved. Retry or use the manual planner.') from None
        except OSError:
            raise AgentError('Could not launch Codex. Check CODEX_BIN and your CLI installation.') from None
        if result.returncode or not output.is_file():
            raise AgentError('Codex could not complete the request. Check codex login status, network access, and account limits. Your conversation is saved.')
        try:
            return Decision.model_validate_json(output.read_text())
        except ValueError:
            raise AgentError('The model returned an invalid decision. Please retry or use the manual planner.') from None
