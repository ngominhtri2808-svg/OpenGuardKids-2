"""Which approved age 6–11 category rules the agent applies."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.catalog import CategoryCode


Access = Literal["ALLOW", "LIMIT", "BLOCK"]
# Field, label and familiar examples for the parent's form.
CATEGORY_FIELDS = (
    ("education", "Giáo dục", "Khan Academy, Wikipedia, Word…"),
    ("entertainment", "Giải trí", "YouTube, Netflix, Spotify…"),
    ("social", "Mạng xã hội", "Facebook, TikTok, Zalo…"),
    ("games", "Trò chơi", "Minecraft, Roblox, Steam…"),
    ("age_inappropriate", "Không phù hợp lứa tuổi", "Nội dung người lớn, cờ bạc, trò chuyện với người lạ"),
)


class CategoryFilterPolicy(BaseModel):
    """Defaults repeat ``classification_policy_6_11_v1.json``.

    LIMIT means usable only while the child's quota and schedule allow it. The
    UNCLASSIFIED group has no field: its catalogue entries are signals rather
    than addresses, so the agent cannot match them.
    """

    model_config = ConfigDict(extra="forbid")

    education: Access = "ALLOW"
    entertainment: Access = "LIMIT"
    social: Access = "LIMIT"
    games: Access = "LIMIT"
    age_inappropriate: Access = "BLOCK"

    def access(self, category: CategoryCode) -> str:
        return getattr(self, category.casefold(), "ALLOW")
