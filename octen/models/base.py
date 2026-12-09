"""Pydantic base models"""

from typing import Any, Dict
from pydantic import BaseModel, ConfigDict


class OctenBaseModel(BaseModel):
    """Base class for Octen RESPONSE models.

    Configuration:
        - ``extra="allow"`` — server may add forward-compatible fields without
          breaking existing clients; unknown response fields are retained.
        - ``populate_by_name=True`` — supports field aliases.
        - ``validate_assignment=True`` — re-validates on attribute mutation.

    For REQUEST bodies use :class:`OctenRequestModel` instead — request models
    intentionally reject unknown fields so caller-side typos fail fast at the
    SDK boundary rather than being silently sent to the server.
    """

    model_config = ConfigDict(
        extra="allow",
        populate_by_name=True,
        validate_assignment=True,
        # Keep NaN and infinity when dumping, so the HTTP client rejects them instead of sending null.
        ser_json_inf_nan="constants",
    )

    def to_dict(self, exclude_none: bool = True) -> Dict[str, Any]:
        """Convert to dictionary.

        Args:
            exclude_none: Whether to exclude None values.

        Returns:
            Dictionary representation.
        """
        return self.model_dump(exclude_none=exclude_none, by_alias=True)


class OctenRequestModel(OctenBaseModel):
    """Base class for Octen REQUEST body models.

    Identical to :class:`OctenBaseModel` except that ``extra="forbid"`` — any
    unknown kwarg raises a Pydantic ``ValidationError`` (message:
    ``"Extra inputs are not permitted"``) at construction time, instead of
    being silently forwarded to the server. This catches caller typos like
    ``url=`` instead of ``urls=`` at the SDK boundary.

    If you legitimately need to forward a loose dict that may contain extra
    keys, filter them before construction::

        allowed = set(ExtractRequest.model_fields)
        clean = {k: v for k, v in raw.items() if k in allowed}
        req = ExtractRequest(**clean)
    """

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        validate_assignment=True,
    )
