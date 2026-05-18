"""Direct unit tests for OctenBaseModel / OctenRequestModel.

These pin the base-class contract independently of any concrete resource
model, so a regression that flips ``extra="forbid"`` back to ``"allow"``
on ``OctenRequestModel`` (or vice-versa for ``OctenBaseModel``) is caught
even if downstream resources fail to test the typo-guard themselves.
"""

import pytest
from pydantic import Field, ValidationError

from octen.models.base import OctenBaseModel, OctenRequestModel


class _FakeRequest(OctenRequestModel):
    """Minimal subclass exercising the request-side contract."""

    name: str = Field(..., description="name")
    count: int = Field(0, description="count")


class _FakeResponse(OctenBaseModel):
    """Minimal subclass exercising the response-side contract."""

    code: int = Field(..., description="code")


class TestOctenRequestModel:
    def test_known_fields_accepted(self):
        req = _FakeRequest(name="x", count=3)
        assert req.name == "x"
        assert req.count == 3

    def test_unknown_kwarg_rejected(self):
        with pytest.raises(ValidationError) as excinfo:
            _FakeRequest(name="x", typo_field=True)
        # Pydantic v2 error message — pin verbatim so a future migration
        # to a different validator can't silently change the user-facing
        # error string.
        assert "Extra inputs are not permitted" in str(excinfo.value)

    def test_multiple_unknown_kwargs_all_reported(self):
        with pytest.raises(ValidationError) as excinfo:
            _FakeRequest(name="x", typo_a=1, typo_b=2)
        msg = str(excinfo.value)
        assert "typo_a" in msg
        assert "typo_b" in msg

    def test_filter_pattern_for_loose_dicts(self):
        """The documented escape hatch in the class docstring actually works."""
        raw = {"name": "x", "count": 5, "stray_key": "ignored"}
        allowed = set(_FakeRequest.model_fields)
        clean = {k: v for k, v in raw.items() if k in allowed}
        req = _FakeRequest(**clean)
        assert req.name == "x"
        assert req.count == 5

    def test_inherits_validate_assignment(self):
        """Inherited config (validate_assignment=True) still applies."""
        req = _FakeRequest(name="x")
        with pytest.raises(ValidationError):
            req.count = "not-an-int"  # type: ignore[assignment]


class TestOctenBaseModel:
    def test_unknown_field_allowed_on_responses(self):
        """Response models must accept forward-compatible server fields."""
        resp = _FakeResponse(code=0, future_server_field="new-data")
        assert resp.code == 0
        # Field is retained on the instance even though not declared.
        assert getattr(resp, "future_server_field", None) == "new-data"

    def test_to_dict_excludes_none_by_default(self):
        resp = _FakeResponse(code=0)
        d = resp.to_dict()
        assert d == {"code": 0}
