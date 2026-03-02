# Octen Python SDK 快速开始

## 安装

```bash
pip install octen
```

## 获取 API Key

访问 [Octen 控制台](https://console.octen.ai) 获取您的 API Key。

## 基础示例

### 1. Web 搜索

```python
from octen import Octen

# 创建客户端
with Octen(api_key="your-api-key") as client:
    # 执行搜索
    response = client.search.search("Python programming", count=5)

    # 处理结果
    for result in response.results:
        print(f"标题: {result['title']}")
        print(f"URL: {result['url']}")
        print(f"摘要: {result.get('highlight', '')}")
        print("-" * 80)
```

### 2. 文本嵌入

```python
from octen import Octen

with Octen(api_key="your-api-key") as client:
    # 单个文本嵌入
    response = client.embedding.create("Hello, world!")
    vector = response.get_first_embedding()
    print(f"向量维度: {len(vector)}")

    # 批量文本嵌入
    texts = ["text 1", "text 2", "text 3"]
    response = client.embedding.create(texts)
    vectors = response.get_embeddings()
    print(f"生成了 {len(vectors)} 个向量")
```

### 3. 高级搜索

```python
from octen import Octen, HighlightOptions, FullContentOptions

with Octen(api_key="your-api-key") as client:
    response = client.search.search(
        query="机器学习",
        count=10,
        search_type="semantic",  # 语义搜索
        include_domains=["github.com", "arxiv.org"],
        highlight=HighlightOptions(enable=True, max_tokens=500),
        full_content=FullContentOptions(enable=True, max_tokens=2000)
    )

    for result in response.results:
        print(result['title'])
```

## 异步用法

```python
import asyncio
from octen import AsyncOcten

async def main():
    async with AsyncOcten(api_key="your-api-key") as client:
        # 异步搜索
        response = await client.search.search("Python", count=5)

        # 并发执行
        search_task = client.search.search("AI")
        embedding_task = client.embedding.create("Hello")

        results, embeddings = await asyncio.gather(
            search_task,
            embedding_task
        )

asyncio.run(main())
```

## 错误处理

```python
from octen import (
    Octen,
    OctenAPIError,
    OctenTimeoutError,
    OctenRateLimitError,
)

with Octen(api_key="your-api-key") as client:
    try:
        response = client.search.search("query")
    except OctenRateLimitError as e:
        print(f"速率限制: 请在 {e.retry_after} 秒后重试")
    except OctenTimeoutError as e:
        print(f"请求超时: {e}")
    except OctenAPIError as e:
        print(f"API 错误: {e}")
```

## 更多示例

查看 `examples/` 目录获取更多示例：

- `basic_usage.py` - 基础用法
- `advanced_usage.py` - 高级功能
- `async_usage.py` - 异步用法

## 文档

完整文档请访问: https://docs.octen.ai

## 支持

- GitHub Issues: https://github.com/octen/octen-python-sdk/issues
- Email: support@octen.ai
