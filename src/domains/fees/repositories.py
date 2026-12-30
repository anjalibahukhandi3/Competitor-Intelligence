"""Fee readings — persistence layer only."""

from src.domains.evidence.job_state import JobStateRepository
from src.domains.fees.models import FeeReading


class FeeReadingRepository(JobStateRepository[FeeReading]):
    """All database operations for the FeeReading entity."""

    model = FeeReading
