import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.child_context import ChildContextOut
from app.models import LookStatus, OrderStatus


class ThemeOut(BaseModel):
    id: str
    title_ru: str
    learning_goal: str
    age_range: str
    archetype: str = ""
    jungian_mechanism: str = ""
    story_beats: list[str] = Field(default_factory=list)


class WhoOption(BaseModel):
    id: str
    title_ru: str


class ClassOut(BaseModel):
    id: str
    title_ru: str
    line: str
    hint: str
    promise: str
    age_range: str
    weight: Literal["ordinary", "careful", "adult"]
    fact_stands: bool = False
    detail_optional: bool = False
    conflicts: list[str] = Field(default_factory=list)
    focus_options: list[str] = Field(default_factory=list)
    ask_scene: bool = False
    who: list[WhoOption] = Field(default_factory=list)


class DoorOut(BaseModel):
    id: str
    title_ru: str
    line: str
    classes: list[ClassOut]


class StyleOut(BaseModel):
    id: str
    title_ru: str


class LookOut(BaseModel):
    style_id: str
    title_ru: str
    status: LookStatus
    image_url: str | None = None
    updated_at: datetime | None = None


class CharacterOut(BaseModel):
    id: uuid.UUID
    name: str
    age: int | None = None
    photo_url: str
    context: ChildContextOut = Field(default_factory=ChildContextOut)
    looks: list[LookOut] = Field(default_factory=list)


class UserOut(BaseModel):
    telegram_user_id: int
    first_name: str
    last_name: str | None = None
    username: str | None = None
    photo_url: str | None = None


class MeOut(BaseModel):
    user: UserOut
    characters: list[CharacterOut]
    books_balance: int = 0
    gift_available: bool = False
    books_purchased: int = 0
    amount_paid_minor: int = 0
    referral_code: str = ""
    referral_link: str | None = None
    payments_enabled: bool = False
    locale: str = "ru"
    support_username: str | None = None


class PaymentOut(BaseModel):
    id: uuid.UUID
    pack_size: int
    amount_minor: int
    currency: str
    status: str
    provider: str


class BookOut(BaseModel):
    id: uuid.UUID
    title: str
    cover_url: str | None = None
    created_at: datetime


class InviteeOut(BaseModel):
    first_name: str
    username: str | None = None
    photo_url: str | None = None


class ReferralsOut(BaseModel):
    count: int
    bonus_books: int
    invited: list[InviteeOut]


class OrderCreateResponse(BaseModel):
    id: uuid.UUID
    status: OrderStatus


class OrderOut(BaseModel):
    id: uuid.UUID
    status: OrderStatus
    progress_percent: int
    page_count: int | None = None
    preview_urls: list[str] | None = None
    pdf_url: str | None = None
    error_message: str | None = None
    created_at: datetime


class CastMember(BaseModel):
    id: str
    source_person_id: str | None = None
    name: str
    kind: Literal["child", "adult", "animal"] = "adult"
    who: str = ""
    look: str = ""
    on_stage: bool = True
    pages: list[int] = Field(default_factory=list)


class StoryPage(BaseModel):
    page: int
    text: str
    illustration_scene: str = ""
    camera: str = ""
    in_frame: list[str] = Field(default_factory=list)
    light: str = ""
    prop_state: str = ""
    setting: str = ""
    props: str = ""


class StoryBook(BaseModel):
    title: str
    hero_name: str
    pages: list[StoryPage]
    cast: list[CastMember] = Field(default_factory=list)
    adult_note: str = ""
    cover_scene: str = ""
    cover_camera: str = ""
    cover_in_frame: list[str] = Field(default_factory=list)
    palette: str = ""
    props: str = ""


class GenerationProgress(BaseModel):
    status: Literal[
        "generating_text",
        "generating_images",
        "building_pdf",
        "done",
        "failed",
    ]
    progress_percent: int = Field(ge=0, le=100)
