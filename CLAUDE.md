# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python-based monitoring system for tracking updates to the Seekfree Technology website (https://www.seekfree.com.cn/) and their Gitee repositories (https://gitee.com/seekfree). The system uses MD5 hashing to detect content changes and maintains a JSON cache of historical states.

**Two versions available**:
- `monitor.py`: Basic monitoring with keyword-based subpage discovery (legacy)
- `enhanced_monitor.py`: Advanced monitoring with deep crawling, Baidu Netdisk link extraction, content diff tracking, and multi-channel notifications

## Development Commands

### Setup
```cmd
pip install -r requirements.txt
```

### Running the Monitor

**Basic Monitor (monitor.py)**:
```cmd
# Basic full monitoring (website + Gitee repos)
python monitor.py

# Windows batch script (includes dependency checks)
run_monitor.bat

# Custom monitoring modes
python custom_monitor.py custom    # Interactive mode selection
python custom_monitor.py specific  # Monitor specific repos only
python custom_monitor.py report    # Export monitoring report
```

**Enhanced Monitor (enhanced_monitor.py)**:
```cmd
# Quick monitoring (uses cached URL list)
python enhanced_monitor.py

# Full deep crawl (discovers all pages)
python enhanced_monitor.py --full
python enhanced_monitor.py -f
```

### Testing Individual Components
To test only website monitoring:
```python
from monitor import SeekfreeMonitor
monitor = SeekfreeMonitor()
monitor.check_website()
monitor.save_cache()
```

To test only Gitee monitoring:
```python
from monitor import SeekfreeMonitor
monitor = SeekfreeMonitor()
monitor.check_gitee_repos()
monitor.save_cache()
```

## Architecture

### Basic Monitor: SeekfreeMonitor (monitor.py)

**Cache System**: All state is persisted in `monitor_cache.json` with three main sections:
- `website`: Stores MD5 hashes and timestamps for monitored URLs
- `gitee_repos`: Tracks `updated_at` and `pushed_at` timestamps for repositories
- `last_check`: Global timestamp of last monitoring run

**Key Methods**:
- `get_page_hash(url)`: Computes MD5 hash of page content for change detection
- `check_website()`: Monitors main website and discovers/checks subpages
- `find_doc_links(soup, base_url)`: Extracts documentation-related links using keyword matching
- `check_subpages(urls)`: Iterates through subpages with rate limiting (0.5s delay)
- `check_gitee_repos(org)`: Uses Gitee API v5 to fetch and monitor all repos in organization
- `check_single_repo(repo)`: Compares `updated_at`/`pushed_at` to detect changes

**Rate Limiting**:
- 0.5 second delay between subpage checks
- 0.3 second delay between Gitee repo checks
- Max 20 subpages monitored per run (configurable in line 119)

**Change Detection Logic**:
- Website: Compares MD5 hash of current content vs cached hash
- Gitee: Compares timestamp fields (`updated_at` for repo metadata, `pushed_at` for code commits)

### Status Symbols
- `✓` - Update detected
- `○` - No changes
- `●` - First-time check

### Enhanced Monitor: EnhancedSeekfreeMonitor (enhanced_monitor.py)

**New Features**:
1. **Deep Website Crawling**: Recursively discovers all pages up to configurable depth (default 3 levels)
2. **Baidu Netdisk Extraction**: Automatically detects and tracks Baidu Pan links with extraction codes
3. **Content Diff Tracking**: Shows exactly what changed using unified diff format
4. **Multi-Channel Notifications**: Console, email (SMTP), enterprise WeChat, Windows desktop
5. **Update History**: Maintains detailed history of all detected changes
6. **Configuration File**: `config.json` for centralized settings management

**Cache Structure** (`enhanced_cache.json`):
- `website_pages`: Page metadata (hash, title, baidu link count)
- `baidu_links`: Extracted Baidu Netdisk URLs and codes per page
- `gitee_repos`: Repository information with timestamps
- `page_content`: Full text content for diff generation
- `update_history`: Historical record of all updates

**Key Methods**:
- `crawl_website(start_url, max_depth)`: BFS crawling with depth tracking
- `extract_baidu_links(text)`: Regex-based extraction of pan.baidu.com links and codes
- `check_page_updates(url)`: Comprehensive update detection with diff generation
- `_generate_diff(old, new)`: Creates unified diff between content versions
- `send_notifications()`: Dispatches to all enabled notification channels
- `_notify_email()`: SMTP email with HTML formatted updates
- `_notify_wechat()`: Enterprise WeChat webhook with markdown
- `_notify_desktop()`: Windows 10 toast notifications

**Configuration Options** (`config.json`):
- `crawl.max_depth`: Maximum crawl depth (default: 3)
- `crawl.delay`: Delay between requests in seconds (default: 0.5)
- `crawl.max_pages`: Maximum pages to crawl (default: 100)
- `crawl.exclude_patterns`: Regex patterns to exclude URLs
- `notification.methods`: Array of enabled methods (console, email, wechat, desktop)
- `notification.email.*`: SMTP configuration
- `notification.wechat.webhook_url`: WeChat Work webhook URL
- `gitee.access_token`: Gitee API token for higher rate limits

## Configuration Points

### Basic Monitor Configuration

**Modifying Monitored Subpage Count** in `monitor.py:119`:
```python
for i, url in enumerate(urls[:50], 1):  # Change from 20 to 50
```

**Customizing Document Link Detection** in `monitor.py:105`:
```python
keywords = ['doc', 'download', 'data', 'manual', 'tutorial', 'guide',
            '文档', '资料', '下载', '教程', '示例', '例程']
```

### Enhanced Monitor Configuration

**All settings in `config.json`** - edit this file to configure:

**Crawling Behavior**:
```json
{
  "crawl": {
    "max_depth": 3,        // How deep to crawl
    "delay": 0.5,          // Seconds between requests
    "max_pages": 100,      // Maximum pages to monitor
    "exclude_patterns": [  // URLs to skip
      "/search", "/login"
    ]
  }
}
```

**Email Notifications**:
```json
{
  "notification": {
    "methods": ["email"],  // Enable email notifications
    "email": {
      "smtp_server": "smtp.gmail.com",
      "smtp_port": 587,
      "sender": "your_email@gmail.com",
      "password": "your_app_password",      // Gmail: use App Password
      "recipient": "recipient@example.com"
    }
  }
}
```

**Enterprise WeChat Notifications**:
1. Create a WeChat Work bot and get webhook URL
2. Configure in `config.json`:
```json
{
  "notification": {
    "methods": ["wechat"],
    "wechat": {
      "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY"
    }
  }
}
```

**Desktop Notifications** (Windows only):
```json
{
  "notification": {
    "methods": ["desktop"],
    "desktop": {
      "enabled": true
    }
  }
}
```

**Gitee API Token**:
```json
{
  "gitee": {
    "access_token": "your_gitee_token",
    "organizations": ["seekfree"]
  }
}
```

## Windows Task Scheduler Setup

The project includes comprehensive scheduler configuration in [SCHEDULER_GUIDE.md](SCHEDULER_GUIDE.md). Key approaches:

1. **Task Scheduler (GUI)**: Use `taskschd.msc` to create scheduled tasks pointing to `run_monitor.bat`
2. **Command Line**: Use `schtasks` commands for programmatic setup
3. **Python scheduler**: Use `schedule` library for cross-platform scheduling

Recommended monitoring frequencies:
- Website content: 1-2 times per day
- Gitee repos: Every 2-4 hours during active development
- Emergency monitoring: Every 30 minutes

## File Structure

**Core Scripts**:
- `monitor.py`: Basic monitoring class (legacy, keyword-based discovery)
- `enhanced_monitor.py`: Advanced monitoring with deep crawling and notifications
- `custom_monitor.py`: Interactive mode selection and specific repo monitoring utilities
- `run_monitor.bat`: Windows batch wrapper with dependency checks

**Configuration & Data**:
- `config.json`: Enhanced monitor configuration (notifications, crawling params)
- `monitor_cache.json`: Basic monitor state persistence (auto-created)
- `enhanced_cache.json`: Enhanced monitor state persistence (auto-created)
- `monitor.log`: Enhanced monitor log file (auto-created)

**Documentation**:
- `requirements.txt`: Python dependencies
- `SCHEDULER_GUIDE.md`: Detailed Windows automation instructions
- `README.md`: User-facing documentation (Chinese)
- `CLAUDE.md`: Developer guidance (this file)

## Important Notes

- **First Run Baseline**: Initial execution establishes baseline hashes/timestamps; updates only detected on subsequent runs
- **Cache Persistence**: Deleting cache files resets monitoring state
  - Basic: `monitor_cache.json`
  - Enhanced: `enhanced_cache.json`
- **Network Requirements**: Direct access to www.seekfree.com.cn and gitee.com required (no proxy support built-in)
- **API Limits**: Gitee API has rate limits; use access token for higher limits or reduce frequency
- **Full Crawl Warning**: Use `--full` flag sparingly to avoid overwhelming the target server; typically only needed once or when discovering new sections
- **Notification Setup**: Enhanced monitor requires additional configuration in `config.json` for email/WeChat notifications to work
- **Windows Desktop Notifications**: Requires `win10toast` package (Windows only); will skip gracefully on other platforms
- **Log Rotation**: `monitor.log` grows indefinitely; implement rotation if running frequently

## Common Workflows

### Initial Setup for Enhanced Monitor
1. Install dependencies: `pip install -r requirements.txt`
2. Configure notifications in `config.json`
3. Run initial full crawl: `python enhanced_monitor.py --full`
4. Schedule regular checks: See SCHEDULER_GUIDE.md

### Debugging Update Detection
Enhanced monitor stores page content in `page_content` cache section. To manually inspect:
```python
import json
with open('enhanced_cache.json', 'r', encoding='utf-8') as f:
    cache = json.load(f)
    print(cache['page_content']['https://www.seekfree.com.cn/'])
```

### Testing Notifications
Modify a cached page hash to trigger update detection:
```python
from enhanced_monitor import EnhancedSeekfreeMonitor
monitor = EnhancedSeekfreeMonitor()
# Corrupt a hash to force update detection
if monitor.cache['website_pages']:
    url = list(monitor.cache['website_pages'].keys())[0]
    monitor.cache['website_pages'][url]['hash'] = 'fake_hash'
    monitor.save_cache()
# Next run will detect "update"
monitor.run()
```

### Extracting All Baidu Links
```python
from enhanced_monitor import EnhancedSeekfreeMonitor
monitor = EnhancedSeekfreeMonitor()
all_links = {}
for url, links in monitor.cache['baidu_links'].items():
    if links:
        all_links[url] = links
import json
print(json.dumps(all_links, indent=2, ensure_ascii=False))
```
