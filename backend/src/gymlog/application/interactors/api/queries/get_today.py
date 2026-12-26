"""Interactor for the "Today" screen."""

from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo

from personal_core.application.interactor import Query

from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.services.access import Actor
from gymlog.application.views.program import next_slot
from gymlog.application.views.program import program_summary
from gymlog.application.views.program import slot_view
from gymlog.application.views.session import session_header
from gymlog.domain.enums.training import SlotStatus
from gymlog.domain.stats import week_start
from gymlog.domain.stats import weekly


class GetTodayQuery(Query[Actor, dict[str, Any]]):
    """Open session, next day of the round and the week's progress."""

    def __init__(
        self,
        clock: IClock,
        programs: IProgramRepository,
        slots: ISlotRepository,
        sessions: ISessionRepository,
    ) -> None:
        """Initialize the interactor."""
        self._clock = clock
        self._programs = programs
        self._slots = slots
        self._sessions = sessions

    async def execute(self, input_data: Actor) -> dict[str, Any]:
        """Collect the screen."""
        owner_id = input_data.owner_id
        today = self._clock.now().astimezone(ZoneInfo(input_data.timezone)).date()
        active = await self._sessions.get_active(owner_id)
        monday = week_start(today)
        week = weekly(
            await self._sessions.finished(
                owner_id, since=monday, until=monday + timedelta(days=6)
            ),
            monday,
            monday,
        )[0]
        program_part = await self._program(owner_id)
        summary = program_part["program"]
        return {
            "date": today.isoformat(),
            "active_session": session_header(active) if active else None,
            **program_part,
            "weekly_summary": {
                "start": monday.isoformat(),
                "sessions": week.sessions,
                "target": summary["weekly_target"] if summary else None,
                "work_sets": week.work_sets,
                "cardio_seconds": week.cardio_seconds,
            },
        }

    async def _program(self, owner_id: Any) -> dict[str, Any]:
        program = await self._programs.get_active(owner_id)
        if program is None or program.id is None:
            return {
                "program": None,
                "next_slot": None,
                "available_days": [],
                "round_complete": False,
            }
        revision = await self._programs.revision(program.id, program.revision_no)
        slots = await self._slots.list_round(program.id, program.current_round)
        tree = revision.tree()
        days = []
        for slot in slots:
            day = tree.day(slot.day_key)
            if day is None:
                opened = await self._programs.revision_by_id(slot.revision_id)
                day = opened.tree().day(slot.day_key)
            days.append(
                {
                    **slot_view(slot),
                    "day_name": day.name if day else slot.day_name,
                    "exercise_count": len(day.items) if day else 0,
                    "set_count": day.set_count if day else 0,
                    "estimated_seconds": day.estimated_seconds() if day else 0,
                    "note": day.note if day else None,
                }
            )
        upcoming = next_slot(slots)
        return {
            "program": program_summary(program, revision),
            "next_slot": next(
                (d for d in days if upcoming and d["id"] == str(upcoming.id)), None
            ),
            "available_days": days,
            "round_complete": bool(slots)
            and all(s.status is not SlotStatus.PENDING for s in slots),
        }
