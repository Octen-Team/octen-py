"""Basic extract usage examples

Demonstrates the core URL extraction features of the Octen SDK.
"""

from octen import Octen


def main():
    with Octen(api_key="octen-your-key") as client:
        print("=" * 80)
        print("Octen SDK -- Extract Basic Usage Examples")
        print("=" * 80)

        # -- 1. Single URL extract --
        print("\n1. Single URL Extract")
        print("-" * 80)

        response = client.extract.simple_extract("https://example.com")
        for item in response.items:
            print(f"URL:    {item.url}")
            print(f"Status: {item.status}")
            print(f"Title:  {item.title}")
            if item.full_content:
                print(f"Content (first 200 chars): {item.full_content[:200]}...")

        # -- 2. Batch extract with markdown format --
        print("\n2. Batch Extract (markdown format)")
        print("-" * 80)

        response = client.extract.extract(
            urls=[
                "https://octen.ai",
                "https://docs.octen.ai",
            ],
            format="markdown",
        )

        print(f"Total URLs:      {response.total_urls}")
        print(f"Successful URLs: {response.successful_urls}")
        print(f"Latency (ms):    {response.latency}")

        for i, item in enumerate(response.items, 1):
            print(f"\nResult {i}:")
            print(f"  URL:    {item.url}")
            print(f"  Status: {item.status}")
            print(f"  Title:  {item.title}")
            if item.status == "failed":
                print(f"  Error:  {item.error_message}")

        # -- 3. Extract with query-driven highlights --
        print("\n3. Extract with Highlights")
        print("-" * 80)

        response = client.extract.extract(
            urls=["https://en.wikipedia.org/wiki/Python_(programming_language)"],
            query="async programming",
            format="markdown",
        )

        for item in response.items:
            print(f"URL: {item.url}")
            if item.highlights:
                print(f"Highlights ({len(item.highlights)}):")
                for h in item.highlights[:3]:
                    print(f"  - {h[:120]}...")

        # -- 4. Extract with media (images / cover image) --
        # favicon is returned by default when available; include_images also
        # returns cover_image when the page has one.
        print("\n4. Extract with Media")
        print("-" * 80)

        response = client.extract.extract(
            urls=["https://octen.ai"],
            include_images=True,
            include_videos=False,
            include_audio=False,
        )

        for item in response.items:
            print(f"URL:     {item.url}")
            print(f"Favicon: {item.favicon}")
            if item.cover_image:
                print(f"Cover:   {item.cover_image.url}")
            if item.images:
                print(f"Images:  {len(item.images)} returned")

        # -- 5. Custom cache window --
        print("\n5. Custom Cache Window")
        print("-" * 80)

        response = client.extract.extract(
            urls=["https://news.ycombinator.com"],
            max_age_seconds=600,  # accept a result cached within last 10 minutes
            timeout=20,
        )

        for item in response.items:
            print(f"URL:    {item.url}")
            print(f"Status: {item.status}")
            print(f"Time last crawled: {item.time_last_crawled}")

        # -- 6. Mixed batch with mode="auto" --
        # auto picks per URL: standard where it suffices, advanced only for
        # hard URLs, each billed at the mode it used. Advanced/auto are
        # slower, so raise the per-URL timeout and the local HTTP deadline.
        print("\n6. Mixed Batch with mode=\"auto\"")
        print("-" * 80)

        response = client.extract.extract(
            urls=[
                "https://example.com",
                "https://www.reddit.com/r/Python/",
            ],
            mode="auto",
            timeout=60,
            request_timeout=90.0,
        )

        for item in response.items:
            # resolved_mode is the mode actually used; it can differ from the
            # request (auto never reports "auto").
            print(f"{item.status:8} {item.resolved_mode or '-':9} {item.url}")
        # Billing is authoritative from meta.usage.successful_by_mode.
        print(f"Billed: standard={response.standard_urls} advanced={response.advanced_urls}")

        # -- 7. Standard first, retry the weak ones with advanced --
        # Cheapest for batches that are mostly ordinary sites. A standard
        # result can report "success" with only a page skeleton, so treat
        # "No Main Content" as a miss too.
        print("\n7. Standard First, Advanced Retry")
        print("-" * 80)

        urls = [
            "https://example.com",
            "https://www.linkedin.com/company/openai/",
        ]
        response = client.extract.extract(urls=urls)  # mode omitted -> standard

        def needs_retry(item):
            if item.status == "failed":
                return True
            structure = item.page_structure.primary if item.page_structure else None
            return structure == "No Main Content"

        results = {item.url: item for item in response.items}
        retry = [item.url for item in response.items if needs_retry(item)]
        if retry:
            print(f"Retrying {len(retry)} URL(s) with advanced: {retry}")
            retried = client.extract.extract(
                urls=retry,
                mode="advanced",
                timeout=60,
                request_timeout=90.0,
            )
            results.update({item.url: item for item in retried.items})

        # Keyed by the URL the server returned, which may be normalised, so
        # a requested URL can be missing from the map.
        for url in urls:
            item = results.get(url)
            if item is None:
                print(f"{'?':8} {'-':9} {url} (not echoed back verbatim)")
                continue
            print(f"{item.status:8} {item.resolved_mode or '-':9} {url}")

        # -- 8. Collect page links --
        print("\n8. Extract with Links")
        print("-" * 80)

        response = client.extract.extract(
            urls=["https://octen.ai"],
            include_links={"scope": "prefer_internal", "max_links": 20},
        )

        for item in response.items:
            for link in item.links or []:
                tag = "ext" if link.is_external else "int"
                print(f"  [{tag}] {link.anchor_text!r} -> {link.url}")


if __name__ == "__main__":
    main()
