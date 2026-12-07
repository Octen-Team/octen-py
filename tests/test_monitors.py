"""Monitor API resource (sync). Responses are trimmed production samples in tests/data/monitors."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from octen import NOT_GIVEN, Octen, OctenValidationError
from octen.core.exceptions import OctenAPIError
from octen.core.http_client import HTTPClient
from octen.models.monitor import MonitorResponse
from octen.resources.monitors import MonitorsResource

DATA = Path(__file__).parent / "data" / "monitors"
SECRET = "octen_whsec_000G40O40K30E209185GO38E1S8124GJ2GAHC5OO34D1M70T3OFG"


def sample(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))


@pytest.fixture
def http():
    m = MagicMock(spec=HTTPClient)
    m.request.return_value = sample("get")
    return m


@pytest.fixture
def monitors(http):
    return MonitorsResource(http)


def sent(http):
    return http.request.call_args.kwargs


# --- M: request shapes -------------------------------------------------------


def test_m1_create_topic(monitors, http):
    http.request.return_value = sample("create_topic")
    r = monitors.create(type="topic", topic={"query": "solid-state battery"}, name="n")
    k = sent(http)
    assert (k["method"], k["endpoint"]) == ("POST", "/monitors")
    assert k["json"] == {"type": "topic", "topic": {"query": "solid-state battery"}, "name": "n"}
    assert k["idempotent"] is False
    assert r.data.monitor_id == "mon_01M8NP83R1SBH54JK9QNCSFBZW"
    assert r.data.first_run_id == "run_01M8NP83R1SBH54JK9QNGPB9RR"
    assert r.request_id == "2026113007382745605UAK9R5NT"


def test_m2_list(monitors, http):
    http.request.return_value = sample("list")
    r = monitors.list(status="active", limit=5, name="bat")
    k = sent(http)
    assert (k["method"], k["endpoint"]) == ("GET", "/monitors")
    assert k["params"] == {"status": "active", "limit": 5, "name": "bat"}
    assert k.get("json") is None
    assert k.get("idempotent", True) is True
    assert len(r.data.monitors) == 1 and r.data.monitors[0].monitor_id


def test_m3_get(monitors, http):
    r = monitors.get("mon_1")
    k = sent(http)
    assert (k["method"], k["endpoint"]) == ("GET", "/monitors/mon_1")
    assert r.data.status == "active"


def test_m4_update(monitors, http):
    http.request.return_value = sample("update_pause")
    r = monitors.update("mon_1", status="paused")
    k = sent(http)
    assert (k["method"], k["endpoint"], k["json"], k["idempotent"]) == ("PATCH", "/monitors/mon_1", {"status": "paused"}, False)
    assert r.data.status == "paused"


def test_m4b_update_without_secret_in_response(monitors, http):
    http.request.return_value = sample("update_change_url")
    r = monitors.update("mon_1", webhook={"url": "https://example.com/octen-sdk-live-2"})
    assert r.data.webhook.url == "https://example.com/octen-sdk-live-2"
    assert r.data.webhook.secret is None


def test_m5_delete(monitors, http):
    http.request.return_value = sample("delete")
    r = monitors.delete("mon_1")
    k = sent(http)
    assert (k["method"], k["endpoint"], k["idempotent"]) == ("DELETE", "/monitors/mon_1", False)
    assert r.data.monitor_id == "mon_01M8NP83R1SBH54JK9QNCSFBZW" and r.data.status == "deleted"


def test_m6_trigger(monitors, http):
    http.request.return_value = sample("trigger")
    r = monitors.trigger("mon_1")
    k = sent(http)
    assert (k["method"], k["endpoint"], k["idempotent"]) == ("POST", "/monitors/mon_1/trigger", False)
    assert r.data.run_id == "run_01M8NP8BM7A6CBZ82S4X3T56HJ" and r.data.status == "queued"


def test_m7_list_runs(monitors, http):
    http.request.return_value = sample("list_runs")
    r = monitors.list_runs("mon_1", status="completed", order_by="time_asc", only_changed=True, only_notified=True,
                           limit=10, cursor="c")
    k = sent(http)
    assert (k["method"], k["endpoint"]) == ("GET", "/monitors/mon_1/runs")
    assert k["params"] == {"status": "completed", "order_by": "time_asc", "only_changed": True, "only_notified": True,
                           "limit": 10, "cursor": "c"}
    assert len(r.data.runs) == 1


def test_m7b_list_runs_keeps_positional_limit_and_cursor(monitors, http):
    # Signature before only_changes was removed: (monitor_id, status, order_by, only_changes, limit, cursor, timeout).
    http.request.return_value = sample("list_runs")
    monitors.list_runs("mon_1", "completed", "time_asc", None, 10, "c", 5.0)
    k = sent(http)
    assert k["params"] == {"status": "completed", "order_by": "time_asc", "limit": 10, "cursor": "c"}
    assert k["timeout"] == 5.0


@pytest.mark.parametrize("call", [
    lambda m: m.list_runs("mon_1", only_changes=True),
    lambda m: m.list_runs("mon_1", None, None, False),
])
def test_m7c_only_changes_is_refused_with_its_replacements(monitors, http, call):
    with pytest.raises(TypeError, match="only_changed=True .* only_notified=True"):
        call(monitors)
    http.request.assert_not_called()


@pytest.mark.parametrize("field", ["only_changed", "only_notified"])
def test_m7d_new_run_filters_are_keyword_only(monitors, http, field):
    http.request.return_value = sample("list_runs")
    with pytest.raises(TypeError):
        monitors.list_runs("mon_1", None, None, None, None, None, None, True)
    monitors.list_runs("mon_1", **{field: False})
    assert sent(http)["params"] == {field: False}


def test_m8_get_run(monitors, http):
    http.request.return_value = sample("get_run")
    r = monitors.get_run("mon_1", "run_9")
    assert (sent(http)["method"], sent(http)["endpoint"]) == ("GET", "/monitors/mon_1/runs/run_9")
    assert r.data.status == "completed" and r.data.kind == "create"
    assert r.data.items and r.data.items[0].url


def test_m9_list_events(monitors, http):
    http.request.return_value = sample("list_events")
    r = monitors.list_events("mon_1", run_id="run_9", limit=20)
    k = sent(http)
    assert (k["method"], k["endpoint"], k["params"]) == ("GET", "/monitors/mon_1/events", {"run_id": "run_9", "limit": 20})
    assert r.data.events[0].event_id and r.data.next_cursor


def test_m10_unknown_fields_are_kept(monitors, http):
    body = sample("get")
    body["data"]["future_field"] = 1
    http.request.return_value = body
    assert monitors.get("mon_1").data.future_field == 1


def test_client_exposes_monitors():
    c = Octen(api_key="k")
    assert isinstance(c.monitors, MonitorsResource)
    c.close()


# --- T: PATCH tri-state ------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs,body",
    [
        ({"name": "x"}, {"name": "x"}),
        ({"name": None}, {"name": None}),
        ({"name": ""}, {"name": ""}),
        ({"type": "topic"}, {"type": "topic"}),
        ({"condition": None}, {"condition": None}),
        ({"webhook": None}, {"webhook": None}),
        ({"email": None}, {"email": None}),
        ({"metadata": None}, {"metadata": None}),
        ({"topic": {"include_domains": None}}, {"topic": {"include_domains": None}}),
        ({"webhook": {"rotate_secret": True}}, {"webhook": {"rotate_secret": True}}),
    ],
    ids=["T1", "T1b", "T1c", "T1d", "T2", "T3", "T4", "T5", "T6", "T7"],
)
def test_t_update_tri_state(monitors, http, kwargs, body):
    monitors.update("m", **kwargs)
    assert sent(http)["json"] == body


@pytest.mark.parametrize("field", ["status", "type", "topic", "page", "schedule"])
def test_t_update_model_refuses_null_where_the_api_does(field):
    from octen.models.monitor import MonitorUpdateRequest

    with pytest.raises(ValueError, match=field):
        MonitorUpdateRequest(**{field: None})
    assert MonitorUpdateRequest(name=None).model_dump(exclude_unset=True) == {"name": None}


def test_t_not_given_is_the_default(monitors, http):
    monitors.update("m", name="x", condition=NOT_GIVEN, metadata=NOT_GIVEN)
    assert sent(http)["json"] == {"name": "x"}


# --- V: local validation -----------------------------------------------------

TOPIC = {"query": "q"}


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"type": "feed", "topic": TOPIC}, "type"),
        ({"type": "topic"}, "topic"),
        ({"type": "page"}, "page"),
        ({"type": "topic", "topic": {"query": "  "}}, "topic.query"),
        ({"type": "topic", "topic": {"query": "x" * 501}}, "topic.query"),
        ({"type": "page", "page": {"urls": []}}, "page.urls"),
        ({"type": "page", "page": {"urls": [f"https://a.com/{i}" for i in range(11)]}}, "page.urls"),
        ({"type": "page", "page": {"urls": ["ftp://a.com"]}}, "page.urls.0"),
        ({"type": "page", "page": {"urls": ["https://a.com/" + "é" * 1100]}}, "page.urls.0"),
        ({"type": "topic", "topic": {"query": "q", "output_schema": [{"field_name": "f", "field_type": "string"}] * 21}}, "topic.output_schema"),
        ({"type": "page", "page": {"urls": ["https://a.com"], "output_schema": [{"field_name": "f" * 65, "field_type": "string"}]}}, "page.output_schema.0.field_name"),
        ({"type": "page", "page": {"urls": ["https://a.com"], "output_schema": [{"field_name": "f", "field_type": "date"}]}}, "page.output_schema.0.field_type"),
        ({"type": "topic", "topic": TOPIC, "name": "n" * 257}, "name"),
        ({"type": "topic", "topic": TOPIC, "condition": "c" * 1001}, "condition"),
        ({"type": "topic", "topic": TOPIC, "metadata": {f"k{i}": "v" for i in range(9)}}, "metadata"),
        ({"type": "topic", "topic": TOPIC, "metadata": {"k" * 17: "v"}}, "metadata"),
        ({"type": "topic", "topic": TOPIC, "metadata": {"k": "v" * 513}}, "metadata"),
        ({"type": "topic", "topic": TOPIC, "email": {"to": []}}, "email.to"),
        ({"type": "topic", "topic": TOPIC, "email": {"to": ["a@b.co"] * 6}}, "email.to"),
        ({"type": "topic", "topic": TOPIC, "webhook": {"url": "http://a.com/h"}}, "webhook.url"),
        ({"type": "topic", "topic": TOPIC, "schedule": {"interval": "1h", "cron": "0 * * * *"}}, "schedule"),
    ],
    ids=["V1-enum", "V2", "V3", "V4-blank", "V4-long", "V5-empty", "V5-11", "V6-scheme",
         "V6-bytes", "V7-items", "V7-name", "V7-type", "V8", "V9", "V10-pairs", "V10-key", "V10-value",
         "V11-empty", "V11-6", "V12", "V13"],
)
def test_v_create_validation(monitors, http, kwargs, field):
    with pytest.raises(OctenValidationError) as exc:
        monitors.create(**kwargs)
    assert field in str(exc.value)
    http.request.assert_not_called()


@pytest.mark.parametrize(
    "call,field",
    [
        (lambda m: m.list(limit=0), "limit"),
        (lambda m: m.list(limit=101), "limit"),
        (lambda m: m.list_runs("mon_1", limit=101), "limit"),
        (lambda m: m.list_events("mon_1", limit=21), "limit"),
        (lambda m: m.list(page_no=2, cursor="c"), "page_no"),
        (lambda m: m.list(page_no=0), "page_no"),
        (lambda m: m.list(page_no=10001), "page_no"),
        (lambda m: m.update("mon_1", webhook={"url": "http://a.com/h"}), "webhook.url"),
    ],
    ids=["V14-0", "V14-101", "V14-runs", "V14-events", "V15-both", "V15-0", "V15-10001", "V16"],
)
def test_v_list_and_update_validation(monitors, http, call, field):
    with pytest.raises(OctenValidationError) as exc:
        call(monitors)
    assert field in str(exc.value)
    http.request.assert_not_called()


def test_v1_missing_type_is_a_call_error(monitors, http):
    # `type` is a required parameter: leaving it out is a programming error (TypeError),
    # like every other required argument in this SDK (see Resource._build_request).
    with pytest.raises(TypeError):
        monitors.create(topic=TOPIC)
    http.request.assert_not_called()


# --- P: path parameters ------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [lambda m: m.get(""), lambda m: m.get("  "), lambda m: m.delete(" "), lambda m: m.get_run("mon_1", "")],
    ids=["P1-empty", "P1-blank", "P1-delete", "P1-run"],
)
def test_p1_blank_ids(monitors, http, call):
    with pytest.raises(OctenValidationError):
        call(monitors)
    http.request.assert_not_called()


def test_p2_ids_are_escaped_on_the_wire(monkeypatch):
    seen = []

    def handler(request):
        seen.append(request.url.raw_path.decode())
        return httpx.Response(200, json=sample("list_runs" if request.url.path.endswith("/runs") else "get"))

    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
    real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(c, "_get_client", lambda: real)
    MonitorsResource(c).get("a/../b?x#y z")
    MonitorsResource(c).list_runs("mon_1", only_changed=True, limit=5)
    assert seen[0] == "/monitors/a%2F..%2Fb%3Fx%23y%20z"
    assert seen[1] == "/monitors/mon_1/runs?only_changed=true&limit=5"
    real.close()
    c.close()


# --- E and S -----------------------------------------------------------------


def test_e1_error_code(monitors, http):
    body = sample("trigger_409")
    http.request.side_effect = OctenAPIError(body["msg"], status_code=409, response_data=body, request_id=body["request_id"])
    with pytest.raises(OctenAPIError) as exc:
        monitors.trigger("mon_1")
    assert exc.value.code == 409101
    assert exc.value.request_id == body["request_id"]


def test_s1_secret_is_masked_in_repr_but_readable(monitors, http):
    http.request.return_value = sample("update_add_webhook")
    r = monitors.update("mon_1", webhook={"url": "https://example.com/octen-sdk-live"})
    assert r.data.webhook.secret == SECRET
    for text in (repr(r), str(r), repr(r.data), str(r.data.webhook)):
        assert SECRET not in text
    assert r.to_dict()["data"]["webhook"]["secret"] == SECRET


def test_response_parses_as_monitor_response():
    assert isinstance(MonitorResponse(**sample("create_page")), MonitorResponse)


# --- review round 1 (Codex) ----------------------------------------------------


@pytest.mark.parametrize("bad", [".", ".."])
def test_dot_segment_ids_are_rejected(monitors, http, bad):
    with pytest.raises(OctenValidationError):
        monitors.get(bad)
    with pytest.raises(OctenValidationError):
        monitors.get_run("mon_1", bad)
    http.request.assert_not_called()


# A lone surrogate (e.g. an emoji cut in half) makes quote() raise UnicodeEncodeError.
@pytest.mark.parametrize("bad", ["mon_\ud83d", "\ude00run"])
def test_ids_that_are_not_valid_unicode_are_rejected(monitors, http, bad):
    with pytest.raises(OctenValidationError, match="monitor_id"):
        monitors.get(bad)
    with pytest.raises(OctenValidationError, match="run_id"):
        monitors.get_run("mon_1", bad)
    http.request.assert_not_called()


@pytest.mark.parametrize("field", ["status", "type", "topic", "page", "schedule"])
def test_null_for_a_non_nullable_field_is_rejected(monitors, http, field):
    with pytest.raises(OctenValidationError, match=field):
        monitors.update("mon_1", **{field: None})
    http.request.assert_not_called()


@pytest.mark.parametrize(
    "name,call",
    [
        ("create", lambda m: m.create(type="topic", topic={"query": "q"})),
        ("get", lambda m: m.get("mon_1")),
        ("list", lambda m: m.list()),
        ("delete", lambda m: m.delete("mon_1")),
        ("trigger", lambda m: m.trigger("mon_1")),
        ("list_events", lambda m: m.list_events("mon_1")),
    ],
)
def test_success_without_data_is_an_api_error(monitors, http, name, call):
    http.request.return_value = {"code": 0, "msg": "success", "request_id": "r"}
    with pytest.raises(OctenAPIError):
        call(monitors)


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"type": "page", "page": {"urls": ["https://"]}}, "page.urls.0"),
        ({"type": "page", "page": {"urls": ["http:///path"]}}, "page.urls.0"),
        ({"type": "topic", "topic": {"query": "q"}, "webhook": {"url": "https://"}}, "webhook.url"),
    ],
)
def test_urls_need_a_host(monitors, http, kwargs, field):
    with pytest.raises(OctenValidationError) as exc:
        monitors.create(**kwargs)
    assert field in str(exc.value)
    http.request.assert_not_called()


def test_monitor_writes_do_not_follow_redirects(monkeypatch):
    hits = []

    def handler(request):
        hits.append(str(request.url))
        if request.url.path == "/monitors":
            return httpx.Response(307, headers={"Location": "https://other.example/monitors"})
        return httpx.Response(200, json=sample("create_topic"))

    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=3)
    real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(handler), follow_redirects=True)
    monkeypatch.setattr(c, "_get_client", lambda: real)
    with pytest.raises(OctenAPIError) as exc:
        MonitorsResource(c).create(type="topic", topic={"query": "q"})
    assert exc.value.status_code == 307
    assert hits == ["https://api.octen.ai/monitors"]
    real.close()
    c.close()


# --- review round 2 (Codex) ----------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda m: m.create(type="topic", topic={"query": "q"}),
        lambda m: m.get("mon_1"),
        lambda m: m.update("mon_1", status="paused"),
        lambda m: m.delete("mon_1"),
        lambda m: m.trigger("mon_1"),
        lambda m: m.list(),
        lambda m: m.list_runs("mon_1"),
        lambda m: m.get_run("mon_1", "run_1"),
        lambda m: m.list_events("mon_1"),
    ],
    ids=["create", "get", "update", "delete", "trigger", "list", "list_runs", "get_run", "list_events"],
)
def test_success_with_empty_data_is_an_api_error(monitors, http, call):
    http.request.return_value = {"code": 0, "msg": "success", "request_id": "r", "data": {}}
    with pytest.raises(OctenAPIError):
        call(monitors)


@pytest.mark.parametrize("kwargs", [{"topic": {"query": None}}, {"page": {"urls": None}}], ids=["query", "urls"])
def test_required_nested_fields_cannot_be_null(monitors, http, kwargs):
    with pytest.raises(OctenValidationError):
        monitors.update("mon_1", **kwargs)
    http.request.assert_not_called()


@pytest.mark.parametrize(
    "call",
    [
        lambda m: m.list(limit=1.5),
        lambda m: m.list(limit=True),
        lambda m: m.list(limit="10"),
        lambda m: m.list(page_no=True),
        lambda m: m.list(page_no=2.0),
        lambda m: m.list_runs("mon_1", limit=False),
        lambda m: m.list_events("mon_1", limit="5"),
    ],
)
def test_pagination_numbers_must_be_integers(monitors, http, call):
    with pytest.raises(OctenValidationError):
        call(monitors)
    http.request.assert_not_called()


def test_writes_never_follow_redirects_even_if_asked(monkeypatch):
    hits = []

    def handler(request):
        hits.append(request.url.path)
        return httpx.Response(307, headers={"Location": "https://api.octen.ai/elsewhere"})

    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
    real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(handler))
    monkeypatch.setattr(c, "_get_client", lambda: real)
    with pytest.raises(OctenAPIError):
        c.request("POST", "/monitors", json={}, idempotent=False, follow_redirects=True)
    assert hits == ["/monitors"]
    real.close()
    c.close()


# --- review round 3 (Codex) ----------------------------------------------------


@pytest.mark.parametrize("schedule", [{"timezone": "UTC"}, {}], ids=["timezone-only", "empty"])
def test_update_schedule_needs_interval_or_cron(monitors, http, schedule):
    # PATCH docs: "Use either interval or cron." Create may omit schedule entirely (default 1h).
    with pytest.raises(OctenValidationError, match="schedule"):
        monitors.update("mon_1", schedule=schedule)
    http.request.assert_not_called()


def test_update_schedule_with_cron_is_sent(monitors, http):
    monitors.update("mon_1", schedule={"cron": "0 9 * * 1", "timezone": "America/New_York"})
    assert sent(http)["json"] == {"schedule": {"cron": "0 9 * * 1", "timezone": "America/New_York"}}


# --- review round 4 (Codex) ----------------------------------------------------


def test_documented_item_fields_read_as_none_when_absent(monitors, http):
    # MonitorEvent / MonitorRunItem / MonitorWebhookItem fields from the public OpenAPI spec.
    http.request.return_value = sample("list_events")
    event = monitors.list_events("mon_1").data.events[0]
    for name in ("content_preview", "previous_detected_at", "error", "filtered", "rule",
                 "full_content_truncated", "highlight_truncated"):
        assert getattr(event, name) is None, name


@pytest.mark.parametrize("schedule", [{"interval": ""}, {"cron": "  "}], ids=["interval", "cron"])
def test_update_schedule_mode_cannot_be_blank(monitors, http, schedule):
    with pytest.raises(OctenValidationError, match="schedule"):
        monitors.update("mon_1", schedule=schedule)
    http.request.assert_not_called()


def test_run_with_a_filtered_item_parses(monitors, http):
    # MonitorRunItem.filtered is a reason string, such as "duplicate" or "stale".
    body = sample("get_run")
    body["data"]["items"][0]["filtered"] = "duplicate"
    http.request.return_value = body
    assert monitors.get_run("mon_1", "run_1").data.items[0].filtered == "duplicate"


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"type": "page", "page": {"urls": ["https://example.com:bad/page"]}}, "page.urls.0"),
        ({"type": "page", "page": {"urls": ["https://bad host/page"]}}, "page.urls.0"),
        ({"type": "topic", "topic": {"query": "q"}, "webhook": {"url": "https://example.com:99999/h"}}, "webhook.url"),
    ],
    ids=["bad-port", "space-in-host", "port-out-of-range"],
)
def test_malformed_urls_are_rejected(monitors, http, kwargs, field):
    with pytest.raises(OctenValidationError) as exc:
        monitors.create(**kwargs)
    assert field in str(exc.value)
    http.request.assert_not_called()


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"type": "page", "page": {"urls": ["https://exa\tmple.com/page"]}}, "page.urls.0"),
        ({"type": "topic", "topic": {"query": "q"}, "webhook": {"url": "https://example.com/h\nook"}}, "webhook.url"),
    ],
    ids=["tab", "newline"],
)
def test_urls_with_control_characters_are_rejected(monitors, http, kwargs, field):
    with pytest.raises(OctenValidationError) as exc:
        monitors.create(**kwargs)
    assert field in str(exc.value)
    http.request.assert_not_called()


# A create or update response that can't be used still holds the new signing secret; the error,
# its traceback and its chained cause must not carry it into logs.
@pytest.mark.parametrize("case", ["malformed data", "non-zero code", "5xx text", "truncated JSON"])
def test_api_errors_mask_webhook_secrets(monkeypatch, case):
    import traceback

    good = sample("update_add_webhook")
    secret = good["data"]["webhook"]["secret"]
    tail = secret[len("octen_whsec_"):][:16]
    raw = json.dumps(good)
    if case == "malformed data":
        bad = json.loads(raw)
        del bad["data"]["monitor_id"]
        response = httpx.Response(200, json=bad)
    elif case == "non-zero code":
        response = httpx.Response(200, json={"code": 5001, "msg": "failed for " + secret, "data": {"webhook": {"secret": secret}}})
    elif case == "5xx text":
        response = httpx.Response(502, text="upstream said " + secret)
    else:
        response = httpx.Response(200, text=raw[: raw.index(tail) + 60], headers={"content-type": "application/json"})

    c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
    real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(lambda request: response))
    monkeypatch.setattr(c, "_get_client", lambda: real)
    with pytest.raises(OctenAPIError) as info:
        MonitorsResource(c).update("mon_1", status="paused")
    e = info.value
    printed = [str(e), repr(e), e.message, repr(e.response_data), "".join(traceback.format_exception(type(e), e, e.__traceback__))]
    for text in printed:
        assert tail not in text, text[:300]
    if case == "malformed data":
        assert e.__cause__ is None and e.__context__ is None
    real.close()


def test_secret_bearing_validation_error_omits_details(monkeypatch):
    good = sample("update_add_webhook")
    secret = good["data"]["webhook"]["secret"]
    bad = json.loads(json.dumps(good))
    del bad["data"]["monitor_id"]
    # pydantic abbreviates long inputs to a head and a tail, which can cut the prefix off the secret
    # when webhook is the last field of data.
    webhook = bad["data"].pop("webhook")
    bad["data"]["webhook"] = webhook
    for fragment in (secret[-20:], secret[len("octen_whsec_"):][:16]):
        c = HTTPClient(base_url="https://api.octen.ai", api_key="k", max_retries=0)
        real = httpx.Client(base_url="https://api.octen.ai", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=bad)))
        monkeypatch.setattr(c, "_get_client", lambda real=real: real)
        with pytest.raises(OctenAPIError) as info:
            MonitorsResource(c).update("mon_1", status="paused")
        assert fragment not in str(info.value) and fragment not in info.value.message
        real.close()


def test_deeply_nested_decoded_body_is_masked_without_recursion():
    # Built directly: a body this deep can't come from json.loads, whose own recursion fails first.
    secret = sample("update_add_webhook")["data"]["webhook"]["secret"]
    deep = [secret]
    for _ in range(20000):
        deep = [deep]
    error = OctenAPIError("m", status_code=400, response_data=deep)
    node = error.response_data
    for _ in range(20000):
        node = node[0]
    assert node == ["octen_whsec_***"]


def test_secrets_in_keys_are_masked():
    secret = sample("update_add_webhook")["data"]["webhook"]["secret"]
    error = OctenAPIError("m", status_code=400, response_data={"data": {secret: 1}})
    assert secret not in repr(error.response_data)


def test_request_validation_error_masks_a_secret_passed_back(monitors, http):
    import traceback

    secret = sample("update_add_webhook")["data"]["webhook"]["secret"]
    tail = secret[len("octen_whsec_"):][:16]
    with pytest.raises(OctenValidationError) as info:
        monitors.update("mon_1", webhook={"url": "https://a.com/h", "secret": secret})
    e = info.value
    for text in [str(e), repr(e), repr(getattr(e, "errors", None)), "".join(traceback.format_exception(type(e), e, e.__traceback__))]:
        assert tail not in text, text[:300]
    http.request.assert_not_called()


def test_listed_events_need_an_event_id():
    from pydantic import ValidationError

    from octen.models.monitor import MonitorEventListResponse

    with pytest.raises(ValidationError):
        MonitorEventListResponse(**{"code": 0, "request_id": "r", "data": {"events": [{}]}})


def test_validation_error_masks_a_secret_used_as_a_key(monitors, http):
    secret = sample("update_add_webhook")["data"]["webhook"]["secret"]
    tail = secret[len("octen_whsec_"):][:16]
    with pytest.raises(OctenValidationError) as info:
        monitors.update("mon_1", metadata={secret: 5})
    e = info.value
    for text in [str(e), repr(e), repr(getattr(e, "errors", None))]:
        assert tail not in text, text[:300]
    http.request.assert_not_called()


def test_cyclic_request_data_still_raises_a_validation_error(monitors, http):
    import threading

    cyclic = {}
    cyclic["self"] = cyclic
    outcome = []

    def call():
        try:
            monitors.update("mon_1", metadata=cyclic)
        except OctenValidationError as e:
            outcome.append(e)

    worker = threading.Thread(target=call, daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), "secret scanning looped on a cyclic value"
    assert outcome and isinstance(outcome[0], OctenValidationError)
    http.request.assert_not_called()
