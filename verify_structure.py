#!/usr/bin/env python3
"""验证 SDK 结构和导入"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(__file__))

print("=" * 80)
print("Octen Python SDK 结构验证")
print("=" * 80)

# 测试基础导入
print("\n1. 测试基础导入...")
try:
    from octen import __version__
    print(f"   ✓ 版本: {__version__}")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试客户端导入
print("\n2. 测试客户端导入...")
try:
    from octen import Octen
    print(f"   ✓ Octen 客户端")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试异步客户端导入
print("\n3. 测试异步客户端导入...")
try:
    from octen import AsyncOcten
    print(f"   ✓ AsyncOcten 客户端")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试异常导入
print("\n4. 测试异常导入...")
try:
    from octen import (
        OctenError,
        OctenAPIError,
        OctenTimeoutError,
        OctenConnectionError,
        OctenValidationError,
        OctenRateLimitError,
        OctenAuthenticationError,
    )
    print(f"   ✓ 所有异常类")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试数据模型导入
print("\n5. 测试数据模型导入...")
try:
    from octen import (
        HighlightOptions,
        FullContentOptions,
        SearchRequest,
        SearchResponse,
        EmbeddingRequest,
        EmbeddingResponse,
    )
    print(f"   ✓ 所有数据模型")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试客户端实例化
print("\n6. 测试客户端实例化...")
try:
    client = Octen(api_key="test-key")
    print(f"   ✓ Octen 客户端创建成功")
    print(f"   - 搜索资源: {client.search}")
    print(f"   - 嵌入资源: {client.embedding}")
    client.close()
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试数据模型验证
print("\n7. 测试数据模型验证...")
try:
    # 测试 SearchRequest
    search_req = SearchRequest(
        query="test query",
        count=5,
        search_type="auto"
    )
    print(f"   ✓ SearchRequest: query='{search_req.query}', count={search_req.count}")

    # 测试 HighlightOptions
    highlight_opts = HighlightOptions(enable=True, max_tokens=300)
    print(f"   ✓ HighlightOptions: enable={highlight_opts.enable}")

    # 测试 EmbeddingRequest
    embed_req = EmbeddingRequest(input="test text")
    print(f"   ✓ EmbeddingRequest: input='{embed_req.input}'")

except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试核心模块
print("\n8. 测试核心模块...")
try:
    from octen.core import HTTPClient, RetryHandler
    print(f"   ✓ HTTPClient")
    print(f"   ✓ RetryHandler")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

# 测试资源模块
print("\n9. 测试资源模块...")
try:
    from octen.resources import SearchResource, EmbeddingResource
    print(f"   ✓ SearchResource")
    print(f"   ✓ EmbeddingResource")
except Exception as e:
    print(f"   ✗ 失败: {e}")
    sys.exit(1)

print("\n" + "=" * 80)
print("✓ 所有验证通过！SDK 结构正确。")
print("=" * 80)
