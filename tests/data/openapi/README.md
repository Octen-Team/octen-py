# OpenAPI snapshot

## openapi.json

Snapshot of the public Octen OpenAPI spec.

- Source: https://docs.octen.ai/api-reference/openapi.json
- Downloaded: 2026-12-23
- One edit: the `streamContentDelta` example in `/v1/messages` carries a Chinese weather sentence (`delta.text`);
  it is replaced with "Beijing is cloudy turning sunny today, with a high of 32 degrees." because this repository
  is English-only. Re-apply that change after a re-download. No test reads that example.

`tests/test_openapi_request_contract.py` compares against this file: the field names of every request body the SDK
sends (nested objects, array items and maps included), the parameters of the methods that build those bodies, the
query parameters of the Monitor operations, which fields `monitors.update` may set to null, and the operation each
method calls. A default the SDK declares must equal the one in this file. Scalar types, enums, ranges and `required` are not compared. Chat `messages` are a `oneOf` in the
spec and one loose model in the SDK, so they are not compared below the array.

`tests/data/monitors/openapi_schemas.json` is a cut of the Monitor response schemas from this file, used by
`tests/test_monitor_contract.py`; a test checks that the two stay in step.

Update by hand: download again, re-apply the edit above, update the date, regenerate the Monitor cut (see
`tests/data/monitors/README.md`), then fix the SDK or `known_diffs.json`.

## known_diffs.json

Accepted gaps between the SDK and the snapshot. Each entry is
`{ "path": "<SchemaName>.<dotted.path>", "only_in": "sdk" | "spec", "reason": "..." }` and must carry a non-empty
reason. Array items are written `field[]`, map values `field{*}`, chat tool types `ChatToolDefinition{<type>}`.
An entry that no longer matches a gap fails the contract test and must be removed.
