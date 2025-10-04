"""
逐飞科技资源智能下载器
功能：
1. 下载网页并实现完整离线浏览（包括图片、CSS、JS等所有资源）
2. 智能下载所有链接的文件资源（PDF、ZIP、视频、图片等）
3. 下载 Gitee 仓库的所有内容（代码、releases、wiki等）
4. 支持百度网盘自动下载（通过BaiduPCS-Py或aria2）
5. 生成完整的资源清单和下载报告
"""

import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
from urllib.parse import urljoin, urlparse, unquote
import time
import hashlib
import re
import logging
from pathlib import Path
from typing import Dict, List, Set, Optional
import mimetypes

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('downloader.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class SeekfreeDownloader:
    def __init__(self, download_dir='seekfree_downloads', config_file='download_config.json'):
        self.download_dir = Path(download_dir)
        self.config_file = config_file
        self.config = self.load_config()

        # 创建下载目录结构
        self.web_dir = self.download_dir / 'website'
        self.repo_dir = self.download_dir / 'gitee_repos'
        self.files_dir = self.download_dir / 'files'
        self.baidu_dir = self.download_dir / 'baidu_links'

        for dir_path in [self.web_dir, self.repo_dir, self.files_dir, self.baidu_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        # 下载统计
        self.stats = {
            'pages_downloaded': 0,
            'files_downloaded': 0,
            'images_downloaded': 0,
            'videos_downloaded': 0,
            'repos_cloned': 0,
            'releases_downloaded': 0,
            'baidu_links_collected': 0,
            'baidu_files_downloaded': 0,
            'errors': []
        }

        # 已下载文件跟踪（避免重复）
        self.downloaded_files = set()
        self.downloaded_pages = set()

        # 百度网盘链接收集
        self.baidu_links = []

        # 百度网盘下载目录
        self.baidu_files_dir = self.download_dir / 'baidu_files'
        self.baidu_files_dir.mkdir(parents=True, exist_ok=True)

    def load_config(self) -> dict:
        """加载配置"""
        default_config = {
            'download': {
                'pages': True,              # 下载网页
                'files': True,              # 下载文件附件
                'repos': True,              # 克隆仓库
                'max_depth': 3,             # 爬取深度
                'delay': 1.0,               # 下载间隔（秒）
                'max_pages': 200,           # 最大页面数
                'max_file_size_mb': 500,    # 单个文件最大大小（MB）
                'file_types': [             # 要下载的文件类型
                    '.pdf', '.zip', '.rar', '.7z',
                    '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
                    '.hex', '.bin', '.elf', '.a', '.lib',
                    '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.ico',
                    '.mp4', '.avi', '.mp3', '.flv', '.mkv', '.mov',
                    '.c', '.h', '.cpp', '.hpp', '.py', '.java', '.js',
                    '.css', '.html', '.xml', '.json', '.txt', '.md'
                ],
                'download_images': True,     # 下载网页中的图片
                'download_videos': True,     # 下载网页中的视频
                'download_css_js': True,     # 下载CSS和JS实现离线浏览
                'baidu_auto_download': False, # 是否尝试自动下载百度网盘（需要工具）
                'exclude_patterns': [
                    '/search', '/login', '/register',
                    '/cart', '/checkout'
                ]
            },
            'gitee': {
                'access_token': '',
                'organizations': ['seekfree'],
                'clone_method': 'https',  # https 或 ssh
                'download_releases': True,  # 下载release附件
                'download_wiki': False      # 下载wiki（如果有）
            },
            'baidu': {
                'method': 'BaiduPCS',  # BaiduPCS 或 aria2
                'baidupcs_path': '',    # BaiduPCS-Py路径
                'aria2_rpc': 'http://localhost:6800/jsonrpc',
                'download_dir': ''      # 百度网盘下载目录
            }
        }

        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                    self._merge_config(default_config, user_config)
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
        """保存配置"""
        config = config or self.config
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def sanitize_filename(self, name: str) -> str:
        """清理文件名，移除非法字符"""
        # Windows非法字符
        illegal_chars = r'<>:"/\|?*'
        for char in illegal_chars:
            name = name.replace(char, '_')

        # 移除前后空格和点
        name = name.strip('. ')

        # 限制长度
        if len(name) > 200:
            name = name[:200]

        return name

    def url_to_filepath(self, url: str) -> Path:
        """将URL转换为本地文件路径"""
        parsed = urlparse(url)

        # 获取路径
        path = unquote(parsed.path)
        if not path or path == '/':
            path = '/index.html'
        elif not os.path.splitext(path)[1]:
            path = path.rstrip('/') + '/index.html'

        # 构建本地路径
        local_path = self.web_dir / parsed.netloc / path.lstrip('/')

        # 确保目录存在
        local_path.parent.mkdir(parents=True, exist_ok=True)

        return local_path

    def download_file(self, url: str, save_path: Path = None, file_type: str = 'file') -> bool:
        """
        下载文件
        file_type: 'page' 或 'file'
        """
        try:
            # 检查是否已下载
            url_hash = hashlib.md5(url.encode()).hexdigest()
            if url_hash in self.downloaded_files:
                logging.info(f"跳过已下载: {url}")
                return True

            logging.info(f"下载 {file_type}: {url}")

            # 流式下载
            response = self.session.get(url, stream=True, timeout=30)
            response.raise_for_status()

            # 检查文件大小
            content_length = response.headers.get('Content-Length')
            if content_length:
                size_mb = int(content_length) / (1024 * 1024)
                max_size = self.config['download']['max_file_size_mb']
                if size_mb > max_size:
                    logging.warning(f"文件过大 ({size_mb:.1f}MB > {max_size}MB)，跳过: {url}")
                    return False

            # 确定保存路径
            if not save_path:
                if file_type == 'page':
                    save_path = self.url_to_filepath(url)
                else:
                    # 从URL或Content-Disposition获取文件名
                    filename = self._get_filename_from_response(response, url)
                    save_path = self.files_dir / filename

            # 确保目录存在
            save_path.parent.mkdir(parents=True, exist_ok=True)

            # 下载文件
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            file_size = save_path.stat().st_size / 1024  # KB
            logging.info(f"下载完成: {save_path.name} ({file_size:.1f}KB)")

            self.downloaded_files.add(url_hash)

            if file_type == 'page':
                self.stats['pages_downloaded'] += 1
            else:
                self.stats['files_downloaded'] += 1

            return True

        except Exception as e:
            error_msg = f"下载失败 {url}: {e}"
            logging.error(error_msg)
            self.stats['errors'].append(error_msg)
            return False

    def _get_filename_from_response(self, response, url: str) -> str:
        """从响应头或URL获取文件名"""
        # 尝试从 Content-Disposition 获取
        content_disp = response.headers.get('Content-Disposition', '')
        if content_disp:
            filename_match = re.findall(r'filename[^;=\n]*=(([\'"]).*?\2|[^;\n]*)', content_disp)
            if filename_match:
                filename = filename_match[0][0].strip('\'"')
                return self.sanitize_filename(filename)

        # 从URL获取
        parsed = urlparse(url)
        filename = os.path.basename(unquote(parsed.path))

        if not filename or '.' not in filename:
            # 生成文件名
            ext = mimetypes.guess_extension(response.headers.get('Content-Type', '').split(';')[0])
            filename = f"download_{hashlib.md5(url.encode()).hexdigest()[:8]}{ext or ''}"

        return self.sanitize_filename(filename)

    def extract_page_resources(self, soup: BeautifulSoup, base_url: str, page_path: Path) -> Dict[str, List[str]]:
        """
        提取页面中的所有资源
        返回: {
            'files': [...],      # 可下载文件
            'images': [...],     # 图片
            'videos': [...],     # 视频
            'css': [...],        # CSS
            'js': [...]          # JavaScript
        }
        """
        resources = {
            'files': [],
            'images': [],
            'videos': [],
            'css': [],
            'js': []
        }

        file_types = self.config['download']['file_types']
        download_images = self.config['download']['download_images']
        download_videos = self.config['download']['download_videos']
        download_css_js = self.config['download']['download_css_js']

        # 提取图片
        if download_images:
            for tag in soup.find_all(['img', 'source']):
                src = tag.get('src') or tag.get('data-src') or tag.get('srcset', '').split(',')[0].strip().split()[0]
                if src:
                    full_url = urljoin(base_url, src)
                    resources['images'].append(full_url)

        # 提取视频
        if download_videos:
            for tag in soup.find_all(['video', 'source']):
                src = tag.get('src') or tag.get('data-src')
                if src:
                    full_url = urljoin(base_url, src)
                    resources['videos'].append(full_url)

        # 提取CSS
        if download_css_js:
            for tag in soup.find_all('link', rel='stylesheet'):
                href = tag.get('href')
                if href:
                    full_url = urljoin(base_url, href)
                    resources['css'].append(full_url)

        # 提取JavaScript
        if download_css_js:
            for tag in soup.find_all('script', src=True):
                src = tag.get('src')
                if src:
                    full_url = urljoin(base_url, src)
                    resources['js'].append(full_url)

        # 提取可下载文件
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            full_url = urljoin(base_url, href)
            parsed = urlparse(full_url)
            path_lower = parsed.path.lower()

            if any(path_lower.endswith(ext) for ext in file_types):
                resources['files'].append(full_url)

        return resources

    def download_page_resources(self, resources: Dict[str, List[str]], page_dir: Path, base_url: str):
        """下载页面的所有资源"""
        # 创建资源子目录
        images_dir = page_dir / 'images'
        videos_dir = page_dir / 'videos'
        css_dir = page_dir / 'css'
        js_dir = page_dir / 'js'

        for dir_path in [images_dir, videos_dir, css_dir, js_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        # 下载图片
        for img_url in resources.get('images', []):
            try:
                filename = self.sanitize_filename(os.path.basename(urlparse(img_url).path))
                if not filename:
                    filename = f"image_{hashlib.md5(img_url.encode()).hexdigest()[:8]}.jpg"
                save_path = images_dir / filename

                if self.download_file(img_url, save_path, 'image'):
                    self.stats['images_downloaded'] += 1
            except Exception as e:
                logging.warning(f"下载图片失败 {img_url}: {e}")

        # 下载视频
        for vid_url in resources.get('videos', []):
            try:
                filename = self.sanitize_filename(os.path.basename(urlparse(vid_url).path))
                if not filename:
                    filename = f"video_{hashlib.md5(vid_url.encode()).hexdigest()[:8]}.mp4"
                save_path = videos_dir / filename

                if self.download_file(vid_url, save_path, 'video'):
                    self.stats['videos_downloaded'] += 1
            except Exception as e:
                logging.warning(f"下载视频失败 {vid_url}: {e}")

        # 下载CSS
        for css_url in resources.get('css', []):
            try:
                filename = self.sanitize_filename(os.path.basename(urlparse(css_url).path))
                if not filename or not filename.endswith('.css'):
                    filename = f"style_{hashlib.md5(css_url.encode()).hexdigest()[:8]}.css"
                save_path = css_dir / filename
                self.download_file(css_url, save_path, 'css')
            except Exception as e:
                logging.warning(f"下载CSS失败 {css_url}: {e}")

        # 下载JavaScript
        for js_url in resources.get('js', []):
            try:
                filename = self.sanitize_filename(os.path.basename(urlparse(js_url).path))
                if not filename or not filename.endswith('.js'):
                    filename = f"script_{hashlib.md5(js_url.encode()).hexdigest()[:8]}.js"
                save_path = js_dir / filename
                self.download_file(js_url, save_path, 'js')
            except Exception as e:
                logging.warning(f"下载JS失败 {js_url}: {e}")

    def extract_baidu_links(self, text: str, source_url: str) -> List[Dict]:
        """提取百度网盘链接"""
        baidu_patterns = [
            r'https?://pan\.baidu\.com/s/[A-Za-z0-9_-]+',
            r'https?://pan\.baidu\.com/share/init\?surl=[A-Za-z0-9_-]+',
        ]

        links = []
        for pattern in baidu_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                link_url = match.group(0)

                # 尝试查找附近的提取码
                code = None
                # 在链接后100个字符内查找提取码
                start_pos = match.end()
                nearby_text = text[start_pos:start_pos + 100]
                code_match = re.search(r'提取码[:：]\s*([A-Za-z0-9]{4})', nearby_text)
                if code_match:
                    code = code_match.group(1)

                links.append({
                    'url': link_url,
                    'code': code,
                    'source': source_url,
                    'found_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })

        return links

    def crawl_and_download_website(self, start_url: str = 'https://www.seekfree.com.cn/'):
        """爬取并下载网站"""
        if not self.config['download']['pages']:
            logging.info("网页下载已禁用")
            return

        logging.info(f"开始爬取网站: {start_url}")

        max_depth = self.config['download']['max_depth']
        max_pages = self.config['download']['max_pages']
        delay = self.config['download']['delay']
        exclude_patterns = self.config['download']['exclude_patterns']

        visited = set()
        to_visit = [(start_url, 0)]
        base_domain = urlparse(start_url).netloc

        while to_visit and len(visited) < max_pages:
            url, depth = to_visit.pop(0)

            if url in visited or depth > max_depth:
                continue

            # 检查排除模式
            if any(re.search(pattern, url) for pattern in exclude_patterns):
                continue

            visited.add(url)

            logging.info(f"处理页面 [{depth}/{max_depth}] ({len(visited)}/{max_pages}): {url}")

            try:
                # 下载页面
                response = self.session.get(url, timeout=15)
                response.raise_for_status()
                response.encoding = response.apparent_encoding or 'utf-8'

                # 保存页面
                save_path = self.url_to_filepath(url)
                with open(save_path, 'w', encoding='utf-8', errors='ignore') as f:
                    f.write(response.text)

                self.stats['pages_downloaded'] += 1
                logging.info(f"保存页面: {save_path}")

                # 解析页面
                soup = BeautifulSoup(response.text, 'html.parser')

                # 提取百度网盘链接
                baidu_links = self.extract_baidu_links(response.text, url)
                if baidu_links:
                    self.baidu_links.extend(baidu_links)
                    self.stats['baidu_links_collected'] += len(baidu_links)
                    logging.info(f"发现 {len(baidu_links)} 个百度网盘链接")

                # 提取并下载页面资源
                page_dir = save_path.parent
                resources = self.extract_page_resources(soup, url, save_path)

                # 下载页面资源（图片、视频、CSS、JS）
                self.download_page_resources(resources, page_dir, url)

                # 下载文件链接
                if self.config['download']['files']:
                    for file_url in resources.get('files', []):
                        self.download_file(file_url, file_type='file')
                        time.sleep(delay * 0.3)  # 文件下载间隔短一些

                # 查找下一层链接
                if depth < max_depth:
                    for link in soup.find_all('a', href=True):
                        href = link['href']
                        full_url = urljoin(url, href)

                        # 只爬取同域名
                        if urlparse(full_url).netloc == base_domain:
                            clean_url = full_url.split('#')[0]
                            if clean_url not in visited:
                                to_visit.append((clean_url, depth + 1))

                time.sleep(delay)

            except Exception as e:
                error_msg = f"处理页面失败 {url}: {e}"
                logging.error(error_msg)
                self.stats['errors'].append(error_msg)

        logging.info(f"网站爬取完成，共下载 {self.stats['pages_downloaded']} 个页面")

    def clone_gitee_repos(self):
        """克隆所有 Gitee 仓库"""
        if not self.config['download']['repos']:
            logging.info("仓库克隆已禁用")
            return

        logging.info("开始克隆 Gitee 仓库...")

        # 方法1: 直接克隆配置中的仓库URL列表
        repo_urls = self.config['gitee'].get('repo_urls', [])
        if repo_urls:
            total = len(repo_urls)
            logging.info(f"从配置中找到 {total} 个仓库URL")
            for index, repo_url in enumerate(repo_urls, 1):
                logging.info(f"进度: [{index}/{total}] 克隆仓库...")
                self.clone_repo_from_url(repo_url)

        # 方法2: 尝试通过API获取组织仓库（如果配置了）
        for org in self.config['gitee'].get('organizations', []):
            try:
                # 获取仓库列表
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

                logging.info(f"通过API找到 {len(repos)} 个仓库")

                for repo in repos:
                    self.clone_single_repo(repo)

            except Exception as e:
                error_msg = f"获取仓库列表失败 {org}: {e}"
                logging.error(error_msg)
                self.stats['errors'].append(error_msg)

    def clone_repo_from_url(self, repo_url: str):
        """直接从URL克隆仓库"""
        try:
            # 解析仓库名
            repo_url = repo_url.strip()

            # 处理 SSH 格式: git@gitee.com:seekfree/seekfree_libraries.git
            if repo_url.startswith('git@'):
                # SSH 格式: git@gitee.com:user/repo.git
                # 提取 user/repo 部分
                if ':' in repo_url:
                    path_part = repo_url.split(':', 1)[1]  # seekfree/seekfree_libraries.git
                    if path_part.endswith('.git'):
                        path_part = path_part[:-4]
                    repo_name = path_part  # seekfree/seekfree_libraries
                else:
                    repo_name = repo_url.split('/')[-1]
            # 处理 HTTPS 格式: https://gitee.com/seekfree/seekfree_libraries.git
            else:
                if repo_url.endswith('.git'):
                    repo_url_clean = repo_url[:-4]
                else:
                    repo_url_clean = repo_url

                # 提取仓库路径
                parts = urlparse(repo_url_clean).path.strip('/').split('/')
                if len(parts) >= 2:
                    repo_name = '/'.join(parts[-2:])  # 组织/仓库名
                else:
                    repo_name = parts[-1]

            local_path = self.repo_dir / repo_name

            # 检查是否已存在
            if local_path.exists():
                logging.info(f"仓库已存在，执行 pull: {repo_name}")
                try:
                    import subprocess

                    result = subprocess.run(
                        ['git', '-C', str(local_path), 'pull'],
                        capture_output=True,
                        text=True,
                        timeout=300
                    )
                    if result.returncode == 0:
                        logging.info(f"更新成功: {repo_name}")
                    else:
                        logging.error(f"更新失败: {result.stderr}")
                except Exception as e:
                    logging.error(f"执行 git pull 失败: {e}")
            else:
                logging.info(f"克隆仓库: {repo_name} <- {repo_url}")

                # 重试机制：最多尝试3次
                max_retries = 3
                success = False

                for attempt in range(1, max_retries + 1):
                    try:
                        import subprocess

                        # 创建父目录
                        local_path.parent.mkdir(parents=True, exist_ok=True)

                        if attempt > 1:
                            logging.info(f"重试 {attempt}/{max_retries}: {repo_name}")

                        # 使用 --depth 1 进行浅克隆（更快，占用空间少）
                        result = subprocess.run(
                            ['git', 'clone', '--depth', '1', repo_url, str(local_path)],
                            capture_output=True,
                            text=True,
                            timeout=600  # 10分钟超时
                        )

                        if result.returncode == 0:
                            self.stats['repos_cloned'] += 1
                            logging.info(f"✓ 克隆成功: {repo_name}")
                            success = True
                            break
                        else:
                            if attempt < max_retries:
                                logging.warning(f"克隆失败，准备重试: {repo_name}")
                                time.sleep(2)  # 等待2秒后重试
                            else:
                                error_msg = f"克隆失败 {repo_name} (重试{max_retries}次): {result.stderr[:200]}"
                                logging.error(error_msg)
                                self.stats['errors'].append(error_msg)

                    except subprocess.TimeoutExpired:
                        if attempt < max_retries:
                            logging.warning(f"克隆超时，准备重试: {repo_name}")
                            time.sleep(2)
                        else:
                            error_msg = f"克隆超时 {repo_name} (重试{max_retries}次): 超过10分钟"
                            logging.error(error_msg)
                            self.stats['errors'].append(error_msg)
                    except Exception as e:
                        if attempt < max_retries:
                            logging.warning(f"克隆出错，准备重试: {repo_name} - {e}")
                            time.sleep(2)
                        else:
                            error_msg = f"克隆失败 {repo_name} (重试{max_retries}次): {e}"
                            logging.error(error_msg)
                            self.stats['errors'].append(error_msg)

        except Exception as e:
            error_msg = f"处理仓库URL失败 {repo_url}: {e}"
            logging.error(error_msg)
            self.stats['errors'].append(error_msg)

    def clone_single_repo(self, repo: dict):
        """克隆单个仓库并下载releases"""
        repo_name = repo['full_name']

        # 确定克隆URL
        if self.config['gitee']['clone_method'] == 'ssh':
            clone_url = repo['ssh_url']
        else:
            clone_url = repo['clone_url']

        # 本地路径
        local_path = self.repo_dir / repo_name

        # 检查是否已存在
        if local_path.exists():
            logging.info(f"仓库已存在，执行 pull: {repo_name}")
            try:
                import subprocess

                result = subprocess.run(
                    ['git', '-C', str(local_path), 'pull'],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode == 0:
                    logging.info(f"更新成功: {repo_name}")
                else:
                    logging.error(f"更新失败: {result.stderr}")
            except Exception as e:
                logging.error(f"执行 git pull 失败: {e}")
        else:
            logging.info(f"克隆仓库: {repo_name}")
            try:
                import subprocess

                # 创建父目录
                local_path.parent.mkdir(parents=True, exist_ok=True)

                result = subprocess.run(
                    ['git', 'clone', clone_url, str(local_path)],
                    capture_output=True,
                    text=True,
                    timeout=600  # 10分钟超时
                )

                if result.returncode == 0:
                    self.stats['repos_cloned'] += 1
                    logging.info(f"克隆成功: {repo_name}")
                else:
                    error_msg = f"克隆失败 {repo_name}: {result.stderr}"
                    logging.error(error_msg)
                    self.stats['errors'].append(error_msg)

            except Exception as e:
                error_msg = f"克隆失败 {repo_name}: {e}"
                logging.error(error_msg)
                self.stats['errors'].append(error_msg)

        # 下载 releases
        if self.config['gitee']['download_releases']:
            self.download_repo_releases(repo, local_path)

    def download_repo_releases(self, repo: dict, local_path: Path):
        """下载仓库的所有releases附件"""
        try:
            # 使用API获取releases
            owner, repo_name = repo['full_name'].split('/')
            api_url = f"https://gitee.com/api/v5/repos/{owner}/{repo_name}/releases"

            params = {}
            if self.config['gitee'].get('access_token'):
                params['access_token'] = self.config['gitee']['access_token']

            response = self.session.get(api_url, params=params, timeout=10)

            if response.status_code == 404:
                # 没有releases
                return

            response.raise_for_status()
            releases = response.json()

            if not releases:
                return

            logging.info(f"发现 {len(releases)} 个 releases")

            # 创建releases目录
            releases_dir = local_path / 'releases'
            releases_dir.mkdir(parents=True, exist_ok=True)

            for release in releases:
                release_name = release.get('tag_name', release.get('name', 'unknown'))
                release_dir = releases_dir / self.sanitize_filename(release_name)
                release_dir.mkdir(parents=True, exist_ok=True)

                # 下载附件
                assets = release.get('assets', [])
                for asset in assets:
                    asset_url = asset.get('browser_download_url')
                    asset_name = asset.get('name')

                    if asset_url and asset_name:
                        save_path = release_dir / self.sanitize_filename(asset_name)
                        logging.info(f"下载 release 附件: {asset_name}")

                        if self.download_file(asset_url, save_path, 'release'):
                            self.stats['releases_downloaded'] += 1

        except Exception as e:
            logging.warning(f"下载 releases 失败 {repo['full_name']}: {e}")

    def save_baidu_links(self):
        """保存百度网盘链接清单"""
        if not self.baidu_links:
            logging.info("没有收集到百度网盘链接")
            return

        # 去重
        unique_links = {}
        for link in self.baidu_links:
            url = link['url']
            if url not in unique_links:
                unique_links[url] = link

        # 保存为JSON
        json_path = self.baidu_dir / 'baidu_links.json'
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(list(unique_links.values()), f, ensure_ascii=False, indent=2)

        # 保存为易读的文本
        txt_path = self.baidu_dir / 'baidu_links.txt'
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"逐飞科技百度网盘链接汇总\n")
            f.write(f"收集时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总计: {len(unique_links)} 个链接\n")
            f.write("="*70 + "\n\n")

            for i, link in enumerate(unique_links.values(), 1):
                f.write(f"{i}. {link['url']}\n")
                if link['code']:
                    f.write(f"   提取码: {link['code']}\n")
                f.write(f"   来源: {link['source']}\n")
                f.write(f"   发现时间: {link['found_at']}\n")
                f.write("\n")

        logging.info(f"百度网盘链接已保存: {txt_path}")
        logging.info(f"共收集 {len(unique_links)} 个唯一链接")

        # 尝试自动下载（如果启用）
        if self.config['download']['baidu_auto_download']:
            self.download_baidu_files(list(unique_links.values()))

    def download_baidu_files(self, links: List[Dict]):
        """使用第三方工具自动下载百度网盘文件"""
        method = self.config['baidu']['method']

        if method == 'BaiduPCS':
            self._download_via_baidupcs(links)
        elif method == 'aria2':
            self._download_via_aria2(links)
        else:
            logging.warning(f"不支持的百度网盘下载方法: {method}")

    def _download_via_baidupcs(self, links: List[Dict]):
        """使用 BaiduPCS-Py 下载"""
        try:
            import subprocess

            # 检查是否安装了 BaiduPCS-Py
            try:
                result = subprocess.run(['BaiduPCS-Py', '--version'], capture_output=True, timeout=5)
                if result.returncode != 0:
                    raise FileNotFoundError
            except:
                logging.error("未找到 BaiduPCS-Py，请先安装：pip install BaiduPCS-Py")
                logging.info("安装后需要登录：BaiduPCS-Py login")
                return

            logging.info(f"开始使用 BaiduPCS-Py 下载 {len(links)} 个百度网盘资源...")

            for i, link in enumerate(links, 1):
                url = link['url']
                code = link['code']

                logging.info(f"[{i}/{len(links)}] 处理: {url}")

                try:
                    # 保存链接（BaiduPCS-Py save命令）
                    cmd = ['BaiduPCS-Py', 'save', url]
                    if code:
                        # 注意：BaiduPCS-Py 可能不直接支持提取码，需要手动处理
                        logging.warning(f"提取码: {code}（可能需要手动输入）")

                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

                    if result.returncode == 0:
                        logging.info(f"保存成功: {url}")

                        # 下载到本地
                        download_cmd = ['BaiduPCS-Py', 'download', '--outdir', str(self.baidu_files_dir)]
                        result2 = subprocess.run(download_cmd, capture_output=True, text=True, timeout=600)

                        if result2.returncode == 0:
                            self.stats['baidu_files_downloaded'] += 1
                            logging.info("下载成功")
                        else:
                            logging.error(f"下载失败: {result2.stderr}")
                    else:
                        logging.error(f"保存失败: {result.stderr}")

                except Exception as e:
                    logging.error(f"处理百度网盘链接失败: {e}")

                time.sleep(2)  # 避免请求过快

        except Exception as e:
            logging.error(f"BaiduPCS-Py 下载失败: {e}")

    def _download_via_aria2(self, links: List[Dict]):
        """使用 aria2 RPC 下载（需要先获取直链）"""
        try:
            rpc_url = self.config['baidu']['aria2_rpc']

            logging.warning("aria2 方法需要先获取百度网盘直链，这通常需要第三方API")
            logging.info("推荐使用 BaiduPCS-Py 方法")

            # 这里可以集成第三方百度网盘解析API
            # 例如：PanDownload API（已失效）、其他解析服务等

        except Exception as e:
            logging.error(f"aria2 下载失败: {e}")

    def generate_report(self):
        """生成下载报告"""
        report_path = self.download_dir / 'download_report.txt'

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("="*70 + "\n")
            f.write("逐飞科技资源下载报告\n")
            f.write("="*70 + "\n\n")

            f.write(f"下载时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            f.write("下载统计:\n")
            f.write(f"  - 网页数量: {self.stats['pages_downloaded']}\n")
            f.write(f"  - 附件文件: {self.stats['files_downloaded']}\n")
            f.write(f"  - 图片资源: {self.stats['images_downloaded']}\n")
            f.write(f"  - 视频资源: {self.stats['videos_downloaded']}\n")
            f.write(f"  - Git仓库: {self.stats['repos_cloned']}\n")
            f.write(f"  - Releases附件: {self.stats['releases_downloaded']}\n")
            f.write(f"  - 百度网盘链接: {self.stats['baidu_links_collected']}\n")
            f.write(f"  - 百度网盘文件: {self.stats['baidu_files_downloaded']}\n")
            f.write(f"  - 错误数量: {len(self.stats['errors'])}\n\n")

            f.write("下载目录结构:\n")
            f.write(f"  - 网页文件: {self.web_dir}\n")
            f.write(f"  - 附件文件: {self.files_dir}\n")
            f.write(f"  - Git仓库: {self.repo_dir}\n")
            f.write(f"  - 百度网盘: {self.baidu_dir}\n\n")

            if self.stats['errors']:
                f.write("错误列表:\n")
                for i, error in enumerate(self.stats['errors'], 1):
                    f.write(f"  {i}. {error}\n")
                f.write("\n")

            # 目录大小统计
            f.write("存储空间统计:\n")
            for dir_name, dir_path in [
                ('网页', self.web_dir),
                ('文件', self.files_dir),
                ('仓库', self.repo_dir)
            ]:
                size = self._get_dir_size(dir_path)
                f.write(f"  - {dir_name}: {size:.2f} MB\n")

            total_size = self._get_dir_size(self.download_dir)
            f.write(f"  - 总计: {total_size:.2f} MB\n\n")

            f.write("="*70 + "\n")
            f.write("下载完成！\n")
            f.write("="*70 + "\n")

        logging.info(f"下载报告已保存: {report_path}")

        # 同时打印到控制台
        with open(report_path, 'r', encoding='utf-8') as f:
            print(f.read())

    def _get_dir_size(self, path: Path) -> float:
        """获取目录大小（MB）"""
        total = 0
        try:
            for entry in path.rglob('*'):
                if entry.is_file():
                    total += entry.stat().st_size
        except Exception as e:
            logging.warning(f"计算目录大小失败 {path}: {e}")
        return total / (1024 * 1024)  # 转换为MB

    def run(self):
        """执行完整下载流程"""
        print("\n" + "="*70)
        print("逐飞科技资源自动下载器")
        print("="*70)
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"下载目录: {self.download_dir.absolute()}")
        print("="*70 + "\n")

        try:
            # 1. 爬取并下载网站
            if self.config['download']['pages'] or self.config['download']['files']:
                self.crawl_and_download_website()

            # 2. 克隆 Gitee 仓库
            if self.config['download']['repos']:
                self.clone_gitee_repos()

            # 3. 保存百度网盘链接
            self.save_baidu_links()

            # 4. 生成报告
            self.generate_report()

            print("\n✓ 所有下载任务完成！")
            print(f"\n百度网盘链接清单: {self.baidu_dir / 'baidu_links.txt'}")
            print("请手动使用百度网盘客户端下载这些资源。\n")

        except KeyboardInterrupt:
            print("\n\n用户中断下载")
            self.generate_report()
        except Exception as e:
            logging.error(f"下载过程出错: {e}")
            self.generate_report()


if __name__ == '__main__':
    import sys

    # 检查 git 是否安装
    try:
        import subprocess
        result = subprocess.run(['git', '--version'], capture_output=True, timeout=5)
        if result.returncode != 0:
            print("警告: 未检测到 git，仓库克隆功能将无法使用")
            print("请安装 git: https://git-scm.com/downloads\n")
    except:
        print("警告: 未检测到 git，仓库克隆功能将无法使用\n")

    downloader = SeekfreeDownloader()
    downloader.run()
