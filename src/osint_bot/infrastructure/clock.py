from datetime import datetime


def local_now() -> datetime:
    """Naive local wall-clock time, the same value datetime.now() gave before PR2.

    Kept naive on purpose: stored timestamps and SQL date comparisons depend on it.
    """
    return datetime.now().astimezone().replace(tzinfo=None)
