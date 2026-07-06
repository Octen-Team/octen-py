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


if __name__ == "__main__":
    main()
