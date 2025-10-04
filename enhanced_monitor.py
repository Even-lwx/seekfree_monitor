"""
逐飞科技增强版监测系统
新增功能：
1. 深度爬取官网所有子文档（不限于关键词）
2. 提取并监测百度网盘链接
3. 监测 Gitee projects 页面
4. 记录具体更新内容差异
5. 多种通知方式（邮件/企业微信/桌面通知）
"""

import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
from urllib.parse import urljoin, urlparse
import time
import hashlib
import re
from difflib import unified_diff
from typing import Dict, List, Set, Optional
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('monitor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class EnhancedSeekfreeMonitor:
    def __init__(self, cache_file='enhanced_cache.json', config_file='config.json'):
        self.cache_file = cache_file
        self.config_file = config_file
        self.cache = self.load_cache()
        self.config = self.load_config()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        # 百度网盘链接正则
        self.baidu_patterns = [
            r'https?://pan\.baidu\.com/s/[A-Za-z0-9_-]+',
            r'https?://pan\.baidu\.com/share/init\?surl=[A-Za-z0-9_-]+',
            r'链接[:：]\s*(https?://pan\.baidu\.com/[^\s<>"]+)',
            r'提取码[:：]\s*([A-Za-z0-9]{4})',
        ]

        # 更新通知缓冲区
        self.updates = []

    def load_cache(self) -> dict:
        """加载缓存数据"""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logging.error(f"加载缓存失败: {e}")
                return self._init_cache()
        return self._init_cache()

    def _init_cache(self) -> dict:
        """初始化缓存结构"""
        return {
            'website_pages': {},      # 网页内容
            'baidu_links': {},         # 百度网盘链接
            'gitee_repos': {},         # Gitee 仓库
            'gitee_projects': {},      # Gitee 项目页面
            'page_content': {},        # 页面完整内容（用于diff）
            'last_check': None,
            'update_history': []       # 更新历史记录
        }

    def load_config(self) -> dict:
        """加载配置文件"""
        default_config = {
            'notification': {
                'enabled': True,
                'methods': ['console'],  # console, email, wechat, desktop
                'email': {
                    'smtp_server': 'smtp.gmail.com',
                    'smtp_port': 587,
                    'sender': '',
                    'password': '',
                    'recipient': ''
                },
                'wechat': {
                    'webhook_url': ''  # 企业微信机器人webhook
                },
                'desktop': {
                    'enabled': True
                }
            },
            'crawl': {
                'max_depth': 3,           # 最大爬取深度
                'delay': 0.5,              # 请求间隔（秒）
                'max_pages': 100,          # 最大页面数
                'exclude_patterns': [      # 排除的URL模式
                    r'/search',
                    r'/login',
                    r'/register'
                ]
            },
            'gitee': {
                'access_token': '',        # Gitee API token
                'organizations': ['seekfree']
            }
        }

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                    # 合并配置
                    self._merge_config(default_config, user_config)
                    return default_config
            except Exception as e:
                logging.warning(f"加载配置失败，使用默认配置: {e}")

        # 保存默认配置
        self.save_config(default_config)
        return default_config

    def _merge_config(self, base: dict, update: dict):
        """递归合并配置"""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    def save_config(self, config: dict = None):
        """保存配置文件"""
        config = config or self.config
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def save_cache(self):
        """保存缓存数据"""
        self.cache['last_check'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)
            logging.info(f"缓存已保存: {self.cache_file}")
        except Exception as e:
            logging.error(f"保存缓存失败: {e}")

    def get_page_content(self, url: str) -> Optional[tuple]:
        """
        获取页面内容
        返回: (html_content, text_content, soup)
        """
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 移除script和style标签
            for tag in soup(['script', 'style', 'meta', 'link']):
                tag.decompose()

            text_content = soup.get_text(separator='\n', strip=True)

            return response.text, text_content, soup

        except Exception as e:
            logging.error(f"获取页面失败 {url}: {e}")
            return None, None, None

    def extract_baidu_links(self, text: str) -> List[Dict[str, str]]:
        """提取百度网盘链接和提取码"""
        links = []

        # 提取链接
        for pattern in self.baidu_patterns[:3]:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                link = match.group(0) if match.group(0).startswith('http') else match.group(1)
                links.append({'url': link, 'code': None})

        # 提取提取码
        code_pattern = self.baidu_patterns[3]
        codes = re.findall(code_pattern, text)

        # 尝试匹配链接和提取码（假设提取码在链接附近）
        if codes and links:
            for i, link_info in enumerate(links):
                if i < len(codes):
                    link_info['code'] = codes[i]

        # 去重
        unique_links = []
        seen = set()
        for link_info in links:
            key = link_info['url']
            if key not in seen:
                seen.add(key)
                unique_links.append(link_info)

        return unique_links

    def crawl_website(self, start_url: str, max_depth: int = None) -> Set[str]:
        """
        深度爬取网站，获取所有页面URL
        """
        max_depth = max_depth or self.config['crawl']['max_depth']
        max_pages = self.config['crawl']['max_pages']
        delay = self.config['crawl']['delay']
        exclude_patterns = self.config['crawl']['exclude_patterns']

        visited = set()
        to_visit = [(start_url, 0)]  # (url, depth)
        all_urls = set()

        base_domain = urlparse(start_url).netloc

        while to_visit and len(all_urls) < max_pages:
            url, depth = to_visit.pop(0)

            if url in visited or depth > max_depth:
                continue

            # 检查排除模式
            if any(re.search(pattern, url) for pattern in exclude_patterns):
                continue

            visited.add(url)
            all_urls.add(url)

            logging.info(f"爬取 [深度 {depth}]: {url}")

            html, text, soup = self.get_page_content(url)
            if not soup:
                continue

            time.sleep(delay)

            # 查找所有链接
            if depth < max_depth:
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    full_url = urljoin(url, href)

                    # 只爬取同域名链接
                    if urlparse(full_url).netloc == base_domain:
                        # 移除fragment和query（可选）
                        clean_url = full_url.split('#')[0]

                        if clean_url not in visited:
                            to_visit.append((clean_url, depth + 1))

        logging.info(f"爬取完成，共发现 {len(all_urls)} 个页面")
        return all_urls

    def check_page_updates(self, url: str) -> Optional[Dict]:
        """
        检查单个页面更新
        返回更新信息字典
        """
        html, text, soup = self.get_page_content(url)
        if not html:
            return None

        # 计算内容哈希
        content_hash = hashlib.md5(html.encode('utf-8')).hexdigest()

        # 提取百度网盘链接
        baidu_links = self.extract_baidu_links(html)

        # 获取旧数据
        old_data = self.cache['website_pages'].get(url, {})
        old_hash = old_data.get('hash')
        old_baidu = set(self.cache['baidu_links'].get(url, {}).keys())
        old_content = self.cache['page_content'].get(url, '')

        # 检测变化
        is_updated = False
        update_info = {
            'url': url,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'changes': []
        }

        # 内容更新
        if old_hash and content_hash != old_hash:
            is_updated = True
            update_info['changes'].append('页面内容已更新')

            # 生成diff
            if old_content:
                diff = self._generate_diff(old_content, text)
                if diff:
                    update_info['diff'] = diff[:2000]  # 限制diff长度

        # 百度网盘链接更新
        new_baidu = {link['url'] for link in baidu_links}
        added_links = new_baidu - old_baidu
        removed_links = old_baidu - new_baidu

        if added_links:
            is_updated = True
            update_info['changes'].append(f'新增 {len(added_links)} 个百度网盘链接')
            update_info['new_baidu_links'] = [
                link for link in baidu_links if link['url'] in added_links
            ]

        if removed_links:
            is_updated = True
            update_info['changes'].append(f'移除 {len(removed_links)} 个百度网盘链接')

        # 更新缓存
        self.cache['website_pages'][url] = {
            'hash': content_hash,
            'title': soup.title.string if soup.title else 'No title',
            'last_check': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'baidu_link_count': len(baidu_links)
        }

        self.cache['baidu_links'][url] = {
            link['url']: link['code'] for link in baidu_links
        }

        self.cache['page_content'][url] = text

        if is_updated:
            update_info['is_new'] = not old_hash
            return update_info

        return None

    def _generate_diff(self, old_text: str, new_text: str, context_lines: int = 3) -> str:
        """生成文本差异"""
        old_lines = old_text.splitlines(keepends=True)
        new_lines = new_text.splitlines(keepends=True)

        diff = unified_diff(
            old_lines, new_lines,
            fromfile='旧版本', tofile='新版本',
            lineterm='',
            n=context_lines
        )

        return ''.join(diff)

    def check_gitee_projects(self, org: str = 'seekfree'):
        """检测 Gitee 项目页面"""
        projects_url = f'https://gitee.com/{org}/projects'

        logging.info(f"检测 Gitee 项目页面: {projects_url}")

        html, text, soup = self.get_page_content(projects_url)
        if not soup:
            logging.error("无法获取 Gitee 项目页面")
            return

        # 提取项目信息（这里需要根据实际页面结构调整）
        projects = []

        # 尝试通过API获取
        try:
            api_url = f'https://gitee.com/api/v5/orgs/{org}/repos'
            params = {
                'type': 'all',
                'page': 1,
                'per_page': 100
            }

            if self.config['gitee'].get('access_token'):
                params['access_token'] = self.config['gitee']['access_token']

            response = self.session.get(api_url, params=params, timeout=10)
            response.raise_for_status()
            repos = response.json()

            for repo in repos:
                repo_info = {
                    'name': repo['full_name'],
                    'url': repo['html_url'],
                    'description': repo.get('description', ''),
                    'updated_at': repo['updated_at'],
                    'pushed_at': repo.get('pushed_at', repo['updated_at']),
                    'stars': repo.get('stargazers_count', 0),
                    'forks': repo.get('forks_count', 0)
                }
                projects.append(repo_info)

                # 检测更新
                old_data = self.cache['gitee_repos'].get(repo_info['name'], {})

                if old_data:
                    if (old_data.get('updated_at') != repo_info['updated_at'] or
                        old_data.get('pushed_at') != repo_info['pushed_at']):

                        update_info = {
                            'type': 'gitee_repo',
                            'name': repo_info['name'],
                            'url': repo_info['url'],
                            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'changes': []
                        }

                        if old_data.get('pushed_at') != repo_info['pushed_at']:
                            update_info['changes'].append('代码有新提交')

                        if old_data.get('updated_at') != repo_info['updated_at']:
                            update_info['changes'].append('仓库信息已更新')

                        self.updates.append(update_info)

                self.cache['gitee_repos'][repo_info['name']] = repo_info

        except Exception as e:
            logging.error(f"检测 Gitee 仓库失败: {e}")

    def send_notifications(self):
        """发送更新通知"""
        if not self.updates:
            logging.info("没有检测到更新，无需发送通知")
            return

        methods = self.config['notification']['methods']

        if 'console' in methods:
            self._notify_console()

        if 'email' in methods:
            self._notify_email()

        if 'wechat' in methods:
            self._notify_wechat()

        if 'desktop' in methods:
            self._notify_desktop()

    def _notify_console(self):
        """控制台通知"""
        print("\n" + "="*70)
        print(f"检测到 {len(self.updates)} 个更新！")
        print("="*70)

        for i, update in enumerate(self.updates, 1):
            print(f"\n【更新 {i}】")

            if update.get('type') == 'gitee_repo':
                print(f"类型: Gitee 仓库更新")
                print(f"仓库: {update['name']}")
                print(f"链接: {update['url']}")
                print(f"变化: {', '.join(update['changes'])}")
            else:
                print(f"类型: 网页更新")
                print(f"页面: {update['url']}")
                print(f"变化: {', '.join(update['changes'])}")

                if update.get('new_baidu_links'):
                    print(f"\n新增百度网盘链接:")
                    for link in update['new_baidu_links']:
                        print(f"  - {link['url']}")
                        if link['code']:
                            print(f"    提取码: {link['code']}")

                if update.get('diff'):
                    print(f"\n内容差异预览:")
                    print("-" * 60)
                    print(update['diff'][:500])
                    if len(update['diff']) > 500:
                        print("... (差异过长，仅显示前500字符)")

        print("\n" + "="*70 + "\n")

    def _notify_email(self):
        """邮件通知"""
        email_config = self.config['notification']['email']

        if not all([email_config['sender'], email_config['password'], email_config['recipient']]):
            logging.warning("邮件配置不完整，跳过邮件通知")
            return

        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            # 构建邮件内容
            msg = MIMEMultipart()
            msg['From'] = email_config['sender']
            msg['To'] = email_config['recipient']
            msg['Subject'] = f"逐飞科技更新通知 - {datetime.now().strftime('%Y-%m-%d %H:%M')}"

            body = self._format_updates_html()
            msg.attach(MIMEText(body, 'html', 'utf-8'))

            # 发送邮件
            with smtplib.SMTP(email_config['smtp_server'], email_config['smtp_port']) as server:
                server.starttls()
                server.login(email_config['sender'], email_config['password'])
                server.send_message(msg)

            logging.info("邮件通知发送成功")

        except Exception as e:
            logging.error(f"发送邮件失败: {e}")

    def _notify_wechat(self):
        """企业微信通知"""
        webhook_url = self.config['notification']['wechat']['webhook_url']

        if not webhook_url:
            logging.warning("企业微信 webhook 未配置，跳过微信通知")
            return

        try:
            content = f"# 逐飞科技更新通知\n\n检测到 {len(self.updates)} 个更新\n\n"

            for i, update in enumerate(self.updates[:5], 1):  # 只显示前5个
                if update.get('type') == 'gitee_repo':
                    content += f"{i}. **{update['name']}**\n"
                    content += f"   {', '.join(update['changes'])}\n"
                else:
                    content += f"{i}. **网页更新**\n"
                    content += f"   {update['url']}\n"

            if len(self.updates) > 5:
                content += f"\n... 还有 {len(self.updates) - 5} 个更新"

            data = {
                "msgtype": "markdown",
                "markdown": {
                    "content": content
                }
            }

            response = self.session.post(webhook_url, json=data, timeout=10)
            response.raise_for_status()

            logging.info("企业微信通知发送成功")

        except Exception as e:
            logging.error(f"发送企业微信通知失败: {e}")

    def _notify_desktop(self):
        """桌面通知"""
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()

            title = "逐飞科技更新通知"
            message = f"检测到 {len(self.updates)} 个更新！"

            toaster.show_toast(
                title,
                message,
                duration=10,
                threaded=True
            )

            logging.info("桌面通知发送成功")

        except ImportError:
            logging.warning("win10toast 未安装，跳过桌面通知")
        except Exception as e:
            logging.error(f"发送桌面通知失败: {e}")

    def _format_updates_html(self) -> str:
        """格式化更新信息为HTML"""
        html = f"""
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .update {{ margin: 20px 0; padding: 15px; border-left: 4px solid #4CAF50; background: #f9f9f9; }}
                .baidu-link {{ color: #2196F3; text-decoration: none; }}
                .diff {{ background: #f0f0f0; padding: 10px; overflow-x: auto; font-family: monospace; font-size: 12px; }}
            </style>
        </head>
        <body>
            <h2>逐飞科技更新通知</h2>
            <p>检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>共检测到 <strong>{len(self.updates)}</strong> 个更新</p>
        """

        for i, update in enumerate(self.updates, 1):
            html += f'<div class="update">'
            html += f'<h3>更新 {i}</h3>'

            if update.get('type') == 'gitee_repo':
                html += f'<p><strong>Gitee 仓库:</strong> {update["name"]}</p>'
                html += f'<p><strong>链接:</strong> <a href="{update["url"]}">{update["url"]}</a></p>'
            else:
                html += f'<p><strong>页面:</strong> <a href="{update["url"]}">{update["url"]}</a></p>'

            html += f'<p><strong>变化:</strong> {", ".join(update["changes"])}</p>'

            if update.get('new_baidu_links'):
                html += '<p><strong>新增百度网盘链接:</strong></p><ul>'
                for link in update['new_baidu_links']:
                    html += f'<li><a href="{link["url"]}" class="baidu-link">{link["url"]}</a>'
                    if link['code']:
                        html += f' (提取码: <strong>{link["code"]}</strong>)'
                    html += '</li>'
                html += '</ul>'

            html += '</div>'

        html += '</body></html>'
        return html

    def run(self, full_crawl: bool = False):
        """
        运行监测
        full_crawl: 是否进行完整爬取（否则使用缓存的URL列表）
        """
        logging.info("="*70)
        logging.info("逐飞科技增强版监测系统")
        logging.info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logging.info("="*70)

        self.updates = []  # 重置更新列表

        # 1. 爬取官网
        base_url = 'https://www.seekfree.com.cn/'

        if full_crawl or not self.cache['website_pages']:
            logging.info("开始深度爬取官网...")
            urls = self.crawl_website(base_url)
        else:
            logging.info("使用缓存的URL列表...")
            urls = set(self.cache['website_pages'].keys())
            # 始终检查首页
            urls.add(base_url)

        # 2. 检查每个页面更新
        logging.info(f"检查 {len(urls)} 个页面的更新...")
        for i, url in enumerate(urls, 1):
            logging.info(f"进度: {i}/{len(urls)}")
            update_info = self.check_page_updates(url)
            if update_info:
                self.updates.append(update_info)

            time.sleep(self.config['crawl']['delay'])

        # 3. 检查 Gitee
        logging.info("检查 Gitee 仓库...")
        for org in self.config['gitee']['organizations']:
            self.check_gitee_projects(org)

        # 4. 保存缓存
        self.save_cache()

        # 5. 发送通知
        if self.config['notification']['enabled']:
            self.send_notifications()

        # 6. 记录更新历史
        if self.updates:
            self.cache['update_history'].append({
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'update_count': len(self.updates),
                'summary': [
                    {'url': u.get('url', u.get('name')), 'changes': u['changes']}
                    for u in self.updates
                ]
            })
            self.save_cache()

        logging.info("="*70)
        logging.info("监测完成！")
        logging.info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logging.info(f"检测到更新: {len(self.updates)} 个")
        logging.info("="*70)


if __name__ == '__main__':
    import sys

    monitor = EnhancedSeekfreeMonitor()

    # 检查命令行参数
    full_crawl = '--full' in sys.argv or '-f' in sys.argv

    if full_crawl:
        logging.info("执行完整爬取模式")

    monitor.run(full_crawl=full_crawl)
