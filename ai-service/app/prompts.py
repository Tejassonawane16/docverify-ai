"""Loads prompt templates from versioned files (prompts/<version>/<task>.md).

Prompts are kept out of the code so they can be reviewed, versioned in Git and compared
in Phase 4. Each file has a "# system" and a "# user" section; {{name}} placeholders are
filled in at run time.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings

TASKS = ("classify", "extract", "verify", "report")


class PromptError(ValueError):
    pass


@dataclass(frozen=True)
class Prompt:
    task: str
    version: str
    system: str
    user: str

    def render(self, **values: str) -> tuple[str, str]:
        def fill(template: str) -> str:
            def sub(m: re.Match) -> str:
                key = m.group(1)
                if key not in values:
                    raise PromptError(
                        f"Missing value for {{{{{key}}}}} in {self.version}/{self.task}"
                    )
                return str(values[key])

            return re.sub(r"\{\{\s*(\w+)\s*\}\}", sub, template)

        return fill(self.system), fill(self.user)


def _split(text: str, path: Path) -> tuple[str, str]:
    parts = re.split(r"^# (system|user)\s*$", text, flags=re.M)
    sections = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    if "system" not in sections or "user" not in sections:
        raise PromptError(f"{path} needs a '# system' and a '# user' section")
    return sections["system"], sections["user"]


def load_prompt(task: str, version: str | None = None) -> Prompt:
    settings = get_settings()
    version = version or settings.prompt_version
    path = Path(settings.prompts_dir) / version / f"{task}.md"
    if not path.is_file():
        raise PromptError(f"Prompt not found: {version}/{task}.md")
    system, user = _split(path.read_text(encoding="utf-8"), path)
    return Prompt(task, version, system, user)


def available_versions() -> list[str]:
    root = Path(get_settings().prompts_dir)
    return sorted(p.name for p in root.iterdir() if p.is_dir() and (p / "verify.md").exists())
