#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检查失败 SKU 的原因
"""

import time
from playwright.sync_api import sync_playwright


def check_failed_sku():
    """检查失败的 SKU"""
    
    sku = '100033793726'
    url = f'https://item.jd.com/{sku}.html'
    
    print(f"检查 SKU: {sku}")
    print(f"URL: {url}")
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
    
    print(f"\n访问页面...")
    page.goto(url, wait_until='domcontentloaded', timeout=60000)
    time.sleep(3)
    
    # 检查页面状态
    print("\n" + "=" * 60)
    print("页面状态检查")
    print("=" * 60)
    
    result = page.evaluate('''() => {
        const checks = {};
        
        // 1. 检查标题
        checks.title = document.title;
        
        // 2. 检查 URL
        checks.currentUrl = window.location.href;
        
        // 3. 检查是否有错误提示
        const errorTexts = ['商品已下架', '该商品已下架', '抱歉', '页面不存在', '404', '无法访问'];
        checks.errorMessages = [];
        for (const text of errorTexts) {
            if (document.body.innerText.includes(text)) {
                checks.errorMessages.push(text);
            }
        }
        
        // 4. 检查 pageConfig
        if (typeof pageConfig !== 'undefined') {
            checks.hasPageConfig = true;
            if (pageConfig.product) {
                checks.productSku = pageConfig.product.skuid;
                checks.productName = pageConfig.product.name;
            }
        } else {
            checks.hasPageConfig = false;
        }
        
        // 5. 检查价格元素
        checks.hasPriceElement = !!document.querySelector('.p-price, .price, [class*="price"]');
        
        // 6. 检查商品名称元素
        checks.hasNameElement = !!document.querySelector('.sku-name, .itemInfo-wrap .name, h1');
        
        // 7. 获取页面主要内容（前500字符）
        const mainContent = document.body.innerText.substring(0, 500);
        checks.mainContent = mainContent;
        
        return checks;
    }''')
    
    print(f"\n标题: {result.get('title')}")
    print(f"当前URL: {result.get('currentUrl')}")
    print(f"有 pageConfig: {result.get('hasPageConfig')}")
    print(f"商品SKU: {result.get('productSku')}")
    print(f"商品名称: {result.get('productName')}")
    print(f"有价格元素: {result.get('hasPriceElement')}")
    print(f"有名称元素: {result.get('hasNameElement')}")
    
    if result.get('errorMessages'):
        print(f"\n⚠️ 发现错误提示: {result.get('errorMessages')}")
    
    print(f"\n页面内容预览:\n{result.get('mainContent')}")
    
    # 截图
    page.screenshot(path=f'output/failed_sku_{sku}.png')
    print(f"\n截图已保存: output/failed_sku_{sku}.png")
    
    page.close()
    browser.close()
    p.stop()


if __name__ == '__main__':
    check_failed_sku()
