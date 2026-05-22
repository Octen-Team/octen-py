"""Live smoke test for the VL embedding SDK against the real Octen API."""

import json
import os
import sys
import traceback

from octen import Octen, VLEmbeddingContent


def section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def dump_response(resp):
    print(f"code={resp.code} msg={resp.msg!r} request_id={resp.request_id}")
    print(f"model={resp.model}")
    for it in resp.items:
        print(f"  result[{it.index}] type={it.type} dim={it.dimension} "
              f"head={it.embedding[:3]}")
    if resp.usage:
        print(f"usage: input_tokens={resp.usage.input_tokens} "
              f"text_tokens={resp.usage.text_tokens} "
              f"image_tokens={resp.usage.image_tokens} "
              f"image_count={resp.usage.image_count} "
              f"duration={resp.usage.duration}")
    print(f"warning={resp.warning}")


def main():
    api_key = os.environ.get("OCTEN_API_KEY")
    if not api_key:
        sys.exit("Set OCTEN_API_KEY before running this smoke test.")
    failures = []

    with Octen(api_key=api_key, http2=False) as client:
        # 1) Text-only
        section("1. Text-only embedding")
        try:
            resp = client.vl_embedding.create(
                model="octen-vl-embedding",
                contents=[{"text": "What is multimodal vector search?"}],
            )
            dump_response(resp)
        except Exception as e:
            failures.append(("text-only", e))
            traceback.print_exc()

        # 2) Multimodal fusion (text + image)
        section("2. Multimodal fusion (text + image)")
        try:
            resp = client.vl_embedding.create(
                model="octen-vl-embedding-large",
                contents=[
                    {"text": "A cute orange cat sitting on a wooden chair"},
                    {"image": "https://upload.wikimedia.org/wikipedia/commons/4/4d/Cat_November_2010-1a.jpg"},
                ],
                enable_fusion=True,
                dimension=2048,
                instruct="Represent the image-text pair for retrieval",
            )
            dump_response(resp)
        except Exception as e:
            failures.append(("fusion", e))
            traceback.print_exc()

        # 3) Independent image embeddings
        section("3. Independent image embeddings")
        try:
            resp = client.vl_embedding.create(
                model="octen-vl-embedding",
                contents=[
                    VLEmbeddingContent(image="https://upload.wikimedia.org/wikipedia/commons/4/4d/Cat_November_2010-1a.jpg"),
                    VLEmbeddingContent(image="https://upload.wikimedia.org/wikipedia/commons/4/4d/Cat_November_2010-1a.jpg"),
                ],
                enable_fusion=False,
            )
            dump_response(resp)
            print("RAW data:", json.dumps(resp.data, indent=2)[:500])
            print("RAW meta:", json.dumps(resp.meta, indent=2))
        except Exception as e:
            failures.append(("independent", e))
            traceback.print_exc()

        # 3b) Independent text embeddings (sanity)
        section("3b. Independent text embeddings (sanity check)")
        try:
            resp = client.vl_embedding.create(
                model="octen-vl-embedding",
                contents=[
                    {"text": "first sentence"},
                    {"text": "second sentence"},
                ],
                enable_fusion=False,
            )
            dump_response(resp)
        except Exception as e:
            failures.append(("independent-text", e))
            traceback.print_exc()

        # 4) Validation guard — invalid model should fail at SDK boundary
        section("4. SDK-side validation: bad model")
        try:
            client.vl_embedding.create(
                model="not-a-real-model",
                contents=[{"text": "hi"}],
            )
            failures.append(("bad-model-not-rejected", "no exception raised"))
        except Exception as e:
            print(f"correctly rejected: {type(e).__name__}: {e}")

    section("SUMMARY")
    if failures:
        print(f"FAIL — {len(failures)} case(s) errored:")
        for name, e in failures:
            print(f"  - {name}: {type(e).__name__ if isinstance(e, Exception) else 'logic'}: {e}")
        sys.exit(1)
    else:
        print("PASS — all live calls returned successfully")


if __name__ == "__main__":
    main()
