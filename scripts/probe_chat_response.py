"""Dump raw chat response payload to understand the schema drift."""
import json
import os
import sys
from octen.core.http_client import HTTPClient

api_key = os.environ.get("OCTEN_API_KEY")
if not api_key:
    sys.exit("Set OCTEN_API_KEY before running this probe.")

client = HTTPClient(
    base_url="https://api.octen.ai",
    api_key=api_key,
    timeout=30.0,
    max_retries=1,
    http2=True,
)
for model in ("openai/gpt-5.4", "octen/gpt-4o-mini"):
    try:
        resp = client.request(
            method="POST",
            endpoint="/v1/chat/completions",
            json={"model": model, "messages": [{"role": "user", "content": "say ok"}], "max_tokens": 5},
            timeout=30.0,
        )
        print(f"### model={model}\n{json.dumps(resp, indent=2, ensure_ascii=False)[:2000]}\n")
        break
    except Exception as e:
        print(f"model={model} -> {type(e).__name__}: {str(e)[:200]}")
