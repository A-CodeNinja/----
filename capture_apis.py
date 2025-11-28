#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
API 抓取工具 - 自动分析京东商品页面的所有 API 请求

使用方法：
1. 确保 Edge 已通过 --remote-debugging-port=9222 启动
2. 运行此脚本
3. 脚本会自动访问商品页并捕获所有 API 请求
"""

import os
import sys
import json
import time
from datetime import datetime

from playwright.sync_api import sync_playwright


def capture_apis():
    """捕获商品页面的所有 API 请求"""
    
    print("="*70)
    print("🔍 京东 API 请求捕获工具")
    print("="*70)
    
    test_sku = '10107410320752'  # 测试 SKU
    
    # 存储捕获的请求
    captured_requests = []
    captured_responses = []
    
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp('http://localhost:9222')
        context = browser.contexts[0]
        page = context.new_page()  # 创建新页面
        
        # 监听请求
        def on_request(request):
            url = request.url
            if 'api.m.jd.com' in url or 'api.jd.com' in url:
                # 解析 functionId
                import urllib.parse
                parsed = urllib.parse.urlparse(url)
                params = urllib.parse.parse_qs(parsed.query)
                
                function_id = params.get('functionId', ['unknown'])[0]
                
                captured_requests.append({
                    'url': url[:200],
                    'method': request.method,
                    'functionId': function_id,
                    'full_url': url
                })
        
        # 监听响应
        def on_response(response):
            url = response.url
            if 'api.m.jd.com' in url or 'api.jd.com' in url:
                try:
                    # 尝试获取响应内容
                    body = response.text()
                    
                    # 解析 functionId
                    import urllib.parse
                    parsed = urllib.parse.urlparse(url)
                    params = urllib.parse.parse_qs(parsed.query)
                    function_id = params.get('functionId', ['unknown'])[0]
                    
                    # 尝试解析 JSON
                    try:
                        data = json.loads(body)
                        # 检查是否包含有用数据
                        body_str = json.dumps(data, ensure_ascii=False)
                        
                        # 查找关键字
                        keywords = {
                            'brand': '品牌' in body_str or 'brand' in body_str.lower(),
                            'spec': '规格' in body_str or 'param' in body_str.lower() or 'spec' in body_str.lower(),
                            'shop': '店铺' in body_str or 'shop' in body_str.lower() or 'vender' in body_str.lower(),
                            'price': '价格' in body_str or 'price' in body_str.lower(),
                        }
                        
                        captured_responses.append({
                            'functionId': function_id,
                            'url': url[:150],
                            'status': response.status,
                            'size': len(body),
                            'keywords': keywords,
                            'sample': body[:500] if len(body) < 2000 else body[:500] + '...(truncated)',
                            'full_body': body
                        })
                    except:
                        pass
                except:
                    pass
        
        page.on('request', on_request)
        page.on('response', on_response)
        
        print(f"\n📦 访问商品页: https://item.jd.com/{test_sku}.html")
        print("   正在捕获 API 请求...")
        
        # 访问商品页
        page.goto(f'https://item.jd.com/{test_sku}.html', wait_until='domcontentloaded')
        
        # 等待页面加载和 API 调用完成
        time.sleep(5)
        
        # 滚动页面触发更多请求
        print("   滚动页面加载更多内容...")
        for i in range(5):
            page.evaluate(f'window.scrollTo(0, {i * 500})')
            time.sleep(0.5)
        
        # 点击规格参数标签（如果存在）
        try:
            page.click('text=规格参数', timeout=2000)
            time.sleep(1)
        except:
            pass
        
        try:
            page.click('text=商品介绍', timeout=2000)
            time.sleep(1)
        except:
            pass
        
        time.sleep(3)
        
        page.close()
        
        # 输出结果
        print("\n" + "="*70)
        print(f"📊 捕获结果: {len(captured_requests)} 个请求, {len(captured_responses)} 个响应")
        print("="*70)
        
        # 按 functionId 分组显示
        print("\n【所有 API functionId 列表】")
        function_ids = set(r['functionId'] for r in captured_requests)
        for fid in sorted(function_ids):
            print(f"  - {fid}")
        
        # 显示可能有用的响应
        print("\n" + "="*70)
        print("【可能包含有用数据的响应】")
        print("="*70)
        
        useful_responses = []
        for resp in captured_responses:
            if any(resp['keywords'].values()):
                useful_responses.append(resp)
        
        for resp in useful_responses:
            keywords_str = ', '.join(k for k, v in resp['keywords'].items() if v)
            print(f"\n🔹 functionId: {resp['functionId']}")
            print(f"   关键字: {keywords_str}")
            print(f"   大小: {resp['size']} 字节")
            print(f"   URL: {resp['url']}")
            print(f"   响应预览:")
            print(f"   {resp['sample'][:300]}")
        
        # 保存完整结果
        output_dir = 'output'
        os.makedirs(output_dir, exist_ok=True)
        
        result_file = os.path.join(output_dir, f'api_capture_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
        
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump({
                'sku': test_sku,
                'requests': captured_requests,
                'responses': captured_responses
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 完整结果已保存: {result_file}")
        print("\n" + "="*70)
        print("📋 下一步操作:")
        print("   1. 查看上面的 API 列表，找到包含规格参数/品牌的 API")
        print("   2. 打开保存的 JSON 文件查看完整响应内容")
        print("   3. 或者把 JSON 文件发给我，我帮你分析")
        print("="*70)


if __name__ == '__main__':
    capture_apis()
