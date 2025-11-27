"""
京东爬虫 - Middlewares 模块
"""

from jd_crawler.middlewares.proxy import (
    ProxyManager,
    StaticProxyManager,
    get_proxy_manager,
    init_proxy_manager
)

from jd_crawler.middlewares.cookies import (
    CookieManager,
    get_cookie_manager,
    init_cookie_manager
)

__all__ = [
    'ProxyManager',
    'StaticProxyManager',
    'get_proxy_manager',
    'init_proxy_manager',
    'CookieManager',
    'get_cookie_manager',
    'init_cookie_manager'
]
