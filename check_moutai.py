#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检查茅台的 wareBusiness 数据
"""

import json
import time
from playwright.sync_api import sync_playwright


def check_moutai():
    """检查茅台数据"""
    
    print("=" * 60)
    print("检查茅台 wareBusiness 数据")
    print("=" * 60)
    
    try:
        p = sync_playwright().start()
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        context = browser.contexts[0]
        page = context.new_page()
        
        print("✅ 浏览器连接成功")
    except Exception as e:
        print(f"❌ 连接浏览器失败: {e}")
        return
    
    captured_data = {}
    
    def handle_response(response):
        url = response.url
        if 'pc_detailpage_wareBusiness' in url or 'wareBusiness' in url:
            try:
                captured_data['wareBusiness'] = response.json()
            except:
                pass
    
    page.on('response', handle_response)
    
    sku = '100012043978'  # 茅台
    url = f'https://item.jd.com/{sku}.html'
    
    print(f"\n访问: {url}")
    page.goto(url, wait_until='networkidle', timeout=60000)
    time.sleep(3)
    
    if 'wareBusiness' in captured_data:
        data = captured_data['wareBusiness']
        
        print("\n" + "=" * 60)
        print("完整 wareBusiness 数据结构")
        print("=" * 60)
        
        # 打印顶层 keys
        print(f"\n顶层 keys: {list(data.keys())}")
        
        # 检查是否有自营标识
        print("\n--- 检查自营相关字段 ---")
        
        # isSelf
        if 'isSelf' in data:
            print(f"isSelf: {data['isSelf']}")
        
        # wareInfo
        if 'wareInfo' in data:
            ware_info = data['wareInfo']
            print(f"\nwareInfo keys: {list(ware_info.keys()) if isinstance(ware_info, dict) else ware_info}")
            if isinstance(ware_info, dict):
                for key in ['isSelf', 'venderId', 'shopId', 'owner']:
                    if key in ware_info:
                        print(f"  {key}: {ware_info[key]}")
        
        # shopInfo
        if 'shopInfo' in data:
            print(f"\nshopInfo: {data['shopInfo']}")
        
        # productAttributeVO
        if 'productAttributeVO' in data:
            attrs = data['productAttributeVO'].get('attributes', [])
            print(f"\n规格参数 ({len(attrs)} 项):")
            for attr in attrs:
                print(f"  • {attr.get('labelName')}: {attr.get('labelValue')}")
        
        # 保存完整数据
        with open('output/moutai_ware_business.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("\n已保存完整数据到 output/moutai_ware_business.json")
    else:
        print("未拦截到数据")
    
    page.close()
    browser.close()
    p.stop()


if __name__ == '__main__':
    check_moutai()
