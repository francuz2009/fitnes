from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

MediaTypeLiteral = Literal["image", "video_link", "gif"]


class ExerciseMediaCreate(BaseModel):
    media_type: MediaTypeLiteral
    url: HttpUrl = Field(description="Ссылка на видео/картинку (YouTube, Vimeo, S3, CDN)")
    poster_url: HttpUrl | None = Field(
        default=None,
        description="Превью для видео. Для image/gif не используется.",
    )
    caption: str | None = Field(default=None, max_length=500)
    is_primary: bool = False

    @model_validator(mode="after")
    def _validate_poster(self) -> "ExerciseMediaCreate":
        if self.poster_url and self.media_type != "video_link":
            raise ValueError("poster_url применим только для media_type='video_link'")
        return self


class ExerciseMediaUpdate(BaseModel):
    """Все поля опциональны — обновляем только переданные."""
    media_type: MediaTypeLiteral | None = None
    url: HttpUrl | None = None
    poster_url: HttpUrl | None = None
    caption: str | None = Field(default=None, max_length=500)
    is_primary: bool | None = None


class ExerciseMediaResponse(BaseModel):
    id: int
    exercise_id: int
    media_type: str
    url: str
    poster_url: str | None
    caption: str | None
    is_primary: bool
    updated_at: str

    model_config = {"from_attributes": True}