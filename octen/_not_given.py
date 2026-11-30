"""Sentinel for "leave this field unchanged" in update calls, where None means "send null"."""


class NotGiven:
    """Type of :data:`NOT_GIVEN`. Falsy, and the only instance is ``NOT_GIVEN``."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "NOT_GIVEN"


NOT_GIVEN = NotGiven()
