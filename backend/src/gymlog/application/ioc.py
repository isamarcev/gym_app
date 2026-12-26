"""Application dependencies provider."""

from dishka import Provider
from dishka import Scope
from dishka import provide_all

from gymlog.application.interactors.api.commands.apply_session_event import (
    ApplySessionEventCommand,
)
from gymlog.application.interactors.api.commands.import_history import (
    ApplyImportCommand,
)
from gymlog.application.interactors.api.commands.import_history import (
    RevertImportCommand,
)
from gymlog.application.interactors.api.commands.import_history import (
    StageImportCommand,
)
from gymlog.application.interactors.api.commands.login import DevLoginCommand
from gymlog.application.interactors.api.commands.login import LogoutCommand
from gymlog.application.interactors.api.commands.login import TelegramLoginCommand
from gymlog.application.interactors.api.commands.program_action import (
    ProgramActionCommand,
)
from gymlog.application.interactors.api.commands.save_exercise import (
    CreateExerciseCommand,
)
from gymlog.application.interactors.api.commands.save_exercise import (
    EditExerciseCommand,
)
from gymlog.application.interactors.api.commands.save_measurements import (
    SaveMeasurementsCommand,
)
from gymlog.application.interactors.api.commands.save_program import (
    CreateProgramCommand,
)
from gymlog.application.interactors.api.commands.save_program import (
    PublishRevisionCommand,
)
from gymlog.application.interactors.api.commands.save_settings import (
    SaveSettingsCommand,
)
from gymlog.application.interactors.api.commands.start_session import (
    StartSessionCommand,
)
from gymlog.application.interactors.api.queries.authenticate import AuthenticateQuery
from gymlog.application.interactors.api.queries.export_data import ExportDataQuery
from gymlog.application.interactors.api.queries.get_me import GetMeQuery
from gymlog.application.interactors.api.queries.get_programs import GetProgramQuery
from gymlog.application.interactors.api.queries.get_programs import ListProgramsQuery
from gymlog.application.interactors.api.queries.get_sessions import GetSessionQuery
from gymlog.application.interactors.api.queries.get_sessions import ListSessionsQuery
from gymlog.application.interactors.api.queries.get_stats import ComparisonQuery
from gymlog.application.interactors.api.queries.get_stats import ExerciseStatsQuery
from gymlog.application.interactors.api.queries.get_stats import ListMeasurementsQuery
from gymlog.application.interactors.api.queries.get_stats import WeeklyStatsQuery
from gymlog.application.interactors.api.queries.get_today import GetTodayQuery
from gymlog.application.interactors.api.queries.list_exercises import ListExercisesQuery
from gymlog.application.interactors.api.queries.list_imports import ListImportsQuery
from gymlog.application.services.access import AccessService
from gymlog.application.services.mutation_guard import MutationGuard
from gymlog.application.services.previous_results import PreviousResults
from gymlog.application.services.template_resolver import TemplateResolver


class ApplicationProvider(Provider):
    """Provider for application layer dependencies."""

    scope = Scope.REQUEST

    services = provide_all(
        AccessService, MutationGuard, PreviousResults, TemplateResolver
    )

    commands = provide_all(
        ApplyImportCommand,
        ApplySessionEventCommand,
        CreateExerciseCommand,
        CreateProgramCommand,
        DevLoginCommand,
        EditExerciseCommand,
        LogoutCommand,
        ProgramActionCommand,
        PublishRevisionCommand,
        RevertImportCommand,
        SaveMeasurementsCommand,
        SaveSettingsCommand,
        StageImportCommand,
        StartSessionCommand,
        TelegramLoginCommand,
    )

    queries = provide_all(
        AuthenticateQuery,
        ComparisonQuery,
        ExerciseStatsQuery,
        ExportDataQuery,
        GetMeQuery,
        GetProgramQuery,
        GetSessionQuery,
        GetTodayQuery,
        ListExercisesQuery,
        ListImportsQuery,
        ListMeasurementsQuery,
        ListProgramsQuery,
        ListSessionsQuery,
        WeeklyStatsQuery,
    )
