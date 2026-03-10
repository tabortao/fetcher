# -*- coding: utf-8 -*-
"""
微信公众号文章爬取工具
支持下载文章内容和图片到本地 Markdown 文件
"""

__version__ = '1.0.0'
__author__ = 'WorkBuddy'

from .fetcher import ArticleFetcher

__all__ = ['ArticleFetcher']
