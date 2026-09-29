"""Regression smoke test under HTTP/2 (post-fix state).

Hits every resource with a minimal real call to confirm no behavioral change
after enabling httpx[http2] / h2.
"""

import os
import sys
import traceback
from octen import Octen, ChatMessage


def main():
    api_key = os.environ.get("OCTEN_API_KEY")
    if not api_key:
        sys.exit("Set OCTEN_API_KEY before running this smoke test.")
    failures = []

    http2 = os.environ.get("OCTEN_HTTP2", "true").lower() == "true"
    print(f"### running with http2={http2}")
    with Octen(api_key=api_key, http2=http2) as client:
        # 1) Search
        print("\n=== 1. Search ===")
        try:
            r = client.search.search("octen api", count=2)
            print(f"results={len(r.results)}, first title={r.results[0].get('title', '')[:60]!r}")
        except Exception as e:
            failures.append(("search", e))
            traceback.print_exc()

        # 2) Embedding (text-only, existing endpoint)
        print("\n=== 2. Embedding ===")
        try:
            r = client.embedding.create(input="hello world")  # let server pick default
            v = r.get_first_embedding()
            print(f"model={r.model} dim={len(v) if v else 0}")
        except Exception as e:
            failures.append(("embedding", e))
            traceback.print_exc()

        # 3) VL Embedding (new endpoint)
        print("\n=== 3. VL Embedding ===")
        try:
            r = client.vl_embedding.create(
                model="octen-vl-embedding",
                contents=[{"text": "hello"}],
            )
            v = r.get_first_embedding()
            print(f"model={r.model} dim={len(v) if v else 0} type={r.items[0].type}")
        except Exception as e:
            failures.append(("vl_embedding", e))
            traceback.print_exc()

        # 4) Extract
        print("\n=== 4. Extract ===")
        try:
            r = client.extract.extract(urls=["https://example.com"], format="markdown")
            it = r.items[0]
            print(f"url={it.url} status={it.status} title={it.title!r}")
        except Exception as e:
            failures.append(("extract", e))
            traceback.print_exc()

        # 4b) Extract, mode="auto" + include_links. resolved_mode is whatever
        # the server picked per URL, so only check it is present on success
        # rather than asserting it equals the request.
        print("\n=== 4b. Extract (mode=auto, include_links) ===")
        try:
            r = client.extract.extract(
                urls=["https://example.com"],
                mode="auto",
                timeout=60,
                include_links={"max_links": 5},
                request_timeout=90.0,
            )
            it = r.items[0]
            print(
                f"url={it.url} status={it.status} resolved_mode={it.resolved_mode} "
                f"links={len(it.links or [])} by_mode={r.successful_by_mode}"
            )
            if it.status == "success":
                assert it.resolved_mode, "missing resolved_mode on success"
                assert len(it.links or []) <= 5
            assert r.successful_by_mode is not None, "missing meta.usage.successful_by_mode"
        except Exception as e:
            failures.append(("extract auto+links", e))
            traceback.print_exc()

        # 5) Chat (minimal)
        print("\n=== 5. Chat ===")
        try:
            # Try a couple of common model ids; first that works wins.
            from octen.core.exceptions import OctenAPIError
            r = None
            last_err = None
            for m in ("openai/gpt-5.4", "octen/gpt-4o-mini", "openai/gpt-4o", "anthropic/claude-haiku-4.5"):
                try:
                    r = client.chat.create(
                        model=m,
                        messages=[ChatMessage(role="user", content="Reply with one word: OK")],
                        max_tokens=10,
                    )
                    print(f"model={m}")
                    break
                except OctenAPIError as ce:
                    last_err = ce
                    continue
            if r is None:
                raise last_err
            print(f"reply={r.text[:80]!r}")
        except Exception as e:
            failures.append(("chat", e))
            traceback.print_exc()

    print("\n=== SUMMARY ===")
    if failures:
        print(f"FAIL — {len(failures)} regression(s):")
        for name, e in failures:
            print(f"  - {name}: {type(e).__name__}: {e}")
        sys.exit(1)
    print("PASS — all endpoints behave normally under HTTP/2")


if __name__ == "__main__":
    main()
