#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""检查 JS 代码语法"""

import re

with open('jd_crawler/spiders/detail_spider_v2.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 找到 evaluate 的 JS 代码
pattern = r"all_data = self\.page\.evaluate\(r'''(.+?)'''\)"
match = re.search(pattern, content, re.DOTALL)

if match:
    js_code = match.group(1)
    print('JS代码长度:', len(js_code))
    
    # 检查括号平衡
    opens = js_code.count('{')
    closes = js_code.count('}')
    print(f'开括号 {{ : {opens}')
    print(f'闭括号 }} : {closes}')
    
    # 找 try/catch
    try_count = len(re.findall(r'\btry\s*\{', js_code))
    catch_count = len(re.findall(r'\}\s*catch', js_code))
    print(f'try 数量: {try_count}')
    print(f'catch 数量: {catch_count}')
    
    # 查找有问题的位置
    lines = js_code.split('\n')
    for i, line in enumerate(lines):
        if 'catch' in line:
            print(f'\n第 {i+1} 行包含 catch:')
            # 打印上下文
            start = max(0, i-3)
            end = min(len(lines), i+3)
            for j in range(start, end):
                marker = '>>>' if j == i else '   '
                print(f'{marker} {j+1}: {lines[j]}')
else:
    print('未找到 JS 代码块')
