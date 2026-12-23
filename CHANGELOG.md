# Changelog

All notable changes to the Octen Python SDK will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.16.8] — 2026-12-23

### Fixed

- Requires pydantic 2.1 or later. The package declared 2.0, but importing it
  with pydantic 2.0 failed.

## [0.16.7] — 2026-12-23

### Changed

- `response_format.json_schema.strict` is sent only when set. Previously
  `false` was sent when it was unset.

### Fixed

- `BroadSearchRequest.search_options.count` now defaults to 10, as in the API
  reference (previously 5). It is still sent only when set. Setting a field on
  the options object after passing it to a request no longer changes the
  request; set it on `request.search_options` instead.

## [0.16.6] — 2026-12-23

### Changed

- **Broad Search** now decides how many sub-queries to run based on what the
  question needs, up to 10 by default (previously 5). `/broad-search` returns
  up to 10 results per sub-query by default (previously 5), and pages found by
  several sub-queries are no longer repeated. To keep the previous limits, set
  `max_queries` and `count` to 5.
- `OctenBroadSearchToolParameters` and `BroadSearchRequest` no longer send
  `max_queries: 5` when it is not set, so the API default applies.
- `BroadSearchRequest` no longer sends `count: 5` in `search_options` when it
  is not set, so the API default applies.

## [0.16.5] — 2026-12-22

### Added

- **Extract `include_brand`**: `client.extract.extract(..., include_brand={})`
  returns the brand information detected on each successful page on
  `item.brand`: `name`, `color_scheme`, `logo`, `colors`, `fonts` and
  `confidence`. Detection can take longer, so raise `timeout` accordingly. A
  successful page without a brand has `item.brand is None`, and
  `response.warning` names its URL. The option has no fields, and unknown keys
  raise `OctenValidationError`, as for `include_html`. New models:
  `ExtractBrandOptions`, `ExtractBrand`, `ExtractBrandLogo`,
  `ExtractBrandColors`, `ExtractBrandFont` and `ExtractBrandConfidence`. The
  parameter comes after `include_html`, so positional calls keep working.
- **Extract `include_html` accepts `{"type": "sanitized"}`**: the page's HTML
  without scripts and script-related content such as inline event handlers.
- **Place Search `places.mode` and `places.sort`**: `mode` is `"standard"` or
  `"lite"`, and `sort` is `"relevance"` or `"distance"`, nearest first. Both
  are checked before sending, and so is `sort="distance"` without `latitude`
  and `longitude`, which the API answers with a 400.

## [0.16.4] — 2026-12-18

### Added

- **`user_location` (the approximate location of the user) on Web Search,
  Web Search Premier, Broad Search (`search_options`) and Image Search**:
  `search()`, `search_premier()`, `broad_search()` and `image_search.search()`
  take a keyword-only `user_location`: a `UserLocation`, or a dict with
  `type` (`"approximate"`), `city`, `region`, `country` (a two-letter
  ISO 3166-1 alpha-2 code or a country name) and `timezone`. `type` is checked
  before sending; the API checks the other fields and answers an invalid value
  with a 400. `UserLocation` is the class `place_search.search()` already
  takes, now defined in `octen.models.search`; `octen.UserLocation` and
  `octen.models.place_search.UserLocation` still refer to it. Requests that
  leave it out are unchanged.

## [0.16.3] — 2026-12-14

### Changed

- **Higher request limits, matching the API reference**: `search()`,
  `search_premier()` and `broad_search()` accept a `query` of up to 1000
  characters (was 500), and `image_search.search()` accepts `count` up to 30
  (was 10). Values above the new limits still raise `OctenValidationError`
  before sending.

## [0.16.2] — 2026-12-14

### Added

- **Extract `include_html`**: `client.extract.extract(..., include_html={"type": "raw"})`
  (or `{}`, which means the same) returns each successful page's full HTML as
  fetched on `item.html.content`. Up to 10 MiB per URL is returned and a
  request returns at most 50 MiB; a page with no HTML has `item.html is None`
  and the reason in `response.warning`. `type` is checked before sending
  (`"raw"` is the only value), and unknown keys raise `OctenValidationError`,
  as for `include_links`. New models: `ExtractHTMLOptions` and `ExtractHTML`.
  The parameter comes after `include_links`, so positional calls keep working.

## [0.16.1] — 2026-12-09

### Fixed

- **NaN and infinity in a request body now raise `OctenValidationError`**
  naming the field, and nothing is sent. JSON has no such numbers: before,
  free-form fields such as the Search Agent `response_format.schema` and the
  chat `response_format.json_schema.schema` sent them as `null` without an
  error. This covers floats, `Decimal` values and your own pydantic models
  placed in those fields.
- **README**: the Search Agent example checks that `choices` holds a message
  before reading it.

## [0.16.0] — 2026-12-08

### Added

- **Search Agent API**: `client.search_agent.create()` submits a task
  (`POST /v1/agent`) and `client.search_agent.get()` reads it
  (`GET /v1/agent/{task_id}`), on `Octen` and `AsyncOcten`. `create()` takes
  `messages`, `tier`, `response_format` and `previous_task_id`, and is not
  retried once the request may have reached the server. New models:
  `SearchAgentRequest`, `SearchAgentMessage`, `SearchAgentResponse`,
  `SearchAgentTask` and the types they contain.

## [0.15.0] — 2026-12-07

Request parameters now match the public API reference: those it does not
document are removed, and those it documents but the SDK lacked are added.

### Breaking

- **`client.search.search()` and `broad_search()`: `topic` removed.** Use
  `news_search()` for news. `SearchOptions.topic` is gone too.
- **`client.search.search()`, `broad_search()` and `client.image_search.search()`:
  arguments after the inputs are keyword-only** (after `query`; for images,
  after `query`, `image_url` and `inputs`). Removing parameters would otherwise
  shift later positional arguments onto the wrong fields, so a positional call
  such as `search("q", 5)` now raises `TypeError` before any request is sent.
  Pass `count` and the rest by keyword.
- **Chat search tools: `topic` removed** from `WebSearchOptions`
  (`OctenSearchToolParameters`, `OctenBroadSearchToolParameters`). Other extra
  fields still pass through, but `topic` raises `ValidationError`, whether the
  tool is a model or a dict.
- **`client.image_search.search()`: `topic` and `html_snippet` removed**, with
  `HtmlSnippetOptions`. No replacement.
- **`client.embedding.create()`: `truncation` removed** (no replacement), and
  `timeout` is now keyword-only, so a call that passed `truncation` by position
  raises `TypeError` instead of setting the timeout. `EmbeddingRequest` refuses
  `truncation` too.
- **`client.place_search.search()`: `places.max_reviews` removed**; passing it
  raises `OctenValidationError`. No replacement.
- **`client.monitors.list_runs()`: `only_changes` removed.** Until 2026-12-03
  the API filtered it by `items_notified > 0`; since then it is a synonym of
  `only_changed`. Passing it raises `TypeError`; its position is kept, so
  `limit`, `cursor` and `timeout` passed by position still bind. Two new
  keyword-only filters replace it (see Added).
- **`client.monitors.update()`: `name=None` now sends `null`** (the API
  regenerates the name, as for `""`) instead of raising `OctenValidationError`.
- **`MonitorUpdateRequest` refuses an explicit `None`** for `status`, `type`,
  `topic`, `page` and `schedule`, which the API can't set to null. Leave them
  out to keep them unchanged.
- Constants `TOPIC_OPTIONS` and `IMAGE_TOPIC_OPTIONS` removed from
  `octen.utils.constants`.

### Added

- **Business Search `records`**: SEC filing passages that match the query.
  `client.search.business_search(..., records=BusinessRecordOptions(...))`
  (keyword-only; `enable` defaults to on, `count` 1–20 defaults to 5, `sources`
  takes `"edgar"`) and `BusinessSearchResponse.records`.
- **`client.monitors.list_runs(only_changed=True)`** (keyword-only): only runs
  with changes (`items_changed > 0`). This is what `only_changes=True` has
  returned since 2026-12-03.
- **`client.monitors.list_runs(only_notified=True)`** (keyword-only): only runs
  that generated events (`items_notified > 0`). Use it for the results
  `only_changes=True` returned before 2026-12-03.
- **`client.monitors.update(type=...)`**: the API rejects a change of type
  (`400100`); sending the current type has no effect. It can't be null.
- A contract test compares every request body, method parameter and Monitor
  query parameter with a snapshot of the public OpenAPI spec.

## [0.14.0] — 2026-11-30

### Added

- **Monitor API: `client.monitors`**, also on `AsyncOcten`, covering all nine
  endpoints: `create` (`POST /monitors`), `list` (`GET /monitors`), `get`,
  `update` (`PATCH`), `delete`, `trigger` (`POST /monitors/{id}/trigger`),
  `list_runs`, `get_run` and `list_events`. Ids are URL-escaped in the path.
  Obvious mistakes (missing topic or page settings, out-of-range limits, an
  http webhook URL, too many URLs or metadata pairs) raise
  `OctenValidationError` before the request is sent.
- **`update()` distinguishes "unchanged" from "remove"**: keywords default to
  the new `NOT_GIVEN` sentinel; `None` sends `null` for the fields the API lets
  you clear and raises `OctenValidationError` for the others.
- **`verify_webhook(body, headers, secret)`** verifies Monitor webhook
  signatures (HMAC-SHA256, 300-second timestamp tolerance) and raises the new
  `OctenWebhookVerificationError`. `MonitorWebhookPayload` types the payload.
- **`OctenAPIError.code`**: the numeric business code from the response body,
  such as `409101`, or `None`.
- **`OctenAPIError` masks webhook signing secrets** (`octen_whsec_…`) in its
  message and `response_data`. When a create or update response that can't be
  used holds a secret, the pydantic error is neither quoted in the message nor
  chained, since it can quote (and cut) the secret. Masking covers object keys
  and walks the body without recursion, so a deeply nested error body still
  raises `OctenAPIError`.
- **Request validation errors don't quote a webhook secret**: when a request
  fails validation with a secret among its fields (for example a response's
  webhook config passed back to `update()`), the error says where it failed,
  not the values.
- `list_events` requires each event to have an `event_id` (`MonitorEvent`).

### Changed

- Monitor writes (`create`, `update`, `delete`, `trigger`) are retried only on
  HTTP 429 or a connection error before sending, never after the request may
  have reached the server, regardless of `retry_after_send`, and they don't
  follow redirects: the API has no idempotency key. Other endpoints keep their
  retry and redirect behaviour.
- `HTTPClient.request` and `AsyncHTTPClient.request` take a keyword-only
  `idempotent` flag (default `True`).

## [0.13.1] — 2026-11-23

### Added

- **`result_type` on `client.search.search()` and `client.search.broad_search()`**,
  also on `AsyncOcten`. `"standard"` (default) returns results as your parameters
  specify; `"dynamic"` returns only relevant results, up to `count`, and adjusts
  highlight length per result. On `broad_search()` it applies to every sub-query
  and is sent inside `search_options`. The parameter is keyword-only, so existing
  positional calls bind exactly as before. Any value other than `"standard"` or
  `"dynamic"`, including an empty string, raises `OctenValidationError` before the
  request is sent. When it is not set, the request body is unchanged.
  `SearchOptions` and `SearchRequest` gain the same field; `search_premier()` is
  unchanged.

## [0.13.0] — 2026-11-21

### Added

- **`client.search.search_premier()`** for Web Search Premier
  (`/search-premier`): deeper retrieval and reranking, with the same filters and
  response shape as `search()`. It takes no `topic`, and adds `result_type`:
  `"dynamic"` returns only relevant results, up to `count`, and adjusts highlight
  length per result. Also on `AsyncOcten`. New request model
  `PremierSearchRequest`.
- **`client.design_search.search()`** for Design Search (`/design-search`):
  design references as image results (web pages, page sections, app screens,
  slides) with their `design_facts` and reusable HTML `snippet`, plus web results
  on the same query. Image and web options nest under `images` and `web_search`;
  `images.group_id` returns a whole page or deck in order, without a `query`.
  Also on `AsyncOcten`. New models `DesignSearchRequest`, `DesignSearchResponse`,
  `DesignImageOptions`, `DesignSnippetOptions` and `DesignWebSearchOptions`.

## [0.12.0] — 2026-11-17

### Added

- **`retry_after_send`** on `Octen(...)` and `AsyncOcten(...)`. Default `True`,
  so behaviour is unchanged from 0.11.1. Set it to `False` and a failure after
  the request may have been sent — a client-side timeout, or the connection
  dropping mid-response — raises at once instead of being retried: the server may
  already have served and billed the call, so retrying it can charge twice.
  Failures before sending (connection refused, DNS, connect or pool timeout)
  and 408 / 429 / 5xx retries are unaffected. The parameter is keyword-only.
- **`request_sent`** on `OctenTimeoutError` and `OctenConnectionError`: `False`
  when the request definitely was not sent, `True` when it may have reached the
  server, `None` when not classified (streaming).

### Changed

- Transport failures are now raised `from` the original `httpx` exception, so
  it is available on `__cause__` as the README already stated (it was only on
  `__context__` before).

## [0.11.1] — 2026-11-03

### Fixed

- **The package could not be imported on Python 3.8**, which it has advertised
  support for throughout. `Annotated` was imported from `typing`, where it only
  exists from 3.9; it arrived here on 2026-08-31, so 0.9.0 and 0.10.0 both
  shipped to PyPI unimportable on the floor of their own `requires-python`.
  pip installed them regardless. It now comes from `typing_extensions`, which
  pydantic already requires, so nothing new is pulled in — and
  `typing-extensions` is declared directly, since the package imports it
  rather than merely inheriting it.

  Caught by the release workflow added in #16: the 3.8 leg failed and the
  publish job was skipped, so no broken release went out.

## [0.11.0] — 2026-11-03

### Added

- **`search.news_search()`** — wraps `POST /news-search`. Returns ranked
  articles and `subjects`: the coverage grouped into storylines, each with a
  summary and the span it covers, read through `NewsSearchResponse.subjects`.
  Omit `subjects` to take the server's own default rather than pinning a copy
  of it client-side.
- **`search.pulse_search()`** — wraps `POST /pulse-search`. Predicts the URL a
  query most likely means in about 10ms, for official docs, help centres and
  sites you could almost name. `PulseSearchRequest` extends
  `OctenRequestModel` rather than `CommonSearchOptions`: a destination
  predictor takes no domain, text, time or language filter, and `count` caps
  at 10 rather than 100. `PulseSearchResponse.billed_mode` reads which mode
  was charged.

  In `lite` the API returns URLs **without a scheme**. They come back as sent
  — this is a client, not an adapter — so prepend one before fetching.
- **`client.place_search.search()`** — wraps `POST /place-search`. Real-world
  places as structured cards: name, category, address, coordinates, phone,
  website, opening hours, status, rating and review count. A coordinate pair
  puts a `distance` on every card, `radius` caps how far, and `user_location`
  covers the case where only the city is known. Read through
  `PlaceSearchResponse.places`, with `.location` giving the point the search
  ran against.

  A resource of its own rather than a method on `SearchResource`, because the
  endpoint is not a search variant: the web filters nest under `web_search`
  instead of sitting beside `query`, and `web_search.enable` is off by default
  — the places are the answer and the pages cost context, the inverse of every
  other search endpoint. Its models are built from scratch for the same
  reason; reusing `CommonSearchOptions` would have produced a flat shape the
  endpoint does not accept.

  Half a coordinate pair, or a `radius` without one, raises
  `OctenValidationError` before the request leaves, naming the missing half —
  the API answers both with a `400` that cannot.
- **`places.max_reviews`** on `place_search.search()` (0-5). The API returns
  review excerpts per place, but `PlacesOptions` forbids extra fields, so
  `places={"max_reviews": 3}` was rejected before HTTP. Off by default, which
  is what the server already does.
- **`search.business_search()`** — wraps `POST /business-search`. Returns the
  companies and people behind a query as entity cards (profile, identifiers,
  financial metrics, key people, career history, recent announcements)
  alongside the ranked sources, read through
  `BusinessSearchResponse.entities`. The domain, time and language filters
  narrow the results only, never the cards.
- Both are on the async client with identical signatures, with a test pinning
  that the two clients send byte-identical bodies.
- `PlaceSearchRequest`, `PlaceSearchResponse`, `UserLocation`,
  `PlacesOptions` and `PlaceWebSearchOptions` are exported from
  `octen.models` and from the package root.
- `CommonSearchOptions`, `SubjectsOptions`, `EntitiesOptions`,
  `NewsSearchRequest`, `BusinessSearchRequest`, `NewsSearchResponse` and
  `BusinessSearchResponse` are exported from `octen.models`.

### Changed

- **`SearchOptions` now extends a new `CommonSearchOptions`.** The base carries
  what every search-family endpoint accepts; `SearchOptions` keeps the six that
  only `/search` and `/broad-search` take (`topic`, `include_text`,
  `exclude_text`, `format`, `safesearch`, `include_images`). The new endpoints
  extend the base, so a parameter added for one endpoint is not silently
  advertised on the others. No field left `SearchOptions`, so nothing written
  against it changes.

### Verified

- **`country` is not supported, and the API does not say so.** It was added in
  0.7.2 against a live check and removed in 0.7.4; the 0.7.2 entry still reads
  as current if taken on its own, which is how it keeps being reported as a
  documented parameter. Re-checked 2026-10-29: `/search` accepts `country`
  with a 200 and identical results for no value, `JP`, `DE` and the invalid
  `ZZ` — it is ignored, not honoured, and an invalid code raises no error. The
  SDK offers it nowhere, and a test now keeps it that way.

### Deprecated

- **`topic`** on `search()` and `broad_search()`. The API no longer documents
  it; the backend still honours it, so the parameter keeps working and only the
  docstring changes. Use `news_search()` for news.
- **`topic` and `html_snippet`** on `image_search()`. Both serve the design
  corpus, which is withdrawn from the public surface pending an endpoint of its
  own. Still accepted, so upgrading does not break callers.
- Image search is no longer described as invite-only beta — the API opened it
  to every account. Video search remains invite-only.

## [0.10.0] — 2026-09-29

### Added

- **Extract `mode`.** `extract(mode=...)` accepts `"standard"`, `"advanced"`
  or `"auto"` on both the sync and async clients. Unset, the field is omitted
  and the server uses `"standard"`; the SDK does not inject a default. An
  unknown value raises `OctenValidationError` before the request is sent.
  Advanced and auto are slower, so raise `timeout` (e.g. to 60) and
  `request_timeout` with it.

- **`ExtractItem.resolved_mode`.** The mode actually used for each successful
  URL (`"standard"` or `"advanced"`; typed `str` so a new value never breaks
  parsing). It can differ from the requested mode: auto picks per URL, and an
  advanced request can resolve to standard.

- **Billing by mode.** `ExtractResponse.successful_by_mode`, `standard_urls`
  and `advanced_urls` read `meta.usage.successful_by_mode`. Billing is
  authoritative from these, not from counting `resolved_mode`.

- **Extract `include_links`.** Pass an `ExtractLinksOptions` or a dict
  (`scope`: `"prefer_internal"` / `"prefer_external"`, `max_links`: 1-1000);
  `{}` uses the server defaults. Links arrive on `ExtractItem.links` as
  `ExtractLink(url, anchor_text, is_external)`. `max_links` is validated
  client-side because the server rejects rather than clamps it.

- `mode` and `include_links` are appended after `request_timeout`, so
  existing positional calls bind as before.

## [0.9.0] — 2026-09-08

Reliability fixes across the HTTP, validation and streaming layers. Several
change which exception you catch; those are marked as compatibility notes.

### Changed

- **Exception types are the SDK's own everywhere.** *(compatibility)* A bad
  parameter value raised `pydantic.ValidationError`, a malformed 2xx body
  raised a pydantic error or an internal `TypeError`, and a streaming 429 with
  an `Retry-After` header the SDK could not parse raised `ValueError`. Now:
  value errors are `OctenValidationError`, malformed successful responses are
  `OctenAPIError(status_code=200)`, and transport failures are
  `OctenTimeoutError`/`OctenConnectionError`. The original exception stays on
  `__cause__`. Code that catches `pydantic.ValidationError` or `httpx`
  exceptions from SDK calls must switch to the Octen exceptions.

- **A wrong call shape raises `TypeError`.** *(compatibility)* The async
  search methods had a guard that raised `OctenValidationError` for an unknown
  keyword, because their `**kwargs` signature would otherwise have dropped it.
  Their signatures are now explicit, so Python raises `TypeError` naming the
  parameter — the same as the sync methods.

- **A truncated stream fails.** *(compatibility)* A stream that ended without
  `[DONE]`, a typed `finish` event or an OpenAI-style `finish_reason` was
  treated as a complete response; a malformed event was skipped silently.
  Both now raise `OctenStreamError`. A caller who previously received a short
  answer will now see an exception — which is the point: the two were
  indistinguishable.

- **`EmbeddingRequest.input` is always a list.** *(compatibility)* The public
  API still accepts a single string, but the model attribute and the wire
  format are now `List[str]`. Code reading `request.input` expecting a string
  needs updating.

- **`tools=[]` is preserved.** An explicit empty tools list was treated as if
  tools had not been passed at all. The two now produce different requests.

- **An explicit client `timeout` applies to chat.** `Octen(timeout=10)`
  reached every endpoint except chat, which always substituted its own 60s
  default. `timeout` is now `Optional[float] = None`: unset keeps the endpoint
  defaults (30s, 60s for chat), and an explicit value applies everywhere.
  Default construction is unchanged.

### Fixed

- **A 2xx response must carry a usable payload.** `null`, `[]`, `{}` and
  primitives were returned as data, as was an envelope whose `code` was
  non-zero — so a caller could not distinguish a failure from a result. All
  now raise `OctenAPIError`. A string or absent `code` is left to the
  endpoint's response model, so OpenAI-compatible chat responses are
  unaffected.

- **Error messages no longer lose information.** Extraction consulted only
  `msg`, `message` and `str(error)`: a nested `{"error": {"message": …}}`
  stringified the dict, `detail` was ignored, and a plain-text upstream body
  was replaced by "HTTP 502: Bad Gateway". The order is now `msg` →
  `message` → `detail` → a recursive `error`, then up to 500 characters of a
  non-JSON body, then the status.

- **`Retry-After` is parsed properly.** Both the request and the stream path
  ran `int()` on the raw header, so an HTTP-date or any junk raised
  `ValueError` out of the SDK. Delta-seconds and HTTP-date are both accepted,
  invalid values are ignored in favour of the existing backoff, and
  `retry_after` is now a float. `RetryHandler` also honours a delay of `0`
  instead of treating it as absent.

- **SSE framing follows the protocol.** `data:` without a space was dropped
  entirely, and each data line was parsed on its own, so a JSON object split
  across data lines was lost. Data lines within one event are now joined and
  parsed once.

- **`[DONE]` ends the stream.** The sentinel was skipped and iteration
  continued, so anything the server sent after it was still yielded.

- **Empty embedding input fails locally.** `""`, `"   "`, `[]` and a list
  containing a blank string were sent to the API, which could only answer with
  an opaque 400.

- **Async embedding and search bind their arguments.** Both took
  `*args, **kwargs` and read only known keys, so
  `await embedding.create("hello")` sent no input and
  `await search.broad_search("q", 3)` lost the `3`. Their signatures are now
  copies of the sync ones, checked by `inspect`-based parity tests.

- **Requests never send JSON `null`.** Every request now serializes with
  `exclude_none=True, mode="json"`, so unset fields are omitted and nested
  option objects go out as JSON types.

## [0.8.0] — 2026-08-31

Aligns request validation with the API reference. Every limit and every
removal in this release was verified against the live API, not read off the
docs — several of them because the documented and actual behaviour differed.

### Changed

- **Request models now reject unknown fields.** `SearchOptions`,
  `SearchRequest`, `BroadSearchRequest`, `ImageSearchRequest` and
  `VideoSearchRequest` moved from `OctenBaseModel` (`extra="allow"`) to
  `OctenRequestModel` (`extra="forbid"`), matching `ExtractRequest` and the
  VL embedding models and the rule stated in `models/base.py`.

  This is the breaking change in this release. Previously an undeclared
  keyword was kept and forwarded, so a parameter the SDK had not caught up
  with yet still reached the API — and a misspelled one was sent as-is and
  silently ignored by the server. Now both raise a `ValidationError` at
  construction. If you were relying on passing a parameter this SDK does not
  declare, it will stop working until the SDK adds it.

- **`include_domains` / `exclude_domains` limits corrected** to 1200 entries
  of up to 60 characters each, on both search and the chat search tools. They
  were 1000 / 150 entries of up to 30 characters, so the SDK was rejecting
  calls the API accepts — a 38-character hostname never left the client.
  `include_text` / `exclude_text` remain 5 entries of 30 characters.

- **`SearchOptions` in the chat models** gained the 1200-entry limit on both
  domain fields, which previously had none.

- **`image_search.search()` takes exactly one input.** `query` and
  `image_url` are alternatives; passing both used to build a two-element
  `inputs` array that the API always answered with
  `400 Inputs exceeds 1 entries`. It now raises `OctenValidationError`.

- **`html_snippet.max_tokens`** constrained to 100–100000 (was `>= 1`, no
  ceiling); the API rejects anything below 100.

- **Async `search()` / `broad_search()` reject unknown keywords.** They
  cherry-pick keys out of `**kwargs`, so an unknown one was dropped in
  silence and the request models never saw it: `include_domain=` (no
  trailing `s`) returned a successful, unfiltered search.

### Removed

- **`include_videos` from `search()` and `broad_search()`** (sync and async).
  The search API reference does not document it. It remains on `extract()`,
  which does. The `videos` field on `SearchResult` is kept — it is a response
  passthrough.

- **`time_range` / `start_time` / `end_time` from `image_search.search()`**
  (sync and async). `/image-search` has no time filters and does not reject
  the fields: `time_range="zzz"` returns `200` with unfiltered results, where
  `/search` and `/video-search` both return `400`. A time-scoped image search
  failed silently. These parameters are unchanged on `search()`,
  `broad_search()` and `video_search()`.

## [0.7.5] — 2026-07-27

### Added
- `language` search parameter (list of ISO 639-1 codes) for language filtering on search, broad_search, and the chat search tools.

## [0.7.4] — 2026-07-24

### Removed
- `country` search parameter removed from `search()`, `broad_search()`, and the chat search tools.

## [0.7.3] — 2026-07-20

### Changed
- `country` parameter description aligned with the official wording: "Follow ISO 3166, the International Standard for country codes and codes for their subdivisions".

## [0.7.2] — 2026-07-16

Adds the new `country` search parameter (live-verified against the API) and
aligns the Chat API tool surface with the current `/v1/chat/completions`
contract (new `octen_broad_search` server tool + missing `octen_search`
parameters).

### Added
- **`country`** request parameter (sync + async `search()` and
  `broad_search()`) — country code for region-specific search results.
  ISO 3166-1 alpha-2 (e.g. `"US"`, `"JP"`), or `"auto"` (default) to
  determine automatically. See
  https://en.wikipedia.org/wiki/ISO_3166-1_alpha-2. On `/search` it is a
  top-level request field; on `/broad-search` it is nested inside
  `search_options` (the server ignores a top-level `country` there), which
  the SDK handles automatically. Omitted from the request body when unset.
- **`octen_broad_search` built-in chat server tool** — new
  `OctenBroadSearchTool` / `OctenBroadSearchToolParameters` models (exported
  from `octen` and `octen.models`). A peer of `octen_search` in the chat
  `tools` array: fans the search out into up to `max_queries` sub-queries
  (1-30, default 5) and accepts the same shared web-search options.
  `chat.create(tools=[...])` (sync + async) accepts the model or a plain
  `{"type": "octen_broad_search", ...}` dict. Live-verified: returns
  `search_results` in the response.
- **`OctenSearchToolParameters`: `topic`, `time_range`, `include_images`,
  `country`** — the four web-search options the chat tool was missing
  relative to the spec's `WebSearchOptions` (`topic` general/news,
  `time_range` day/week/month/year or d/w/m/y, `include_images` bool,
  `country` ISO 3166-1 alpha-2 or `"auto"`). Omitted from the request body
  when unset. `topic` + `time_range` live-verified on `octen_search`.
- **`WebSearchOptions`** chat model — the shared per-search option set
  composed by both server search tools (`OctenSearchToolParameters` =
  `max_searches` + `WebSearchOptions`; `OctenBroadSearchToolParameters` =
  `max_queries` + `WebSearchOptions`), mirroring the OpenAPI component so
  the two tools never drift.

### Changed
- `OctenSearchTool.type` / `OctenBroadSearchTool.type` are now validated to
  their fixed discriminator values (`"octen_search"` /
  `"octen_broad_search"`), so a mistyped `type` fails at the SDK boundary
  instead of producing an ambiguous tools-union match.

## [0.7.1] — 2026-07-06

Aligns the Extract API resource and models with the current API reference
(https://docs.octen.ai/api-reference/extract).

### Removed
- **`include_favicon`** request parameter (sync + async `extract()`). The page
  `favicon` is now returned by default when available, so the flag is no longer
  needed or accepted by the API.

### Added
- **`ExtractItem.cover_image`** (`ExtractCoverImage` with `url`) — the page
  cover image, returned when `include_images=True` and the page has one.
  `ExtractCoverImage` is exported from `octen.models`.

## [0.5.0] — 2026-06-23

Aligns the Search API resource and models with the current API reference
(https://docs.octen.ai/api-reference/search).

### Added
- **`topic`** request parameter (`general` / `news`, default `general`) for
  choosing broad web vs. news-focused search.
- **`time_range`** request parameter — relative time window
  (`day`/`week`/`month`/`year` or `d`/`w`/`m`/`y`).
- **`include_images`** / **`include_videos`** request parameters (bool,
  default `false`).
- `SearchResult` now exposes the documented media/identity fields:
  `favicon`, `cover_image`, `images`, `videos`.
- Filter-list constraints now enforced client-side: `include_domains`
  (≤1000 items), `exclude_domains` (≤150), `include_text` / `exclude_text`
  (≤5 each), and each entry ≤30 characters.

### Changed
- **`highlight.max_tokens`** default `300 → 512`, max `2048 → 20000`.
- **`full_content.max_tokens`** default `1000 → 2048`, min `1 → 100`.

### Removed (breaking)
- **`search_type`** request parameter — removed from the API and from
  `SearchRequest`, `SearchResource.search()`, and the async resource.
- **`SearchResponse.search_type`** property — the field is no longer present
  in the response payload.
- **`SEARCH_TYPES`** constant from `octen.utils.constants` (added
  `TOPIC_OPTIONS` and `TIME_RANGE_OPTIONS`).

### Migration notes
- Replace `search_type="keyword"|"semantic"|"auto"` with `topic="general"|"news"`.
  There is no direct equivalent for keyword/semantic selection in the current API.
- Code reading `response.search_type` should be removed; the response no longer
  reports it.
- Direct importers of `SEARCH_TYPES` should migrate to `TOPIC_OPTIONS` /
  `TIME_RANGE_OPTIONS`.

## [0.4.0] — 2026-05-22

### Added
- **VL (Vision-Language) Embeddings API** — new `client.vl_embedding` /
  `async_client.vl_embedding` resource backed by `POST /vl-embedding`.
  Encodes text, images, and videos into either a single fused vector
  (`enable_fusion=True`) or independent per-element vectors. Supports both
  models (`octen-vl-embedding` ≤ 2048-d, `octen-vl-embedding-large` ≤ 4096-d),
  `fps` video frame-sampling control, and custom `instruct` strings.
  See README → "VL (Multimodal) Embeddings".
- New public types: `VLEmbeddingContent`, `VLEmbeddingInput`,
  `VLEmbeddingRequest`, `VLEmbeddingResult`, `VLEmbeddingUsage`,
  `VLEmbeddingResponse`.
- `examples/vl_embedding_basic.py` covering text-only / fused multimodal /
  independent / typed-content patterns.

### Changed
- **`requirements.txt`** now pins `httpx[http2]>=0.25.0`, matching the
  `pyproject.toml` declaration. Source installs no longer hit
  `ImportError: 'h2' package not installed` on the first request (SDK
  defaults `http2=True`).
- **Response-parsing properties on `VLEmbeddingResponse`** now raise
  `OctenAPIError` (with `request_id`) on schema drift rather than silently
  returning `[]` / `None`. Affects `.items`, `.results`, `.usage`, and the
  new server-level `code != 0` guard.
- **`ChatCompletion.id` is now `Optional[str]`** with a sibling
  `ChatCompletion.request_id` field. A model-level validator mirrors
  `id` ↔ `request_id` so payloads that ship only one of the two parse
  cleanly. **If both are absent, parsing now raises** — losing the
  correlation id is treated as a server-side regression.
- **`ChatCompletion.created` is now `Optional[int]`** (was `float`,
  required). This aligns with `StreamEvent.created` and tolerates the
  live server omitting the field.
- `ChatCompletion.usage` and `StreamEvent.usage` now raise `OctenAPIError`
  (instead of leaking a raw `pydantic.ValidationError`) when `meta.usage`
  is present but malformed.

### Fixed
- `VLEmbeddingResource.create` (sync and async) now wraps Pydantic
  validation failures as `OctenValidationError`, matching the documented
  `Raises:` contract.
- `VLEmbeddingResponse.get_embeddings()` reads from validated `items`
  rather than raw dicts, so malformed rows surface as `OctenAPIError`
  instead of returning a list with `None` slots.
- `AsyncVLEmbeddingResource` no longer inherits from the sync resource;
  this prevents accidentally calling the sync `create` (which would
  return an un-awaited coroutine on the async HTTP client).

### Migration notes
- Callers that previously asserted `pytest.raises(pydantic.ValidationError)`
  against `vl_embedding.create()` should switch to
  `pytest.raises(OctenValidationError)`.
- Callers reading `ChatCompletion.created` should handle `None`.
- Callers that previously caught nothing on response drift will now see
  `OctenAPIError`; this is the new documented contract.

## [0.3.0] — Prior release

- Initial Extract API resource. See `git log` for details.
