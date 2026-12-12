"""Application settings read from environment variables."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    whatsapp_token: str = field(default_factory=lambda: os.getenv("WHATSAPP_TOKEN", ""))
    phone_number_id: str = field(default_factory=lambda: os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""))
    verify_token: str = field(
        default_factory=lambda: os.getenv("WHATSAPP_VERIFY_TOKEN", "change-me")
    )
    use_claude: bool = field(
        default_factory=lambda: bool(
            os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")
        )
    )
    claude_model: str = field(default_factory=lambda: os.getenv("CLAUDE_MODEL", "claude-opus-5-5"))
    database_path: str = field(default_factory=lambda: os.getenv("DATABASE_PATH", "assistant.db"))
    knowledge_path: str = field(
        default_factory=lambda: os.getenv(
            "KNOWLEDGE_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "clinic_faq.md")
        )
    )

    @property
    def dry_run(self) -> bool:
        return not (self.whatsapp_token and self.phone_number_id)
