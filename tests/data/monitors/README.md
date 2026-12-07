Trimmed production responses captured on 2026-11-30 (GET/POST/PATCH/DELETE /monitors*).
Long lists keep 2 entries and long text fields are cut to 200 characters; field names and
structure are unchanged. Webhook secrets are replaced with the public test secret from the
Monitor Webhooks docs.

`openapi_schemas.json` is not a captured response: it is every schema that the Monitor response
schemas in `tests/test_monitor_contract.py` (`MAPPING`) reference, cut from
`tests/data/openapi/openapi.json` and written with `json.dumps(..., indent=1, sort_keys=True)`.
Regenerate it whenever that snapshot changes; `test_cut_matches_the_full_snapshot` fails until you do.
