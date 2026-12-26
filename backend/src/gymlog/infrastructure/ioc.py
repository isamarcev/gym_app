"""Infrastructure dependencies provider."""

from dishka import Provider
from dishka import Scope
from dishka import provide

from gymlog.application.interfaces.catalog import IExerciseCatalog
from gymlog.application.interfaces.clock import IClock
from gymlog.application.interfaces.init_data import IInitDataVerifier
from gymlog.application.interfaces.repositories.exercise import IExerciseRepository
from gymlog.application.interfaces.repositories.journal import IAuditRepository
from gymlog.application.interfaces.repositories.journal import IImportRepository
from gymlog.application.interfaces.repositories.journal import IMeasurementRepository
from gymlog.application.interfaces.repositories.journal import IMutationRepository
from gymlog.application.interfaces.repositories.owner import IAuthSessionRepository
from gymlog.application.interfaces.repositories.owner import IOwnerRepository
from gymlog.application.interfaces.repositories.program import IProgramRepository
from gymlog.application.interfaces.repositories.program import ISlotRepository
from gymlog.application.interfaces.repositories.session import ISessionRepository
from gymlog.application.interfaces.sheet_reader import ISheetReader
from gymlog.infrastructure.catalog.reader import JsonExerciseCatalog
from gymlog.infrastructure.clock import SystemClock
from gymlog.infrastructure.postgres.repositories import exercise
from gymlog.infrastructure.postgres.repositories import journal
from gymlog.infrastructure.postgres.repositories import owner
from gymlog.infrastructure.postgres.repositories import program
from gymlog.infrastructure.postgres.repositories import session
from gymlog.infrastructure.sheets.reader import SheetReader
from gymlog.infrastructure.telegram.init_data import HmacInitDataVerifier


class InfrastructureProvider(Provider):
    """Provider for infrastructure layer dependencies."""

    clock = provide(SystemClock, provides=IClock, scope=Scope.APP)
    catalog = provide(JsonExerciseCatalog, provides=IExerciseCatalog, scope=Scope.APP)
    sheets = provide(SheetReader, provides=ISheetReader, scope=Scope.APP)
    verifier = provide(
        HmacInitDataVerifier, provides=IInitDataVerifier, scope=Scope.APP
    )

    scope = Scope.REQUEST

    owners = provide(owner.OwnerRepository, provides=IOwnerRepository)
    auth_sessions = provide(
        owner.AuthSessionRepository, provides=IAuthSessionRepository
    )
    exercises = provide(exercise.ExerciseRepository, provides=IExerciseRepository)
    programs = provide(program.ProgramRepository, provides=IProgramRepository)
    slots = provide(program.SlotRepository, provides=ISlotRepository)
    sessions = provide(session.TrainingSessionRepository, provides=ISessionRepository)
    mutations = provide(journal.MutationRepository, provides=IMutationRepository)
    audit = provide(journal.AuditRepository, provides=IAuditRepository)
    measurements = provide(
        journal.MeasurementRepository, provides=IMeasurementRepository
    )
    imports = provide(journal.ImportRepository, provides=IImportRepository)
