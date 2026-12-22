"""Live calls against the real API. Billed as usual.

Skipped unless OCTEN_LIVE=1 and OCTEN_API_KEY are set. Every non-streaming
resource goes through the retry path this release changed, so each one is
called once with retry_after_send=False; web search is also called with the
default. The timeout cases send real requests that the client gives up on.
"""

import os
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest

from octen import (
    AsyncOcten,
    ChatMessage,
    DesignImageOptions,
    DesignSnippetOptions,
    DesignWebSearchOptions,
    FullContentOptions,
    HighlightOptions,
    Octen,
)
from octen.core.exceptions import OctenAPIError, OctenAuthenticationError, OctenTimeoutError

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("OCTEN_LIVE") != "1" or not os.environ.get("OCTEN_API_KEY"),
        reason="set OCTEN_LIVE=1 and OCTEN_API_KEY to run live tests",
    ),
]


@pytest.fixture
def client():
    c = Octen(retry_after_send=False)
    yield c
    c.close()


def _count_requests(c):
    """Wrap the transport so the test sees how many requests went out, and their bodies."""
    calls = {"n": 0, "t": [], "json": []}
    real_get = c._http_client._get_client

    def get_client():
        inner = real_get()

        class Counting:
            def request(self, *args, **kwargs):
                calls["n"] += 1
                calls["t"].append(time.time())
                calls["json"].append(kwargs.get("json"))
                return inner.request(*args, **kwargs)

        return Counting()

    c._http_client._get_client = get_client
    return calls


# Helpers for the Premier and Design Search option checks. Each filter is compared with an
# unfiltered control on the same query, and a control that cannot show the filter fails.
NOW = datetime.now(timezone.utc)
YEAR_2025 = ("2025-01-01T00:00:00Z", "2025-12-31T23:59:59Z")


def _host(url):
    host = (urlsplit(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _on_domain(url, domain):
    host = _host(url)
    return host == domain or host.endswith("." + domain)


def _distinct_hosts(results, name):
    hosts = []
    for r in results:
        host = _host(r.get("url"))
        if host and host not in hosts:
            hosts.append(host)
    print(f"\n{name} hosts={hosts}")
    assert len(hosts) >= 2, f"{name}: the control needs at least two hosts"
    return hosts


_STAMP = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)?")


def _ts(value):
    """None when absent; raises on a value that does not parse, so it cannot pass unchecked."""
    if value is None or value == "":
        return None
    m = _STAMP.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise ValueError(f"unparseable timestamp {value!r}")
    base, frac, tz = m.groups()
    # fromisoformat before 3.11 takes neither Z nor fractions other than 3 or 6 digits
    frac = "." + (frac + "000000")[:6] if frac else ""
    return datetime.fromisoformat(base + frac + ("+00:00" if tz in (None, "Z") else tz))


def _assert_all_within(results, field, start, end, name):
    # The spec: results missing the time_basis field are excluded when filtering by time.
    print(f"\n{name} {field}={[r.get(field) for r in results]}")
    assert results, f"{name}: no results"
    for r in results:
        t = _ts(r.get(field))
        assert t is not None, f"{name}: {r.get('url')} has no {field}"
        assert start <= t <= end, f"{name}: {r.get('url')} {field}={r.get(field)}"


def _assert_control_outside(results, field, start, end, name):
    stamps = [_ts(r.get(field)) for r in results]
    print(f"\n{name} control {field}={[r.get(field) for r in results]}")
    assert any(
        t and not start <= t <= end for t in stamps
    ), f"{name}: no control result has {field} outside the window"


def _text(r):
    return " ".join(r.get(k) or "" for k in ("title", "highlight", "full_content")).lower()


def _has_word(text, word):
    return re.search(r"\b" + re.escape(word) + r"\b", text) is not None


def _words(r, query):
    """Lower-case words of seven letters or more, minus the query's own words."""
    skip = set(query.lower().split())
    return {w for w in re.findall(r"\b[a-z]{7,}\b", _text(r)) if w not in skip}


# German function words that are not also common English words or names (die, den, mit, von).
_GERMAN = re.compile(
    r"\b(der|das|und|für|nicht|ist|zu|ein|eine|auf|sich|auch|oder|wird|sind|bei|dem|über)\b",
    re.IGNORECASE,
)


def _looks_german(r):
    found = _GERMAN.findall(f"{r.get('title') or ''} {r.get('highlight') or ''}")
    return len({w.lower() for w in found}) >= 3


def _assert_mostly_german(results, control, name):
    """German pages can carry English titles, so a majority; the unfiltered control must fail."""
    flags, control_flags = [_looks_german(r) for r in results], [_looks_german(r) for r in control]
    print(f"\n{name} german={flags} control={control_flags}")
    assert results and sum(flags) * 2 > len(flags), f"{name}: most results look German"
    assert sum(control_flags) * 2 <= len(control_flags), f"{name}: the control is already German"


def _assert_each_bound_matters(call, field, start, end, name):
    """Without start_time a result before the window comes back, and without end_time one after."""
    before = [r.get(field) for r in call(end_time=YEAR_2025[1])]
    after = [r.get(field) for r in call(start_time=YEAR_2025[0])]
    print(f"\n{name} end-only {field}={before}\n{name} start-only {field}={after}")
    early = [t for t in map(_ts, before) if t and t < start]
    late = [t for t in map(_ts, after) if t and t > end]
    assert early, f"{name}: the end-only control has nothing before start"
    assert late, f"{name}: the start-only control has nothing after end"


def _assert_shorter(field, capped, uncapped, name):
    """For every URL in both responses the capped field is non-empty and shorter."""
    assert all(r.get("url") for r in list(capped) + list(uncapped)), f"{name}: a result has no url"
    baseline = {r.get("url"): len(r.get(field) or "") for r in uncapped}
    pairs = [
        (len(r.get(field) or ""), baseline[r["url"]]) for r in capped if r.get("url") in baseline
    ]
    print(f"\n{name} capped/uncapped {field} lengths={pairs}")
    assert pairs, f"{name}: no URL in both responses"
    for short, long in pairs:
        assert 0 < short < long, f"{name}: {field} {short} chars capped vs {long}"


def _has_image(r):
    cover = r.get("cover_image")  # a URL string, or an object with a url
    return bool(r.get("images")) or bool(cover.get("url") if isinstance(cover, dict) else cover)


def _group_of_three(images):
    """group_id of an image in a group of three or more, so count 2 must cut it."""
    groups = [i["group"] for i in images if (i.get("group") or {}).get("total", 0) >= 3]
    assert groups, f"none of {len(images)} images is in a group of three or more"
    return groups[0]["group_id"]


def test_search_default_switch():
    c = Octen()
    try:
        r = c.search.search(query="Octen search API", count=1)
        assert r.request_id
    finally:
        c.close()


def test_search(client):
    assert client.search.search(query="Octen search API", count=1).request_id


# 2026-11-23: dynamic echoed meta.result_type == "dynamic"; a dropped parameter would echo the
# default, "standard". Dynamic may return fewer than count results, so only the cap is asserted.
def test_search_result_type_dynamic_is_echoed(client):
    r = client.search.search(query="Octen search API", count=3, result_type="dynamic")
    print(f"\nrequest_id={r.request_id}")
    assert r.meta.get("result_type") == "dynamic"
    assert len(r.results) <= 3


# An invalid value passes the local check only because the allowed set is patched (the validator
# reads the module global at call time). The server must then answer 400 naming result_type; a
# client that dropped the field or sent it at the wrong level would get a 200 instead.
def _allow_invalid_result_type(monkeypatch):
    import octen.models.search as models

    monkeypatch.setattr(models, "RESULT_TYPE_OPTIONS", {"standard", "dynamic", "fancy"})


def test_search_invalid_result_type_is_rejected_by_the_server(client, monkeypatch):
    _allow_invalid_result_type(monkeypatch)
    with pytest.raises(OctenAPIError) as exc:
        client.search.search(query="Octen search API", count=1, result_type="fancy")
    print(f"\nrequest_id={exc.value.request_id}")
    assert exc.value.status_code == 400
    assert "result_type" in exc.value.message


def test_broad_search_invalid_result_type_is_rejected_by_the_server(client, monkeypatch):
    _allow_invalid_result_type(monkeypatch)
    with pytest.raises(OctenAPIError) as exc:
        client.search.broad_search(
            query="Octen search API", max_queries=1, count=1, result_type="fancy"
        )
    print(f"\nrequest_id={exc.value.request_id}")
    assert exc.value.status_code == 400
    assert "result_type" in exc.value.message


# Observed 2026-11-23: dynamic highlights were 696/696/698 characters vs 2819/1866/2649 for
# standard on this query, but the effect depends on the query. A skip means no evidence this run,
# not a defect; the invalid-value probe above is the hard check. Both calls send max_tokens=512.
BROAD_QUERY = "EU AI Act enforcement timeline"


def _highlight_lengths(resp):
    return {
        r["url"]: len(r.get("highlight") or "")
        for group in resp.search_results
        for r in group["results"]
        if r.get("url")
    }


def test_broad_search_result_type_dynamic_shortens_highlights_or_skips(client):
    def call(result_type):
        return client.search.broad_search(
            query=BROAD_QUERY,
            max_queries=1,
            count=3,
            highlight=HighlightOptions(enable=True),
            result_type=result_type,
        )

    standard, dynamic = call("standard"), call("dynamic")
    print(f"\nrequest_ids={standard.request_id}/{dynamic.request_id}")
    std, dyn = _highlight_lengths(standard), _highlight_lengths(dynamic)
    pairs = [(dyn[u], std[u]) for u in std if u in dyn]
    print(f"queries {standard.queries} / {dynamic.queries}; dynamic/standard lengths={pairs}")
    if not standard.queries or standard.queries != dynamic.queries:
        pytest.skip("queries missing or differ: the two calls are not comparable")
    halved = [(d, s) for d, s in pairs if d > 0 and s > 0 and d < s / 2]
    if len(halved) < 2:
        pytest.skip(f"fewer than 2 pairs under half ({len(halved)} of {len(pairs)} pairs)")


# Probe on 2026-11-21: five hosts, results dated 2025-12 and 2026-01 among undated ones,
# ~1,900-character highlights. full_content is generous because the text filters match the page.
PREMIER_QUERY = "electric vehicle battery"
PREMIER_FULL = FullContentOptions(enable=True, max_tokens=20000)


@pytest.fixture(scope="module")
def premier_control():
    with Octen(retry_after_send=False) as c:
        r = c.search.search_premier(
            query=PREMIER_QUERY,
            count=5,
            format="text",
            result_type="standard",
            full_content=PREMIER_FULL,
        )
    print(f"\npremier control request_id={r.request_id}")
    assert r.results
    assert all(x.get("full_content") for x in r.results)
    return r.results


def test_search_premier(client, premier_control):
    keep = _distinct_hosts(premier_control, "premier control")[1]
    r = client.search.search_premier(
        query=PREMIER_QUERY,
        count=5,
        include_domains=[keep],
        result_type="dynamic",
        full_content=FullContentOptions(enable=True, max_tokens=100),
    )
    assert r.request_id
    assert 1 <= len(r.results) <= 5
    assert all(_on_domain(x["url"], keep) for x in r.results), [x["url"] for x in r.results]
    assert r.meta.get("result_type") == "dynamic"
    _assert_shorter("full_content", r.results, premier_control, "premier full_content")
    # 100 tokens came back as ~300 characters on 2026-11-21; catches a dropped cap
    # when the server default is low
    assert all(len(x.get("full_content") or "") <= 800 for x in r.results)


def test_search_premier_include_text(client, premier_control):
    sets = [_words(r, PREMIER_QUERY) for r in premier_control]
    counts = {}
    for s in sets:
        for w in s:
            counts[w] = counts.get(w, 0) + 1
    # The word in the most control results, but not in all of them
    ranked = sorted((-n, w) for w, n in counts.items() if n < len(sets))
    assert ranked, "control: no word that some results lack"
    word = ranked[0][1]
    print(f"\npremier include_text word={word} in {-ranked[0][0]}/{len(sets)} control results")

    r = client.search.search_premier(
        query=PREMIER_QUERY,
        count=5,
        include_text=[word],
        result_type="standard",
        full_content=PREMIER_FULL,
    )
    print(f"request_id={r.request_id}")
    assert r.results
    for x in r.results:
        assert x.get("full_content"), x["url"]
        assert _has_word(_text(x), word), f"{x['url']} lacks {word}"
    # standard is the default, so this echo alone does not show the option took effect
    assert r.meta.get("result_type") == "standard"


def test_search_premier_exclusions_highlight_images(client, premier_control):
    assert not any("images" in r or "cover_image" in r for r in premier_control)
    # A word on exactly one host and another host without it, so each exclusion shows on its own
    texts = [(_host(r.get("url")), _words(r, PREMIER_QUERY)) for r in premier_control]
    pick = None
    for word in sorted(set().union(*(ws for _, ws in texts))):
        having = [h for h, ws in texts if word in ws]
        drop = [h for h, ws in texts if h and h not in having and word not in ws]
        if len(having) == 1 and having[0] and drop:
            pick = (word, drop[0])
            break
    print(f"\npremier exclusions word/host={pick}")
    assert pick, "control: no word on one host next to another host without it"
    word, drop_host = pick

    calls = _count_requests(client)
    r = client.search.search_premier(
        query=PREMIER_QUERY,
        count=5,
        exclude_text=[word],
        exclude_domains=[drop_host],
        include_images=True,
        highlight=HighlightOptions(enable=True, max_tokens=100),
        full_content=PREMIER_FULL,
        format="markdown",
        safesearch="off",
    )
    print(f"request_id={r.request_id} hosts={[_host(x['url']) for x in r.results]}")
    assert r.results
    for x in r.results:
        assert not _has_word(_text(x), word), f"{x['url']} contains {word}"
        assert not _on_domain(x["url"], drop_host), x["url"]
    _assert_shorter("highlight", r.results, premier_control, "premier highlight")
    assert any(_has_image(x) for x in r.results)
    # Accepted, effect not observable: markdown and text highlights were identical on
    # 2026-11-21, and safesearch does not change a benign query. Shown only to reach the wire.
    assert calls["json"][0]["format"] == "markdown"
    assert calls["json"][0]["safesearch"] == "off"


def test_search_premier_time_range_month(client, premier_control):
    start, end = NOW - timedelta(days=32), NOW + timedelta(days=1)
    _assert_control_outside(premier_control, "time_published", start, end, "premier month")
    # time_basis published is set because dates are asserted; vs auto it is not observable
    r = client.search.search_premier(
        query=PREMIER_QUERY, count=5, time_range="month", time_basis="published"
    )
    print(f"request_id={r.request_id}")
    _assert_all_within(r.results, "time_published", start, end, "premier month")


def test_search_premier_start_end_language(client, premier_control):
    start, end = _ts(YEAR_2025[0]), _ts(YEAR_2025[1])

    def call(**bounds):
        r = client.search.search_premier(
            query=PREMIER_QUERY, count=5, language=["de"], time_basis="published", **bounds
        )
        print(f"\n{sorted(bounds)} request_id={r.request_id}")
        return r.results

    # The filtered call is checked before the single-bound controls are sent
    results = call(start_time=YEAR_2025[0], end_time=YEAR_2025[1])
    _assert_all_within(results, "time_published", start, end, "premier 2025")
    _assert_mostly_german(results, premier_control, "premier language=de")
    _assert_each_bound_matters(call, "time_published", start, end, "premier 2025")


# Probe on 2026-11-21: five images in groups of 6 to 18, all with design_facts and snippet;
# five web hosts dated 2026, two crawled in the last week. Server defaults: 5 images, 5 web results.
DESIGN_QUERY = "SaaS landing page hero section"


@pytest.fixture(scope="module")
def design_control():
    with Octen(retry_after_send=False) as c:
        r = c.design_search.search(
            DESIGN_QUERY,
            web_search=DesignWebSearchOptions(
                full_content=FullContentOptions(enable=True, max_tokens=2000)
            ),
        )
    print(f"\ndesign control request_id={r.request_id}")
    assert r.images and all(i.get("url") for i in r.images)
    assert r.results and all(x.get("full_content") for x in r.results)
    return r


def test_design_search(client, design_control):
    group_id = _group_of_three(design_control.images)
    r = client.design_search.search(
        images=DesignImageOptions(group_id=group_id, count=2),
        web_search=DesignWebSearchOptions(enable=False),
    )
    assert r.request_id
    assert [i["group"]["position"] for i in r.images] == [1, 2]
    assert all(i["group"]["group_id"] == group_id for i in r.images)
    assert r.results == []


def test_design_search_web_include_domains(client, design_control):
    keep = _distinct_hosts(design_control.results, "design control web")[1]
    r = client.design_search.search(
        DESIGN_QUERY,
        images=DesignImageOptions(enable=False),
        web_search=DesignWebSearchOptions(include_domains=[keep]),
    )
    print(f"request_id={r.request_id}")
    assert r.images == []
    assert r.results
    for x in r.results:
        assert _on_domain(x["url"], keep), x["url"]
        assert not x.get("full_content"), x["url"]  # not enabled on this call


def test_design_search_caps_and_options(client, design_control):
    images0, web0 = design_control.images, design_control.results
    drop = _distinct_hosts(web0, "design control web")[0]
    # The control must exceed the caps (web: without the excluded host)
    # and carry the fields turned off
    assert len(images0) > 3
    assert len([x for x in web0 if not _on_domain(x["url"], drop)]) > 3
    assert sum(1 for i in images0 if i.get("design_facts")) >= 2
    assert sum(1 for i in images0 if i.get("snippet")) >= 2

    r = client.design_search.search(
        DESIGN_QUERY,
        images=DesignImageOptions(
            count=3, design_facts=False, snippet=DesignSnippetOptions(enable=False)
        ),
        web_search=DesignWebSearchOptions(
            count=2,
            exclude_domains=[drop],
            highlight=HighlightOptions(enable=True, max_tokens=100),
            full_content=FullContentOptions(enable=True, max_tokens=100),
        ),
    )
    print(f"request_id={r.request_id}")
    assert 1 <= len(r.images) <= 3
    for i in r.images:
        assert i.get("url")
        assert "design_facts" not in i and "snippet" not in i, i["url"]
    assert 1 <= len(r.results) <= 2
    assert not any(_on_domain(x["url"], drop) for x in r.results)
    _assert_shorter("highlight", r.results, web0, "design highlight")
    _assert_shorter("full_content", r.results, web0, "design full_content")


def test_design_search_web_start_end_language(client, design_control):
    start, end = _ts(YEAR_2025[0]), _ts(YEAR_2025[1])

    def call(**bounds):
        r = client.design_search.search(
            DESIGN_QUERY,
            images=DesignImageOptions(enable=False),
            web_search=DesignWebSearchOptions(
                count=5, language=["de"], time_basis="published", **bounds
            ),
        )
        print(f"\n{sorted(bounds)} request_id={r.request_id}")
        return r.results

    # The filtered call is checked before the single-bound controls are sent
    results = call(start_time=YEAR_2025[0], end_time=YEAR_2025[1])
    _assert_all_within(results, "time_published", start, end, "design 2025")
    _assert_mostly_german(results, design_control.results, "design language=de")
    _assert_each_bound_matters(call, "time_published", start, end, "design 2025")


def test_design_search_web_time_range_crawled(client, design_control):
    start, end = NOW - timedelta(days=8), NOW + timedelta(days=1)
    _assert_control_outside(design_control.results, "time_last_crawled", start, end, "design week")
    r = client.design_search.search(
        DESIGN_QUERY,
        images=DesignImageOptions(enable=False),
        web_search=DesignWebSearchOptions(time_basis="crawled", time_range="week"),
    )
    print(f"request_id={r.request_id}")
    _assert_all_within(r.results, "time_last_crawled", start, end, "design week")


@pytest.mark.asyncio
async def test_async_search_premier_and_design_search():
    async with AsyncOcten(retry_after_send=False) as c:
        r = await c.search.search_premier(query="Octen search API", result_type="dynamic", count=3)
        assert r.results
        assert r.meta.get("result_type") == "dynamic"

        w = await c.search.search(query="Octen search API", count=3, result_type="dynamic")
        print(f"\nasync search request_id={w.request_id}")
        assert w.meta.get("result_type") == "dynamic"
        assert len(w.results) <= 3

        # Web off with images on; the converse is in test_design_search_web_include_domains
        d = await c.design_search.search(
            DESIGN_QUERY, images={"count": 2}, web_search={"enable": False}
        )
        print(f"\nrequest_id={d.request_id}")
        assert 1 <= len(d.images) <= 2
        assert d.results == []

        group_id = _group_of_three(d.images)
        group = await c.design_search.search(images={"group_id": group_id, "count": 2})
        assert [i["group"]["position"] for i in group.images] == [1, 2]
        assert all(i["group"]["group_id"] == group_id for i in group.images)


def test_broad_search(client):
    assert client.search.broad_search(query="AI search APIs compared", max_queries=2).request_id


def test_news_search(client):
    assert client.search.news_search(query="AI", count=1).request_id


def test_business_search(client):
    assert client.search.business_search(query="Nvidia", count=1).request_id


def test_pulse_search(client):
    assert client.search.pulse_search(query="python docs").request_id


def test_place_search(client):
    r = client.place_search.search("coffee", latitude=35.6812, longitude=139.7671, radius=1000)
    assert r.request_id


SEATTLE = {"latitude": 47.6062, "longitude": -122.3321}


def _place_distances(client, **places):
    r = client.place_search.search("coffee shop", **SEATTLE, places=places)
    # The API leaves out fields it cannot resolve
    distances = [p["distance"] for p in r.places if p.get("distance") is not None]
    print(f"\nplaces={places} request_id={r.request_id} places={len(r.places)} distances={distances}")
    assert r.places
    return distances


def test_place_search_sort_distance_vs_default(client):
    control = _place_distances(client, count=20)
    if control == sorted(control):
        pytest.skip("inconclusive: the default order is already nearest first")
    got = _place_distances(client, count=20, sort="distance")
    assert got == sorted(got) and len(set(got)) > 1


# The reference does not say how lite results differ, so this shows only that the value is accepted;
# the places.mode case of the next test shows that the server reads it.
def test_place_search_mode_lite_is_accepted(client):
    _place_distances(client, count=3, mode="lite")


# As for result_type above, the option sets are patched so that an unknown value is sent; the server
# must answer 400 naming the field. A URL that cannot resolve keeps the Extract call unbilled.
@pytest.mark.parametrize("field, call", [
    ("places.mode", lambda c: c.place_search.search("coffee", places={"mode": "turbo"})),
    ("places.sort", lambda c: c.place_search.search("coffee", **SEATTLE, places={"sort": "nearest"})),
    ("include_html.type", lambda c: c.extract.extract(
        ["https://octen-sdk-live-check.invalid/"], include_html={"type": "clean"}
    )),
])
def test_unknown_option_values_are_rejected_by_the_server(client, monkeypatch, field, call):
    import octen.models.extract as extract_models
    import octen.models.place_search as place_models

    monkeypatch.setattr(extract_models, "EXTRACT_HTML_TYPE_OPTIONS", {"clean"})
    monkeypatch.setattr(place_models, "PLACES_MODE_OPTIONS", {"turbo"})
    monkeypatch.setattr(place_models, "PLACES_SORT_OPTIONS", {"nearest"})
    with pytest.raises(OctenAPIError) as exc:
        call(client)
    print(f"\nrequest_id={exc.value.request_id} message={exc.value.message}")
    assert exc.value.status_code == 400
    assert field in exc.value.message


# The SDK refuses these before sending, so the bodies bypass its models. The server must refuse them
# too; if it answered, the local check would block a valid search.
@pytest.mark.parametrize("location", [
    {},
    {"user_location": {"type": "approximate", "city": "Seattle", "country": "US"}},
])
def test_sort_by_distance_without_coordinates_is_rejected_by_the_server(client, location):
    body = {"query": "coffee", "places": {"sort": "distance"}, **location}
    with pytest.raises(OctenAPIError) as exc:
        client._http_client.request(method="POST", endpoint="/place-search", json=body)
    print(f"\nrequest_id={exc.value.request_id} message={exc.value.message}")
    assert exc.value.status_code == 400
    assert "places.sort" in exc.value.message


def test_extract(client):
    r = client.extract.extract(urls=["https://example.com"], format="markdown")
    assert r is not None


def _extract_one(client, url, **options):
    r = client.extract.extract(urls=[url], timeout=60, request_timeout=90, **options)
    print(f"\n{options} request_id={r.request_id} usage={r.usage} warning={r.warning!r}")
    assert r.items[0].status == "success"
    return r.items[0], r.warning or ""


def _executable_scripts(html):
    """Script tags a browser runs: no type, a script type or a module, not data such as ld+json."""
    count = 0
    for tag in re.findall(r"<script\b[^>]*>", html, re.I):
        kind = re.search(r"""\stype\s*=\s*["']?([^"'\s>]+)""", tag, re.I)
        count += kind is None or kind[1].lower() == "module" or "script" in kind[1].lower()
    return count


def test_extract_include_html_raw_vs_sanitized_vs_omitted(client):
    url = "https://en.wikipedia.org/wiki/Web_scraping"
    assert _extract_one(client, url)[0].html is None
    scripts = {}
    for kind in ("raw", "sanitized"):
        html = _extract_one(client, url, include_html={"type": kind})[0].html.content
        scripts[kind] = _executable_scripts(html)
        paragraphs = re.findall(r"<p[\s>].*?</p>", html, re.I | re.S)
        text = sum(len(re.sub(r"<[^>]*>", "", p).strip()) for p in paragraphs)
        print(f"{kind}: {len(html)} characters, {text} of paragraph text, {scripts[kind]} scripts")
        # The article has about 17 KB of paragraph text; a page that lost it is not a sanitized page.
        assert "<html" in html.lower() and "</html>" in html.lower() and text > 5000
    assert scripts["raw"] > 0, "no executable script in raw, so it cannot tell sanitized from raw"
    assert scripts["sanitized"] == 0


def test_extract_include_brand_vs_omitted(client):
    url = "https://octen.ai/"
    assert _extract_one(client, url)[0].brand is None
    brand = _extract_one(client, url, include_brand={})[0].brand
    print(brand)
    assert brand.name and brand.confidence.overall in ("high", "medium", "low")
    colors = [c for c in brand.colors.model_dump().values() if c is not None]
    assert colors and all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in colors)


def test_extract_without_a_brand_is_named_in_the_warning(client):
    url = "https://www.rfc-editor.org/rfc/rfc2606.txt"  # plain text, so it has no brand
    _, control = _extract_one(client, url)
    assert url not in control, "the control names the URL, so it cannot show the effect"
    item, warning = _extract_one(client, url, include_brand={})
    assert item.brand is None
    assert url in warning


def test_embedding(client):
    r = client.embedding.create(input=["hello"], model="octen-embedding-0.6b")
    assert r.get_first_embedding()


def test_vl_embedding(client):
    r = client.vl_embedding.create(model="octen-vl-embedding", contents=[{"text": "a cat"}])
    assert r is not None


def test_image_search(client):
    assert client.image_search.search(query="golden retriever", count=1) is not None


def test_chat_non_streaming(client):
    r = client.chat.create(
        model="openai/gpt-5.4",
        messages=[ChatMessage(role="user", content="Reply with the single word: ok")],
    )
    assert r is not None


def test_bad_key_is_not_retried():
    c = Octen(api_key="octen-invalid-key-for-live-test", retry_after_send=False)
    calls = _count_requests(c)
    try:
        with pytest.raises(OctenAuthenticationError):
            c.search.search(query="x", count=1)
    finally:
        c.close()
    assert calls["n"] == 1


def test_read_timeout_after_send_is_not_retried(client):
    calls = _count_requests(client)
    with pytest.raises(OctenTimeoutError) as excinfo:
        client.search.broad_search(
            query="history of web search engines", max_queries=10, timeout=0.5
        )
    assert excinfo.value.request_sent is True
    assert calls["n"] == 1
    print("\nLIVE-TIMEOUT off: requests at", calls["t"])


def test_read_timeout_after_send_default_retries():
    # By design this sends 4 billed requests: it proves the default still
    # retries after send, the exact behaviour retry_after_send=False avoids.
    c = Octen(max_retries=3)
    calls = _count_requests(c)
    try:
        with pytest.raises(OctenTimeoutError):
            c.search.broad_search(
                query="history of web search engines", max_queries=10, timeout=0.5
            )
    finally:
        c.close()
    assert calls["n"] == 4
    print("\nLIVE-TIMEOUT default: requests at", calls["t"])


# user_location: the server validates it (checked against production on 2026-12-17), so an
# invalid value coming back as a 400 that names the field proves the request carried it.
UL_INVALID = [
    ({"country": "asdf"}, "user_location.country must be an ISO 3166-1 alpha-2 code"),
    ({"timezone": "Mars/Olympus"}, "user_location.timezone must be an IANA time zone name"),
    ({"city": "a" * 101}, "user_location.city must be at most 100 characters"),
]
UL_VALID = {
    "type": "approximate",
    "city": "San Francisco",
    "region": "California",
    "country": "US",
    "timezone": "America/Los_Angeles",
}
UL_CALLS = {
    "search": lambda c, loc: c.search.search(query="best coffee shops", count=1, user_location=loc),
    "search_premier": lambda c, loc: c.search.search_premier(
        query="best coffee shops", count=1, user_location=loc
    ),
    "broad_search": lambda c, loc: c.search.broad_search(
        query="best coffee shops", max_queries=1, count=1, user_location=loc
    ),
    "image_search": lambda c, loc: c.image_search.search(
        query="coffee shop interior", count=1, user_location=loc
    ),
}


@pytest.mark.parametrize("name", list(UL_CALLS))
@pytest.mark.parametrize("loc, message", UL_INVALID, ids=["country", "timezone", "city_length"])
def test_user_location_invalid_is_rejected_by_the_server(client, name, loc, message):
    with pytest.raises(OctenAPIError) as exc:
        UL_CALLS[name](client, loc)
    print(f"\nrequest_id={exc.value.request_id}")
    assert exc.value.status_code == 400
    assert message in exc.value.message


@pytest.mark.parametrize("name", list(UL_CALLS))
def test_user_location_valid(client, name):
    assert UL_CALLS[name](client, UL_VALID) is not None
