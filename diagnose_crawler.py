#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
深度诊断脚本 - 分析爬取失败的根本原因

检查项目：
1. 登录状态
2. Cookie 有效性
3. 页面实际返回内容
4. 反爬检测
5. 数据加载方式（SSR/CSR/API）
"""

import os
import sys
import json
import time
from datetime import datetime

from playwright.sync_api import sync_playwright


def deep_diagnosis():
    """深度诊断"""
    
    print("="*70)
    print("🔍 京东爬虫深度诊断")
    print("="*70)
    
    test_sku = '10107410320752'  # 你的测试 SKU
    
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp('http://localhost:9222')
        context = browser.contexts[0]
        page = context.pages[0] if context.pages else context.new_page()
        
        print("\n" + "="*50)
        print("【1】检查登录状态")
        print("="*50)
        
        # 访问京东首页检查登录
        page.goto('https://www.jd.com', timeout=30000)
        time.sleep(2)
        
        login_info = page.evaluate('''() => {
            const result = {
                isLoggedIn: false,
                nickname: '',
                cookies: {}
            };
            
            // 检查登录状态
            const loginLink = document.querySelector('.link-login');
            const userInfo = document.querySelector('.nickname, .user-name, #loginbar .nickname');
            
            if (userInfo) {
                result.isLoggedIn = true;
                result.nickname = userInfo.textContent.trim();
            } else if (!loginLink || loginLink.textContent.includes('请登录')) {
                result.isLoggedIn = false;
            }
            
            // 获取关键 Cookie
            const cookies = document.cookie.split(';');
            cookies.forEach(c => {
                const [name, value] = c.trim().split('=');
                if (['pin', 'thor', 'unick', 'ceshi3.com'].includes(name)) {
                    result.cookies[name] = value ? value.substring(0, 20) + '...' : '';
                }
            });
            
            return result;
        }''')
        
        print(f"  登录状态: {'✅ 已登录' if login_info['isLoggedIn'] else '❌ 未登录'}")
        print(f"  用户昵称: {login_info['nickname'] or '无'}")
        print(f"  关键Cookie: {login_info['cookies']}")
        
        # 获取所有 Cookie
        all_cookies = page.context.cookies()
        key_cookies = ['pin', 'thor', 'flash', 'unick', '3AB9D23F7A4B3C9B', 'shshshfpa', 'shshshfpb']
        print("\n  详细 Cookie 检查:")
        for c in all_cookies:
            if c['name'] in key_cookies:
                print(f"    {c['name']}: {'有效' if c['value'] else '无效'} (过期: {c.get('expires', 'N/A')})")
        
        print("\n" + "="*50)
        print("【2】检查商品页面加载")
        print("="*50)
        
        url = f'https://item.jd.com/{test_sku}.html'
        print(f"  访问: {url}")
        
        # 监听网络请求
        api_calls = []
        def handle_request(request):
            url = request.url
            if any(k in url for k in ['api', 'club.jd.com', 'price', 'stock', 'comment']):
                api_calls.append({
                    'url': url[:100],
                    'method': request.method
                })
        
        page.on('request', handle_request)
        
        response = page.goto(url, timeout=30000)
        time.sleep(5)  # 等待动态内容加载
        
        print(f"  HTTP 状态: {response.status}")
        print(f"  最终 URL: {page.url}")
        
        # 检查是否被重定向到验证页
        if 'passport' in page.url or 'login' in page.url:
            print("  ⚠️ 被重定向到登录页！需要重新登录")
        elif 'verify' in page.url or 'captcha' in page.url:
            print("  ⚠️ 触发验证码！需要人工处理")
        
        print(f"\n  捕获的 API 请求 ({len(api_calls)} 个):")
        for api in api_calls[:10]:
            print(f"    - {api['method']} {api['url']}")
        
        print("\n" + "="*50)
        print("【3】检查页面内容和数据源")
        print("="*50)
        
        page_analysis = page.evaluate('''() => {
            const result = {
                // 页面配置
                hasPageConfig: !!window.pageConfig,
                pageConfig: null,
                
                // 商品信息来源
                dataSource: {
                    fromScript: false,
                    fromApi: false,
                    fromHtml: false
                },
                
                // 关键元素检查
                elements: {
                    productName: null,
                    price: null,
                    shop: null,
                    specs: null,
                    images: null
                },
                
                // 反爬检测
                antiCrawl: {
                    hasRiskControl: false,
                    hasCaptcha: false,
                    hasBlocked: false,
                    errorMessages: []
                },
                
                // 页面完整性
                pageIntegrity: {
                    hasProductInfo: false,
                    hasPrice: false,
                    hasComments: false,
                    hasSeller: false
                }
            };
            
            // 检查 pageConfig
            if (window.pageConfig) {
                result.pageConfig = {
                    product: window.pageConfig.product ? {
                        skuid: window.pageConfig.product.skuid,
                        name: window.pageConfig.product.name?.substring(0, 30),
                        brand: window.pageConfig.product.brand,
                        shopId: window.pageConfig.product.shopId,
                        venderId: window.pageConfig.product.venderId,
                        cat: window.pageConfig.product.cat
                    } : null,
                    compatible: window.pageConfig.compatible,
                    page: window.pageConfig.page
                };
                result.dataSource.fromScript = true;
            }
            
            // 检查商品名称
            const nameEl = document.querySelector('.sku-name');
            if (nameEl) {
                result.elements.productName = nameEl.textContent.trim().substring(0, 50);
                result.pageIntegrity.hasProductInfo = true;
            }
            
            // 检查价格
            const priceEl = document.querySelector('.p-price, [class*="price"]');
            if (priceEl) {
                result.elements.price = priceEl.textContent.trim().substring(0, 20);
                result.pageIntegrity.hasPrice = true;
            }
            
            // 检查店铺
            const shopEl = document.querySelector('.J-hove-wrap .name, .popShop, .seller-infor');
            if (shopEl) {
                result.elements.shop = shopEl.textContent.trim().substring(0, 30);
                result.pageIntegrity.hasSeller = true;
            }
            
            // 检查规格参数
            const specEl = document.querySelector('.Ptable, .p-parameter, #detail .p-parameter-list');
            result.elements.specs = specEl ? '存在' : '不存在';
            
            // 检查图片
            const imgEls = document.querySelectorAll('#spec-list img, .spec-items img');
            result.elements.images = imgEls.length;
            
            // 反爬检测
            const pageHtml = document.body.innerHTML;
            if (pageHtml.includes('验证码') || pageHtml.includes('captcha')) {
                result.antiCrawl.hasCaptcha = true;
            }
            if (pageHtml.includes('风控') || pageHtml.includes('risk')) {
                result.antiCrawl.hasRiskControl = true;
            }
            if (pageHtml.includes('访问受限') || pageHtml.includes('blocked')) {
                result.antiCrawl.hasBlocked = true;
            }
            
            // 检查错误信息
            const errorEls = document.querySelectorAll('.error, .warning, .notice');
            errorEls.forEach(el => {
                const text = el.textContent.trim();
                if (text.length > 5 && text.length < 100) {
                    result.antiCrawl.errorMessages.push(text);
                }
            });
            
            return result;
        }''')
        
        print(f"  pageConfig 存在: {'✅' if page_analysis['hasPageConfig'] else '❌'}")
        
        if page_analysis['pageConfig'] and page_analysis['pageConfig']['product']:
            pc = page_analysis['pageConfig']['product']
            print(f"    - SKU: {pc['skuid']}")
            print(f"    - 商品名: {pc['name']}")
            print(f"    - 品牌: {pc['brand']}")
            print(f"    - 店铺ID: {pc['shopId']}")
            print(f"    - 卖家ID: {pc['venderId']}")
            print(f"    - 分类: {pc['cat']}")
        
        print(f"\n  页面元素检查:")
        print(f"    - 商品名称: {page_analysis['elements']['productName'] or '❌ 未找到'}")
        print(f"    - 价格: {page_analysis['elements']['price'] or '❌ 未找到'}")
        print(f"    - 店铺: {page_analysis['elements']['shop'] or '❌ 未找到'}")
        print(f"    - 规格参数: {page_analysis['elements']['specs']}")
        print(f"    - 图片数量: {page_analysis['elements']['images']}")
        
        print(f"\n  反爬检测:")
        print(f"    - 验证码: {'⚠️ 检测到' if page_analysis['antiCrawl']['hasCaptcha'] else '✅ 无'}")
        print(f"    - 风控: {'⚠️ 检测到' if page_analysis['antiCrawl']['hasRiskControl'] else '✅ 无'}")
        print(f"    - 访问受限: {'⚠️ 是' if page_analysis['antiCrawl']['hasBlocked'] else '✅ 无'}")
        
        print("\n" + "="*50)
        print("【4】检查关键 API 可用性")
        print("="*50)
        
        # 测试评论 API
        comment_api_result = page.evaluate(f'''async () => {{
            return await new Promise((resolve, reject) => {{
                const script = document.createElement('script');
                const cb = 'cb_' + Date.now();
                
                window[cb] = function(data) {{
                    delete window[cb];
                    script.remove();
                    resolve({{
                        success: true,
                        hasData: !!(data && data.CommentsCount),
                        sample: data
                    }});
                }};
                
                script.src = 'https://club.jd.com/comment/productCommentSummaries.action?referenceIds={test_sku}&callback=' + cb;
                script.onerror = () => resolve({{ success: false, error: 'Script load failed' }});
                document.body.appendChild(script);
                
                setTimeout(() => resolve({{ success: false, error: 'Timeout' }}), 5000);
            }});
        }}''')
        
        print(f"  评论统计 API: {'✅ 正常' if comment_api_result.get('success') and comment_api_result.get('hasData') else '❌ 异常'}")
        if comment_api_result.get('sample') and comment_api_result['sample'].get('CommentsCount'):
            c = comment_api_result['sample']['CommentsCount'][0]
            print(f"    - 评论数: {c.get('CommentCountStr', 'N/A')}")
            print(f"    - 好评率: {c.get('GoodRateShow', 'N/A')}%")
        
        # 测试价格 API
        print("\n" + "="*50)
        print("【5】检查规格参数区域的实际 HTML 结构")
        print("="*50)
        
        spec_html = page.evaluate('''() => {
            // 查找可能包含规格参数的区域
            const specAreas = [
                document.querySelector('.Ptable'),
                document.querySelector('.p-parameter'),
                document.querySelector('#detail .p-parameter-list'),
                document.querySelector('.detail-list'),
                document.querySelector('#parameter2')
            ];
            
            for (const area of specAreas) {
                if (area) {
                    return {
                        selector: area.className || area.id,
                        html: area.innerHTML.substring(0, 1000),
                        childCount: area.children.length
                    };
                }
            }
            
            // 如果都没找到，返回 detail 区域的结构
            const detail = document.querySelector('#detail');
            if (detail) {
                return {
                    selector: '#detail',
                    structure: Array.from(detail.children).map(c => c.className || c.tagName).join(', '),
                    childCount: detail.children.length
                };
            }
            
            return { error: '未找到规格参数区域' };
        }''')
        
        print(f"  规格参数区域: {spec_html.get('selector', 'N/A')}")
        if spec_html.get('html'):
            print(f"  HTML 片段 (前500字符):\n{spec_html['html'][:500]}")
        if spec_html.get('structure'):
            print(f"  #detail 子元素: {spec_html['structure']}")
        
        print("\n" + "="*50)
        print("【6】检查店铺信息区域的实际 HTML 结构")
        print("="*50)
        
        shop_html = page.evaluate('''() => {
            const shopAreas = [
                document.querySelector('.J-hove-wrap'),
                document.querySelector('.popShop'),
                document.querySelector('.seller-infor'),
                document.querySelector('.shop-info'),
                document.querySelector('#popRightMod')
            ];
            
            for (const area of shopAreas) {
                if (area) {
                    return {
                        selector: area.className || area.id,
                        html: area.innerHTML.substring(0, 1000),
                        links: Array.from(area.querySelectorAll('a')).map(a => ({
                            text: a.textContent.trim().substring(0, 30),
                            href: a.href.substring(0, 80)
                        })).slice(0, 5)
                    };
                }
            }
            
            // 查找所有可能的店铺链接
            const mallLinks = document.querySelectorAll('a[href*="mall.jd.com"]');
            return {
                error: '未找到店铺区域',
                mallLinks: Array.from(mallLinks).map(a => ({
                    text: a.textContent.trim().substring(0, 30),
                    href: a.href.substring(0, 80)
                })).slice(0, 5)
            };
        }''')
        
        print(f"  店铺信息区域: {shop_html.get('selector', 'N/A')}")
        if shop_html.get('html'):
            print(f"  HTML 片段 (前500字符):\n{shop_html['html'][:500]}")
        if shop_html.get('links'):
            print(f"  店铺链接:")
            for link in shop_html['links']:
                print(f"    - {link['text']}: {link['href']}")
        if shop_html.get('mallLinks'):
            print(f"  发现的店铺链接:")
            for link in shop_html['mallLinks']:
                print(f"    - {link['text']}: {link['href']}")
        
        print("\n" + "="*70)
        print("📊 诊断总结")
        print("="*70)
        
        issues = []
        solutions = []
        
        if not login_info['isLoggedIn']:
            issues.append("未登录京东账号")
            solutions.append("请在 Edge 浏览器中登录京东账号")
        
        if not page_analysis['hasPageConfig']:
            issues.append("pageConfig 不存在，页面可能未正确加载")
            solutions.append("检查网络连接，确保页面完全加载")
        
        if page_analysis['antiCrawl']['hasCaptcha']:
            issues.append("触发了验证码")
            solutions.append("需要人工处理验证码，或降低请求频率")
        
        if page_analysis['antiCrawl']['hasRiskControl']:
            issues.append("触发了风控")
            solutions.append("更换 IP 或等待一段时间后重试")
        
        if not page_analysis['elements']['shop']:
            issues.append("店铺信息获取失败")
            solutions.append("页面结构可能更新，需要更新选择器")
        
        if page_analysis['elements']['specs'] == '不存在':
            issues.append("规格参数区域不存在")
            solutions.append("可能需要滚动页面加载，或该商品无规格参数")
        
        print("\n⚠️ 发现的问题:")
        if issues:
            for i, issue in enumerate(issues, 1):
                print(f"  {i}. {issue}")
        else:
            print("  无明显问题")
        
        print("\n💡 建议解决方案:")
        if solutions:
            for i, solution in enumerate(solutions, 1):
                print(f"  {i}. {solution}")
        else:
            print("  系统运行正常")
        
        print("\n" + "="*70)


if __name__ == '__main__':
    deep_diagnosis()
