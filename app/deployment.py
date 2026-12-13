"""Which environment the backend serves, and the wording that depends on it.

Set ``OGK_ENVIRONMENT=production`` to hide the lab notices on the web pages.
Any other value, or none, keeps the lab wording: the product has only been
accepted in the lab, so lab is the safe default.

Jinja pages use ``{% if ogk_is_lab() %}…{% else %}…{% endif %}``. Pages served
as plain files (sign-in, sign-up) mark the same choice with HTML comments:
``<!--ogk:lab-->lab text<!--ogk:else-->other text<!--/ogk:lab-->``.
"""

from __future__ import annotations

import os
import re

ENVIRONMENT_VARIABLE = "OGK_ENVIRONMENT"
LAB = "lab"
PRODUCTION = "production"

_LAB_BLOCK = re.compile(
    r"<!--ogk:lab-->(?P<lab>.*?)(?:<!--ogk:else-->(?P<other>.*?))?<!--/ogk:lab-->",
    re.DOTALL,
)


def environment() -> str:
    value = os.environ.get(ENVIRONMENT_VARIABLE, "").strip().lower()
    return PRODUCTION if value == PRODUCTION else LAB


def is_lab() -> bool:
    return environment() == LAB


def render_static_page(text: str) -> str:
    """Keep the lab or the other branch of each marked block, drop the markers."""
    lab = is_lab()

    def choose(match: re.Match[str]) -> str:
        return match.group("lab") if lab else (match.group("other") or "")

    return _LAB_BLOCK.sub(choose, text)


def install_template_globals(templates) -> None:
    """Expose the environment to a Jinja2Templates instance."""
    templates.env.globals["ogk_is_lab"] = is_lab
    templates.env.globals["ogk_environment"] = environment
