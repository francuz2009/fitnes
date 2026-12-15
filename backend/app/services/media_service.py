"""
CRUD медиа для упражнений (ТЗ 3.7).

Правила:
  - Только ссылки, без загрузки файлов.
  - Версионирование не требуется: PUT перезаписывает url, updated_at обновляется.
  - is_primary = True → сброс у остальных медиа этого упражнения (один primary).
  - poster_url только для media_type='video_link'.
"""
import logging

from sqlalchemy.orm import Session

from app.models import Exercise, ExerciseMedia
from app.schemas.media import ExerciseMediaCreate, ExerciseMediaUpdate

logger = logging.getLogger(__name__)

VALID_MEDIA_TYPES = {"image", "video_link", "gif"}


def _fetch_exercise_or_404(exercise_id: int, db: Session) -> Exercise:
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not ex:
        raise LookupError(f"Упражнение id={exercise_id} не найдено")
    return ex


def _fetch_media_or_404(
    exercise_id: int, media_id: int, db: Session,
) -> ExerciseMedia:
    media = (
        db.query(ExerciseMedia)
        .filter(
            ExerciseMedia.id == media_id,
            ExerciseMedia.exercise_id == exercise_id,
        )
        .first()
    )
    if not media:
        raise LookupError(
            f"Медиа id={media_id} не найдено для упражнения id={exercise_id}"
        )
    return media


def _clear_other_primary(
    exercise_id: int, keep_media_id: int | None, db: Session,
) -> None:
    """Снимает is_primary у всех медиа упражнения, кроме keep_media_id."""
    q = db.query(ExerciseMedia).filter(
        ExerciseMedia.exercise_id == exercise_id,
        ExerciseMedia.is_primary.is_(True),
    )
    if keep_media_id is not None:
        q = q.filter(ExerciseMedia.id != keep_media_id)
    q.update({"is_primary": False}, synchronize_session=False)


def _to_dict(media: ExerciseMedia) -> dict:
    return {
        "id": media.id,
        "exercise_id": media.exercise_id,
        "media_type": media.media_type.value if hasattr(media.media_type, "value") else str(media.media_type),
        "url": media.url,
        "poster_url": media.poster_url,
        "caption": media.caption,
        "is_primary": media.is_primary,
        "updated_at": media.updated_at.isoformat() if media.updated_at else None,
    }


def list_media(exercise_id: int, db: Session) -> list[dict]:
    _fetch_exercise_or_404(exercise_id, db)
    rows = (
        db.query(ExerciseMedia)
        .filter(ExerciseMedia.exercise_id == exercise_id)
        .order_by(ExerciseMedia.is_primary.desc(), ExerciseMedia.id.asc())
        .all()
    )
    return [_to_dict(m) for m in rows]


def create_media(
    exercise_id: int, data: ExerciseMediaCreate, db: Session,
) -> dict:
    _fetch_exercise_or_404(exercise_id, db)

    if data.media_type not in VALID_MEDIA_TYPES:
        raise ValueError(f"media_type должен быть одним из {VALID_MEDIA_TYPES}")

    media = ExerciseMedia(
        exercise_id=exercise_id,
        media_type=data.media_type,
        url=str(data.url),
        poster_url=str(data.poster_url) if data.poster_url else None,
        caption=data.caption,
        is_primary=data.is_primary,
    )
    db.add(media)
    db.flush()

    if data.is_primary:
        _clear_other_primary(exercise_id, keep_media_id=media.id, db=db)

    db.commit()
    db.refresh(media)

    logger.info(
        "media created: exercise_id=%s media_id=%s type=%s is_primary=%s",
        exercise_id, media.id, data.media_type, data.is_primary,
    )
    return _to_dict(media)


def update_media(
    exercise_id: int,
    media_id: int,
    data: ExerciseMediaUpdate,
    db: Session,
) -> dict:
    """
    Актуализация существующего медиа. Не создаёт новую запись.
    При is_primary=True сбрасывает primary у остальных.
    """
    _fetch_exercise_or_404(exercise_id, db)
    media = _fetch_media_or_404(exercise_id, media_id, db)

    patch = data.model_dump(exclude_unset=True)
    if not patch:
        raise ValueError("Нет полей для обновления")

    # Нормализация URL и валидация media_type
    if "media_type" in patch:
        if patch["media_type"] not in VALID_MEDIA_TYPES:
            raise ValueError(f"media_type должен быть одним из {VALID_MEDIA_TYPES}")
        media.media_type = patch["media_type"]

    if "url" in patch:
        media.url = str(patch["url"])
    if "poster_url" in patch:
        media.poster_url = str(patch["poster_url"]) if patch["poster_url"] else None
    if "caption" in patch:
        media.caption = patch["caption"]

    # Валидация: poster_url только для video_link (учитываем итоговый media_type)
    final_type = patch.get("media_type", media.media_type)
    final_type_str = final_type.value if hasattr(final_type, "value") else str(final_type)
    if media.poster_url and final_type_str != "video_link":
        raise ValueError("poster_url применим только для media_type='video_link'")

    if "is_primary" in patch and patch["is_primary"]:
        media.is_primary = True
        _clear_other_primary(exercise_id, keep_media_id=media.id, db=db)
    elif "is_primary" in patch and patch["is_primary"] is False:
        media.is_primary = False

    db.commit()
    db.refresh(media)

    logger.info(
        "media updated: exercise_id=%s media_id=%s fields=%s",
        exercise_id, media_id, list(patch.keys()),
    )
    return _to_dict(media)


def delete_media(exercise_id: int, media_id: int, db: Session) -> dict:
    """
    Удаляет медиа. Если удаляемый был primary — новый primary не назначается
    автоматически (тренер выбирает явно через update).
    """
    _fetch_exercise_or_404(exercise_id, db)
    media = _fetch_media_or_404(exercise_id, media_id, db)

    was_primary = media.is_primary
    media_type = media.media_type.value if hasattr(media.media_type, "value") else str(media.media_type)

    db.delete(media)
    db.commit()

    logger.info(
        "media deleted: exercise_id=%s media_id=%s was_primary=%s",
        exercise_id, media_id, was_primary,
    )
    return {
        "deleted": True,
        "media_id": media_id,
        "exercise_id": exercise_id,
        "was_primary": was_primary,
        "media_type": media_type,
    }


def set_primary(exercise_id: int, media_id: int, db: Session) -> dict:
    """Удобный алиас для update_media с is_primary=True."""
    _fetch_exercise_or_404(exercise_id, db)
    media = _fetch_media_or_404(exercise_id, media_id, db)

    media.is_primary = True
    _clear_other_primary(exercise_id, keep_media_id=media.id, db=db)
    db.commit()
    db.refresh(media)

    logger.info("media set primary: exercise_id=%s media_id=%s", exercise_id, media_id)
    return _to_dict(media)