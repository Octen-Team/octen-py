#!/usr/bin/env python3
"""验证修复后的代码"""

import sys
import traceback

def test_imports():
    """测试模块导入"""
    print("测试 1: 验证模块导入...")
    try:
        from octen import Octen, AsyncOcten
        from octen.core.http_client import HTTPClient
        from octen.core.async_http_client import AsyncHTTPClient
        print("✅ 所有模块导入成功")
        return True
    except Exception as e:
        print(f"❌ 导入失败: {e}")
        traceback.print_exc()
        return False

def test_client_creation():
    """测试客户端创建"""
    print("\n测试 2: 验证客户端创建...")
    try:
        from octen import Octen

        # 创建客户端（不会真正连接）
        client = Octen(api_key="test-key")

        # 验证属性
        assert hasattr(client, 'search'), "缺少 search 属性"
        assert hasattr(client, 'embedding'), "缺少 embedding 属性"
        assert hasattr(client, '_http_client'), "缺少 _http_client 属性"

        # 验证 HTTP 客户端的线程安全特性
        http_client = client._http_client
        assert hasattr(http_client, '_local'), "缺少 _local 属性（线程本地存储）"
        assert hasattr(http_client, '_all_clients'), "缺少 _all_clients 属性"
        assert hasattr(http_client, '_clients_lock'), "缺少 _clients_lock 属性"
        assert hasattr(http_client, '_get_client'), "缺少 _get_client 方法"

        client.close()
        print("✅ 客户端创建和线程安全特性验证成功")
        return True
    except Exception as e:
        print(f"❌ 客户端创建失败: {e}")
        traceback.print_exc()
        return False

def test_thread_local_client():
    """测试线程本地客户端"""
    print("\n测试 3: 验证线程本地客户端...")
    try:
        from octen import Octen
        import threading

        client = Octen(api_key="test-key")
        http_client = client._http_client

        # 获取主线程的客户端
        main_client = http_client._get_client()
        assert main_client is not None, "主线程客户端为空"

        # 再次获取应该返回同一个实例
        main_client2 = http_client._get_client()
        assert main_client is main_client2, "同一线程应该返回同一个客户端实例"

        # 测试另一个线程
        other_thread_client = [None]

        def get_client_in_thread():
            other_thread_client[0] = http_client._get_client()

        thread = threading.Thread(target=get_client_in_thread)
        thread.start()
        thread.join()

        # 不同线程应该有不同的客户端实例
        assert other_thread_client[0] is not None, "其他线程客户端为空"
        assert other_thread_client[0] is not main_client, "不同线程应该有不同的客户端实例"

        # 验证所有客户端都被记录
        assert len(http_client._all_clients) == 2, f"应该有 2 个客户端，实际有 {len(http_client._all_clients)}"

        client.close()
        print("✅ 线程本地客户端验证成功")
        return True
    except Exception as e:
        print(f"❌ 线程本地客户端测试失败: {e}")
        traceback.print_exc()
        return False

def test_async_client():
    """测试异步客户端"""
    print("\n测试 4: 验证异步客户端...")
    try:
        from octen import AsyncOcten
        import asyncio

        async def test():
            async with AsyncOcten(api_key="test-key") as client:
                # 验证属性
                assert hasattr(client, 'search'), "缺少 search 属性"
                assert hasattr(client, 'embedding'), "缺少 embedding 属性"
                assert hasattr(client, '_http_client'), "缺少 _http_client 属性"

                # 验证优化后的方法
                http_client = client._http_client
                assert hasattr(http_client, '_extract_error_message_from_data'), \
                    "缺少 _extract_error_message_from_data 方法"

        asyncio.run(test())
        print("✅ 异步客户端验证成功")
        return True
    except Exception as e:
        print(f"❌ 异步客户端测试失败: {e}")
        traceback.print_exc()
        return False

def test_json_parsing_optimization():
    """测试 JSON 解析优化"""
    print("\n测试 5: 验证 JSON 解析优化...")
    try:
        from octen.core.http_client import HTTPClient
        from octen.core.async_http_client import AsyncHTTPClient

        # 验证同步客户端有新方法
        http_client = HTTPClient(
            base_url="https://api.octen.ai",
            api_key="test-key"
        )
        assert hasattr(http_client, '_extract_error_message_from_data'), \
            "同步客户端缺少 _extract_error_message_from_data 方法"
        assert not hasattr(http_client, '_extract_error_message') or \
               hasattr(http_client, '_extract_error_message_from_data'), \
            "同步客户端应该使用新的方法名"

        # 验证异步客户端有新方法
        async_http_client = AsyncHTTPClient(
            base_url="https://api.octen.ai",
            api_key="test-key"
        )
        assert hasattr(async_http_client, '_extract_error_message_from_data'), \
            "异步客户端缺少 _extract_error_message_from_data 方法"

        http_client.close()
        print("✅ JSON 解析优化验证成功")
        return True
    except Exception as e:
        print(f"❌ JSON 解析优化测试失败: {e}")
        traceback.print_exc()
        return False

def main():
    """运行所有测试"""
    print("=" * 60)
    print("Octen Python SDK - 修复验证")
    print("=" * 60)

    tests = [
        test_imports,
        test_client_creation,
        test_thread_local_client,
        test_async_client,
        test_json_parsing_optimization,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ 测试异常: {e}")
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 60)
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print("=" * 60)

    return failed == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
