"""Basic VL (Vision-Language) embedding usage examples.

Demonstrates the multimodal embedding API: text-only, fused multimodal,
independent per-element vectors, and the fps / instruct knobs.
"""

from octen import Octen, VLEmbeddingContent


def main():
    with Octen(api_key="your-api-key") as client:
        print("=" * 80)
        print("Octen SDK -- VL Embedding Basic Usage Examples")
        print("=" * 80)

        # -- 1. Text-only embedding --
        print("\n1. Text-only Embedding")
        print("-" * 80)

        response = client.vl_embedding.create(
            model="octen-vl-embedding",
            contents=[{"text": "What is multimodal vector search?"}],
        )
        vector = response.get_first_embedding()
        print(f"Model:     {response.model}")
        print(f"Dimension: {len(vector) if vector else 0}")
        if response.usage:
            print(f"Tokens:    input={response.usage.input_tokens} text={response.usage.text_tokens}")

        # -- 2. Fused multimodal embedding (text + images + video) --
        print("\n2. Multimodal Fusion")
        print("-" * 80)

        response = client.vl_embedding.create(
            model="octen-vl-embedding-large",
            contents=[
                {"text": "Outdoor tent, 3-4 person, waterproof and windproof"},
                {"image": "https://example.com/tent_setup.jpg"},
                {"image": "https://example.com/tent_inside.jpg"},
                {"video": "https://example.com/tent_demo.mp4"},
            ],
            enable_fusion=True,
            dimension=2048,
            fps=0.3,
            instruct="Represent the outdoor product for retrieval",
        )
        for item in response.items:
            print(f"index={item.index} type={item.type} dim={item.dimension}")
        if response.usage:
            print(
                f"Usage: input_tokens={response.usage.input_tokens} "
                f"image_tokens={response.usage.image_tokens} "
                f"image_count={response.usage.image_count} "
                f"duration={response.usage.duration}s"
            )

        # -- 3. Independent per-image embeddings --
        print("\n3. Independent Image Embeddings")
        print("-" * 80)

        response = client.vl_embedding.create(
            model="octen-vl-embedding",
            contents=[
                {"image": "https://example.com/product_1.jpg"},
                {"image": "https://example.com/product_2.jpg"},
            ],
            enable_fusion=False,
        )
        for item in response.items:
            print(f"index={item.index} type={item.type} dim={item.dimension}")

        # -- 4. Using VLEmbeddingContent objects directly --
        print("\n4. Typed Content Objects")
        print("-" * 80)

        response = client.vl_embedding.create(
            model="octen-vl-embedding",
            contents=[
                VLEmbeddingContent(text="A photo of a cat"),
                VLEmbeddingContent(image="https://example.com/cat.jpg"),
            ],
            enable_fusion=True,
        )
        print(f"Got {len(response.items)} result(s); warning: {response.warning}")


if __name__ == "__main__":
    main()
