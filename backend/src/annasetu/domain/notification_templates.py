"""Email and Web Push text for action-needed alerts (notifications spec, D90, D105).

Templates are versioned config (`notification_templates_v1`), one per type and
language, with `{param}` slots filled from the notification's params (ids,
counts, times only: never an address or personal data, D27). The inbox text is
rendered by the PWA instead.
"""

import string
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from annasetu.config.loader import VersionedConfig

DEFAULT_LANGUAGE = "en"
EMAIL_SUBJECT_FALLBACK = "AnnaSetu: action needed"
_SNS_SUBJECT_MAX = 99  # SNS email subjects: ASCII, under 100 characters


class _Blank(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return ""


@dataclass(frozen=True)
class Message:
    title: str
    body: str
    link: str
    email_subject: str
    email_body: str


@dataclass(frozen=True)
class Templates:
    version: str
    templates: Mapping[str, Mapping[str, Mapping[str, str]]]
    link_label: Mapping[str, str]

    @classmethod
    def from_config(cls, cfg: VersionedConfig) -> "Templates":
        return cls(
            version=cfg.version,
            templates=cfg.data["templates"],
            link_label=cfg.data.get("linkLabel", {}),
        )

    def render(
        self, type_: str, language: str | None, params: Mapping[str, Any], link: str
    ) -> Message:
        lang = language if language in self.templates else DEFAULT_LANGUAGE
        table = self.templates[lang]
        tpl = table.get(type_) or table["default"]
        values = _Blank({k: v for k, v in params.items() if isinstance(v, (int, float, str))})
        fmt = string.Formatter()
        title = " ".join(fmt.vformat(tpl["title"], (), values).split())
        text = " ".join(fmt.vformat(tpl["body"], (), values).split())
        label = self.link_label.get(lang, "Open")
        body = f"{text}\n\n{label}: {link}"
        ascii_title = title.isascii() and 0 < len(title) <= _SNS_SUBJECT_MAX
        subject = title if ascii_title else EMAIL_SUBJECT_FALLBACK
        email_body = body if ascii_title else f"{title}\n\n{body}"
        return Message(
            title=title, body=body, link=link, email_subject=subject, email_body=email_body
        )
