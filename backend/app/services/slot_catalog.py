"""
Каталог «профессиональных» слотов недельной программы.

Цель: недельный план должен походить на классическую программу (например,
фулбади 3 дня из профессиональных методичек), а не на подборку
«что попалось в пуле»:

    A: Румынская тяга · Жим гантелей сидя · Горизонтальная тяга блока ·
       Гоблет-приседание · Разгибание рук на трицепс · Сгибание на бицепс
    B: Жим ногами · Жим от груди в тренажёре · Тяга с упором · Сгибание ног ·
       Задняя дельта · Бицепс · Икры
    C: Приседания · Жим гантелей лёжа · Вертикальная тяга · Сгибание ног ·
       Махи в стороны · Бицепс

Слот описывается независимо от каталожных названий:
    - `group` — gross-группа (legs / chest / back / …);
    - `pattern` — конкретный паттерн движения;
    - `keywords` — RU/EN признаки движения в названии/оригинале;
    - `equipment` — допустимый инвентарь;
    - `role` — main / secondary / isolation;
    - `week_days` — в какие дни недели этот слот появляется;
    - `sets`, `reps`, `rir`, `tempo`, `rest_sec`, `note` — параметры из программы.

Слот подбирается к упражнениям каталога в `slot_planner.py` через
`match_score`: чем больше совпадений по признакам — тем выше приоритет.
Это позволяет искать нужное движение, даже если в БД оно названо иначе
(«Горизонтальная тяга на блоке» вместо «Тяга горизонтального блока сидя»).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProgramSlot:
    """Одно упражнение в программе недели."""

    key: str                     # стабильный код слота
    label: str                   # название как в программе
    group: str                   # gross-группа
    pattern: str                 # паттерн движения (см. similarity.pattern_category)
    week_days: tuple[int, ...]   # номера дней недели (1..7)
    role: str = "main"           # main | secondary | isolation
    keywords: tuple[str, ...] = ()
    equipment: tuple[str, ...] = ()
    sets: int = 3
    reps: str = "6-10"
    rir: int = 2
    tempo: str = "3-0-1-0"
    rest_sec: int = 120
    note: str = ""
    # Повторяется ли слот в разных днях (бицепс в A/B/C — допускается).
    repeats_in_week: bool = False

    @property
    def volume_key(self) -> str:
        return self.role


@dataclass(frozen=True)
class WeekProgram:
    """Программа недели: набор слотов и метаданные фазы."""

    code: str
    label: str
    level: str | None
    weekly_days: tuple[int, ...]
    slots: tuple[ProgramSlot, ...]
    warmup_sets: tuple[tuple[int, int], ...] = ((2, 5), (2, 8))
    warmup_rest_sec: int = 60
    phase: str = "calibration"
    phase_note: str = (
        "Неделя 1 — калибровка: подбери вес на нижнюю границу каждого диапазона, "
        "оставляя в запасе на одно повторение больше, чем потом."
    )
    tempo_note: str = "Темп 3-0-1-0: 3 с опускание, 0 с пауза в растяжении, "
    "1 с подъём, 0 с пауза в сокращении."
    rir_note: str = "RIR: неделя 1 → 3; со 2-й недели → 2."

    def slots_for(self, day_of_week: int) -> list[ProgramSlot]:
        return [slot for slot in self.slots if day_of_week in slot.week_days]

    @property
    def days(self) -> tuple[int, ...]:
        return self.weekly_days


# ─── Полные программы ───────────────────────────────────────────────────────

FULL_BODY_3 = WeekProgram(
    code="full_body_3",
    label="Фулбади · 3 дня",
    level="beginner",
    weekly_days=(1, 3, 5),
    slots=(
        # ── День A: тяга бедра + жим на плечи + тяга + присед в кубке + руки ──
        ProgramSlot(
            key="a_rdl", label="Румынская тяга", group="legs", pattern="hinge",
            week_days=(1,), role="main", keywords=("румынск", "romanian"),
            equipment=("dumbbell", "barbell"), sets=3, reps="8-12", rest_sec=120,
            tempo="3-1-1-0", note="Таз назад, колени слегка согнуты, гантели близко к ногам; "
            "остановись до того, как спина начнёт округляться.",
        ),
        ProgramSlot(
            key="a_ohp", label="Жим гантелей сидя", group="shoulders", pattern="vertical_push",
            week_days=(1,), role="main",
            keywords=("dumbbell shoulder press", "seated dumbbell press", "жим гантелей сидя"),
            equipment=("dumbbell",), sets=3, reps="8-12", rest_sec=120,
        ),
        ProgramSlot(
            key="a_row", label="Тяга горизонтального блока", group="back", pattern="horizontal_pull",
            week_days=(1,), role="main", keywords=("горизонтальн", "тяга"),
            equipment=("cable",), sets=3, reps="8-12", rest_sec=120, tempo="3-0-1-1",
        ),
        ProgramSlot(
            key="a_goblet", label="Гоблет-приседание", group="legs", pattern="squat",
            week_days=(1,), role="main", keywords=("кубков", "goblet"),
            equipment=("dumbbell", "kettlebells"), sets=2, reps="10-15", rest_sec=120,
            note="Держи гантель у груди и опускайся между коленями.",
        ),
        ProgramSlot(
            key="a_tri", label="Разгибание рук на трицепс", group="triceps", pattern="extension",
            week_days=(1,), role="isolation", keywords=("разгибание", "трицепс"),
            equipment=("cable",), sets=2, reps="10-15", rest_sec=60, tempo="2-0-1-1",
        ),
        ProgramSlot(
            key="a_bicep", label="Сгибание рук с гантелями на бицепс", group="biceps",
            pattern="curl", week_days=(1, 3, 5), role="isolation",
            keywords=("dumbbell biceps curl", "сгибание рук с гантелями",
                      "сгибание на бицепс с гантелями", "сгибание рук с гантелями на бицепс"),
            equipment=("dumbbell",), sets=2, reps="10-15", rest_sec=60,
            repeats_in_week=True,
        ),
        # ── День B: жим ногами + жим груди в тренажёре + тяга с упором + ноги + дельты + икры
        ProgramSlot(
            key="b_legpress", label="Жим ногами", group="legs", pattern="squat",
            week_days=(3,), role="main",
            keywords=("leg press", "жим ногами"),
            equipment=("machine",), sets=3, reps="8-12", rest_sec=120,
        ),
        ProgramSlot(
            key="b_chestpress", label="Жим от груди сидя в тренажёре", group="chest",
            pattern="horizontal_push", week_days=(3,), role="main",
            keywords=("жим", "груди"), equipment=("machine",), sets=3, reps="8-12",
            rest_sec=120,
        ),
        ProgramSlot(
            key="b_row_supported", label="Тяга с упором грудью", group="back",
            pattern="horizontal_pull", week_days=(3,), role="main",
            keywords=("chest supported", "с упором грудью", "с упором на груд"),
            equipment=("machine", "cable"), sets=3, reps="8-12", rest_sec=120,
            tempo="3-0-1-1",
        ),
        ProgramSlot(
            key="b_legcurl", label="Сгибание ног сидя", group="legs", pattern="leg_raise",
            week_days=(3, 5), role="isolation",
            keywords=("seated leg curl", "сгибание ног сидя", "сгибание ног лёжа",
                      "lying leg curl", "сгибание ног"),
            equipment=("machine",), sets=2, reps="10-15", rest_sec=90,
            repeats_in_week=True,
        ),
        ProgramSlot(
            key="b_reardelt", label="Разведение на заднюю дельту", group="shoulders",
            pattern="fly", week_days=(3,), role="isolation",
            keywords=("задн", "дельт", "пучок", "rear delt"),
            equipment=("machine", "cable", "dumbbell"), sets=2, reps="12-20", rest_sec=60,
            tempo="2-0-1-1",
        ),
        ProgramSlot(
            key="b_calf", label="Жим ногами на икры", group="legs", pattern="calf_raise",
            week_days=(3,), role="isolation",
            keywords=("calf press", "calf raise", "жим ногами на икры", "подъём на носки",
                      "икры", "голени"),
            equipment=("machine",), sets=2, reps="10-15", rest_sec=60, tempo="2-2-1-0",
        ),
        # ── День C: приседания + жим гантелей на горизонтальной скамье + вертикальная тяга
        ProgramSlot(
            key="c_squat", label="Приседания со штангой", group="legs", pattern="squat",
            week_days=(5,), role="main",
            keywords=("barbell full squat", "barbell squat", "приседания со штангой"),
            equipment=("barbell",), sets=3, reps="6-10", rest_sec=150,
            note="Единственное упражнение со штангой в программе. Со штангой пока рано? "
            "Возьми вместо него сумо-приседания с гантелью и оставь их на все 8 недель.",
        ),
        ProgramSlot(
            key="c_bench", label="Жим гантелей лёжа на горизонтальной скамье",
            group="chest", pattern="horizontal_push", week_days=(5,), role="main",
            keywords=("dumbbell bench press", "жим гантелей лёжа", "жим гантелей лежа"),
            equipment=("dumbbell", "dumbbells"), sets=2, reps="8-12", rest_sec=120,
        ),
        ProgramSlot(
            key="c_latpull", label="Тяга верхнего блока к груди", group="back",
            pattern="vertical_pull", week_days=(5,), role="main",
            keywords=("верхнего блока", "верхний блок", "вертикальн", "lat pulldown"),
            equipment=("cable",), sets=3, reps="8-12", rest_sec=120, tempo="3-0-1-1",
            note="Тяни гриф к верху груди, не отклоняясь сильно назад.",
        ),
        ProgramSlot(
            key="c_lateral", label="Разведение гантелей в стороны", group="shoulders",
            pattern="fly", week_days=(5,), role="isolation",
            keywords=("lateral raise", "разведение гантелей в стороны",
                      "махи гантелей в стороны", "разведение в стороны"),
            equipment=("dumbbell",), sets=2, reps="12-20", rest_sec=60, tempo="2-0-1-1",
        ),
    ),
)


def program_for(days: int, level: str | None = None) -> WeekProgram | None:
    """Программа под число тренировок (пока — 3-дневное фулбади)."""
    if days == 3:
        return FULL_BODY_3
    return None
