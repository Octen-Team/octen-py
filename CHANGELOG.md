# Changelog

All notable changes to the Octen Python SDK will be documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
