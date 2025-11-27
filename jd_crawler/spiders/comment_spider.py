#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
京东评论爬虫 - 获取商品评论数据

功能：
- 爬取商品评论列表（支持分页）
- 评论分类：好评、中评、差评、晒图、追评
- 评论内容分析：关键词提取、情感分析
- 用户信息：昵称、等级、VIP状态
- 互动数据：点赞数、回复数
"""

import os
import sys
import json
import time
import random
import re
from typing import Dict, List, Optional, Any
from datetime import datetime
from collections import Counter

# 添加项目根目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from jd_crawler.models.product import Comment, CommentSummary


class CommentSpider:
    """
    商品评论爬虫
    需要传入已连接的 Playwright page 对象
    """
    
    def __init__(self, page):
        """
        初始化爬虫
        
        Args:
            page: Playwright page 对象（已登录的浏览器页面）
        """
        self.page = page
    
    def crawl_comments(
        self, 
        sku: str, 
        max_pages: int = 10,
        comment_type: str = 'all',
        sort_by: str = 'time'
    ) -> List[Comment]:
        """
        爬取商品评论
        
        Args:
            sku: 商品SKU
            max_pages: 最大爬取页数
            comment_type: 评论类型 all/good/medium/bad/image/video/after
            sort_by: 排序方式 time/recommend
            
        Returns:
            Comment 列表
        """
        comments = []
        
        # 先访问商品页获取productId
        product_url = f'https://item.jd.com/{sku}.html'
        
        try:
            self.page.goto(product_url, timeout=30000)
            time.sleep(2)
            
            # 获取productId（有时与sku不同）
            product_id = self.page.evaluate('''() => {
                if (window.pageConfig && window.pageConfig.product) {
                    return window.pageConfig.product.skuid || '';
                }
                return '';
            }''') or sku
            
            # 使用评论API
            for page_num in range(1, max_pages + 1):
                page_comments = self._fetch_comments_page(product_id, page_num, comment_type, sort_by)
                
                if not page_comments:
                    break
                
                for c in page_comments:
                    c.sku = sku
                    comments.append(c)
                
                print(f"  第 {page_num} 页: {len(page_comments)} 条评论")
                
                # 随机延迟
                time.sleep(random.uniform(1, 2))
            
        except Exception as e:
            print(f"  评论爬取失败: {e}")
        
        return comments
    
    def _fetch_comments_page(
        self, 
        product_id: str, 
        page: int,
        comment_type: str,
        sort_by: str
    ) -> List[Comment]:
        """获取单页评论"""
        
        # 评论类型映射
        score_map = {
            'all': 0,
            'good': 3,      # 好评
            'medium': 2,    # 中评
            'bad': 1,       # 差评
        }
        score = score_map.get(comment_type, 0)
        
        # 特殊过滤
        only_img = 1 if comment_type == 'image' else 0
        only_video = 1 if comment_type == 'video' else 0
        
        # 排序
        sort_type = 5 if sort_by == 'recommend' else 6  # 5推荐 6时间
        
        # 构建评论API URL
        api_url = f'''https://club.jd.com/comment/productPageComments.action?productId={product_id}&score={score}&sortType={sort_type}&page={page-1}&pageSize=10&isShadowSku=0&fold=1'''
        
        if only_img:
            api_url += '&onlyImage=1'
        if only_video:
            api_url += '&onlyVideo=1'
        
        try:
            # 通过页面执行fetch请求
            response = self.page.evaluate(f'''async () => {{
                try {{
                    const resp = await fetch("{api_url}");
                    const text = await resp.text();
                    return text;
                }} catch(e) {{
                    return null;
                }}
            }}''')
            
            if not response:
                return []
            
            # 解析JSON
            data = json.loads(response)
            comments_data = data.get('comments', [])
            
            comments = []
            for c in comments_data:
                comment = Comment(
                    comment_id=str(c.get('id', '')),
                    user_name=c.get('nickname', '匿名用户'),
                    user_level=c.get('userLevelName', ''),
                    user_vip=c.get('plusAvailable', 0) == 1,
                    content=c.get('content', ''),
                    score=c.get('score', 5),
                    creation_time=c.get('creationTime', ''),
                    product_color=c.get('productColor', ''),
                    product_size=c.get('productSize', ''),
                    useful_count=c.get('usefulVoteCount', 0),
                    reply_count=c.get('replyCount', 0),
                    is_top=c.get('topped', 0) == 1,
                )
                
                # 图片
                images = c.get('images', [])
                if images:
                    comment.images = [
                        img.get('imgUrl', '') for img in images if img.get('imgUrl')
                    ]
                
                # 视频
                video_list = c.get('videos', [])
                if video_list:
                    comment.video_url = video_list[0].get('videoUrl', '')
                
                # 追评
                after_data = c.get('afterUserComment', {})
                if after_data:
                    comment.has_after = True
                    comment.after_content = after_data.get('content', '')
                    comment.after_time = after_data.get('created', '')
                    comment.after_days = after_data.get('days', 0)
                
                comments.append(comment)
            
            return comments
            
        except Exception as e:
            print(f"    获取评论页失败: {e}")
            return []
    
    def get_comment_summary(self, sku: str) -> CommentSummary:
        """
        获取评论统计摘要（不需要遍历所有评论）
        
        Args:
            sku: 商品SKU
            
        Returns:
            CommentSummary 对象
        """
        summary = CommentSummary()
        
        try:
            # 访问评论统计API
            api_url = f'https://club.jd.com/comment/productCommentSummaries.action?referenceIds={sku}'
            
            response = self.page.evaluate(f'''async () => {{
                try {{
                    const resp = await fetch("{api_url}");
                    return await resp.json();
                }} catch(e) {{
                    return null;
                }}
            }}''')
            
            if response and 'CommentsCount' in response:
                counts = response['CommentsCount'][0] if response['CommentsCount'] else {}
                
                summary.total_count = counts.get('CommentCount', 0)
                summary.good_rate = counts.get('GoodRate', 0) * 100 if counts.get('GoodRate', 0) <= 1 else counts.get('GoodRate', 0)
                
        except Exception as e:
            print(f"  获取评论摘要失败: {e}")
        
        return summary
    
    def analyze_comments(self, comments: List[Comment]) -> Dict[str, Any]:
        """
        分析评论内容，提取关键信息
        
        Args:
            comments: 评论列表
            
        Returns:
            分析结果字典
        """
        if not comments:
            return {}
        
        result = {
            'total_count': len(comments),
            'score_distribution': {1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            'avg_score': 0,
            'with_image_count': 0,
            'with_video_count': 0,
            'with_after_count': 0,
            'vip_count': 0,
            'top_useful_comments': [],
            'word_frequency': {},
            'positive_keywords': [],
            'negative_keywords': [],
            'buyer_concerns': []
        }
        
        all_words = []
        total_score = 0
        
        for c in comments:
            # 评分分布
            score = max(1, min(5, c.score))
            result['score_distribution'][score] += 1
            total_score += score
            
            # 统计
            if c.images:
                result['with_image_count'] += 1
            if c.video_url:
                result['with_video_count'] += 1
            if c.has_after:
                result['with_after_count'] += 1
            if c.user_vip:
                result['vip_count'] += 1
            
            # 收集有用的评论
            if c.useful_count > 10:
                result['top_useful_comments'].append({
                    'content': c.content[:200],
                    'score': c.score,
                    'useful': c.useful_count
                })
            
            # 分词（简单版本）
            content = c.content
            if content:
                # 简单分词：提取2-6字的中文词组
                words = re.findall(r'[\u4e00-\u9fa5]{2,6}', content)
                all_words.extend(words)
        
        # 平均评分
        result['avg_score'] = round(total_score / len(comments), 2)
        
        # 词频统计
        word_counts = Counter(all_words)
        result['word_frequency'] = dict(word_counts.most_common(50))
        
        # 情感关键词分类
        positive_words = ['好用', '满意', '推荐', '好评', '喜欢', '值得', '正品', '质量好', 
                          '很棒', '不错', '划算', '真香', '物美价廉', '性价比', '给力']
        negative_words = ['差', '坏', '假', '破', '烂', '失望', '后悔', '问题', '退货',
                          '不值', '垃圾', '骗', '慢', '差评', '不推荐', '质量差']
        
        for word, count in word_counts.most_common(100):
            for pw in positive_words:
                if pw in word:
                    if word not in result['positive_keywords']:
                        result['positive_keywords'].append(word)
                    break
            for nw in negative_words:
                if nw in word:
                    if word not in result['negative_keywords']:
                        result['negative_keywords'].append(word)
                    break
        
        # 买家关注点（高频词）
        concern_words = ['质量', '颜色', '大小', '尺寸', '物流', '速度', '包装', '客服',
                         '外观', '手感', '效果', '价格', '做工', '材质', '售后']
        for word, count in word_counts.most_common(100):
            for cw in concern_words:
                if cw in word and word not in result['buyer_concerns']:
                    result['buyer_concerns'].append(word)
                    break
        
        # 限制返回数量
        result['positive_keywords'] = result['positive_keywords'][:10]
        result['negative_keywords'] = result['negative_keywords'][:10]
        result['buyer_concerns'] = result['buyer_concerns'][:10]
        result['top_useful_comments'] = sorted(
            result['top_useful_comments'], 
            key=lambda x: x['useful'], 
            reverse=True
        )[:5]
        
        return result
    
    def crawl_and_analyze(
        self, 
        sku: str, 
        max_pages: int = 5
    ) -> Dict[str, Any]:
        """
        爬取评论并进行分析
        
        Args:
            sku: 商品SKU
            max_pages: 最大页数
            
        Returns:
            包含评论列表和分析结果的字典
        """
        print(f"\n爬取评论: SKU {sku}")
        
        # 获取摘要
        summary = self.get_comment_summary(sku)
        print(f"  总评论数: {summary.total_count}, 好评率: {summary.good_rate}%")
        
        # 爬取评论
        comments = self.crawl_comments(sku, max_pages=max_pages)
        print(f"  已爬取: {len(comments)} 条评论")
        
        # 分析
        analysis = self.analyze_comments(comments)
        
        return {
            'sku': sku,
            'summary': {
                'total_count': summary.total_count,
                'good_rate': summary.good_rate
            },
            'comments': [c.to_dict() for c in comments],
            'analysis': analysis
        }


# ============================================================
# 用于测试
# ============================================================

if __name__ == '__main__':
    print("评论爬虫模块")
    print("请通过 jd_spider_pro.py 使用此模块")
