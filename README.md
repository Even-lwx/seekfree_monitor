# 逐飞科技资源监控与下载系统

[![Python Version](https://img.shields.io/badge/python-3.7%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)](https://www.microsoft.com/windows)

一个功能强大的自动化工具，用于监控和下载逐飞科技（Seekfree Technology）的所有技术资源，包括官网内容、Gitee仓库和百度网盘链接。

## 功能特性

### 🔍 智能监控
- **官网监控**: 深度爬取 www.seekfree.com.cn，自动发现并跟踪所有页面更新
- **Gitee仓库监控**: 实时监控逐飞科技所有69个开源仓库的更新
- **百度网盘链接提取**: 自动提取页面中的百度网盘分享链接和提取码
- **内容差异对比**: 精确显示页面内容的变化（unified diff格式）
- **更新历史**: 完整记录所有检测到的更新历史

### 📥 批量下载
- **网页下载**: 下载官网所有页面，包括HTML、CSS、JS、图片、视频
- **Git仓库克隆**:
  - 支持SSH和HTTPS两种方式
  - 自动克隆所有69个逐飞科技Gitee仓库
  - 浅克隆模式（`--depth 1`）节省60-70%空间和时间
  - 智能重试机制（最多3次）处理网络波动
  - 实时进度显示
- **文件类型过滤**: 可配置下载特定类型文件（PDF、ZIP、源码等）
- **爬取深度控制**: 可配置爬取深度和页面数量限制

### 🔔 多渠道通知
- **控制台输出**: 实时显示监控结果
- **邮件通知**: SMTP邮件推送（支持HTML格式）
- **企业微信**: Webhook机器人推送（Markdown格式）
- **Windows桌面通知**: Toast弹窗提醒

### 🖥️ 图形界面
- **PyQt5现代化界面**: 友好的图形化操作界面
- **多标签页设计**: 监控、下载、配置分离
- **实时日志显示**: 所有操作日志实时展示
- **进度条**: 可视化下载和监控进度
- **配置管理**: 图形化配置所有参数

## 快速开始

### 方式一：直接运行（推荐）

1. 下载最新版本的 `逐飞资源管理器.exe`（43 MB）
2. 确保 `config.json` 和 `download_config.json` 在同一目录
3. 双击运行 `逐飞资源管理器.exe`

**首次运行前配置**:
- **Git克隆**: 如需克隆Git仓库，请确保已安装Git并配置SSH密钥
- **邮件通知**: 编辑 `config.json` 配置SMTP信息
- **企业微信**: 编辑 `config.json` 配置Webhook URL

### 方式二：从源码运行

```cmd
# 1. 克隆仓库
git clone https://github.com/yourusername/seekfree_monitor.git
cd seekfree_monitor

# 2. 安装依赖
pip install -r requirements.txt

# 3. 运行GUI程序
python seekfree_gui.py

# 或运行命令行版本
python enhanced_monitor.py          # 快速监控
python enhanced_monitor.py --full   # 完整爬取
```

## 使用说明

### GUI界面操作

#### 监控功能
1. 切换到 **"监控"** 标签页
2. 勾选需要监控的内容：
   - ✅ 监控官网更新
   - ✅ 监控Gitee仓库
   - ✅ 提取百度网盘链接
3. 选择监控模式：
   - **快速监控**: 仅检查已知页面（推荐日常使用）
   - **完整爬取**: 深度爬取发现新页面（首次运行或发现新内容时使用）
4. 点击 **"开始监控"** 按钮

#### 下载功能
1. 切换到 **"下载"** 标签页
2. 配置下载选项：
   - **网页内容**: 勾选需要下载的资源类型
   - **Git仓库**: 选择克隆方式（SSH/HTTPS）
   - **文件过滤**: 选择需要下载的文件类型
3. 设置爬取参数：
   - 最大深度（默认3层）
   - 延迟时间（默认1秒，避免过载服务器）
   - 最大页面数（默认200页）
4. 点击 **"开始下载"** 按钮

#### 配置管理
1. 切换到 **"配置"** 标签页
2. 配置通知方式：
   - 邮件通知（SMTP服务器、账号、密码）
   - 企业微信（Webhook URL）
   - 桌面通知（Windows）
3. 配置Gitee访问：
   - Access Token（可选，用于提高API限额）
4. 点击 **"保存配置"** 应用更改

### 命令行操作

```cmd
# 基础监控（使用缓存的页面列表）
python enhanced_monitor.py

# 完整爬取（重新发现所有页面）
python enhanced_monitor.py --full

# 仅监控特定仓库
python custom_monitor.py specific

# 导出监控报告
python custom_monitor.py report
```

## 配置文件说明

### config.json - 监控配置

```json
{
  "crawl": {
    "max_depth": 3,              // 爬取最大深度
    "delay": 0.5,                // 请求间隔（秒）
    "max_pages": 100,            // 最大页面数
    "exclude_patterns": [...]    // 排除的URL模式
  },
  "notification": {
    "methods": ["console", "email"],  // 启用的通知方式
    "email": {
      "smtp_server": "smtp.gmail.com",
      "smtp_port": 587,
      "sender": "your_email@gmail.com",
      "password": "your_app_password",
      "recipient": "recipient@example.com"
    },
    "wechat": {
      "webhook_url": "https://qyapi.weixin.qq.com/..."
    }
  },
  "gitee": {
    "access_token": "",          // Gitee API Token（可选）
    "organizations": ["seekfree"]
  }
}
```

### download_config.json - 下载配置

```json
{
  "download": {
    "pages": true,               // 下载网页
    "files": true,               // 下载文件
    "repos": true,               // 克隆Git仓库
    "max_depth": 3,              // 爬取深度
    "file_types": [...],         // 下载的文件类型
    "baidu_auto_download": false // 自动下载百度网盘（需配置）
  },
  "gitee": {
    "clone_method": "ssh",       // 克隆方式: ssh/https
    "repo_urls": [...]           // 仓库URL列表（69个）
  }
}
```

## 性能对比

| 特性 | 普通克隆 | 浅克隆（--depth 1） |
|------|---------|-------------------|
| 下载速度 | 基准 | **3-5倍更快** |
| 磁盘占用 | 10-15 GB | **3-5 GB（节省60-70%）** |
| 网络流量 | 高 | **低** |
| 历史记录 | 完整 | 仅最新提交 |

## 项目结构

```
seekfree_monitor/
├── seekfree_gui.py              # GUI主程序
├── enhanced_monitor.py          # 增强监控器（命令行）
├── auto_downloader.py           # 下载引擎
├── custom_monitor.py            # 自定义监控工具
├── config.json                  # 监控配置文件
├── download_config.json         # 下载配置文件
├── requirements.txt             # Python依赖
├── CLAUDE.md                    # 开发者文档
├── SCHEDULER_GUIDE.md           # Windows定时任务指南
├── .gitignore                   # Git忽略规则
└── dist/                        # 打包目录
    ├── 逐飞资源管理器.exe        # 可执行程序
    ├── config.json              # 配置文件
    ├── download_config.json     # 下载配置
    └── 使用说明.txt              # 用户手册
```

## 从源码构建EXE

```cmd
# 安装PyInstaller
pip install pyinstaller

# 打包为单文件EXE
pyinstaller --onefile --windowed --name "逐飞资源管理器" ^
    --add-data "config.json;." ^
    --add-data "download_config.json;." ^
    seekfree_gui.py

# 生成的EXE位于 dist/ 目录
```

## 常见问题

### Q: Git克隆时提示"Permission denied"？
**A**: 需要配置SSH密钥到Gitee账户：
1. 生成SSH密钥: `ssh-keygen -t rsa -C "your_email@example.com"`
2. 复制公钥: `cat ~/.ssh/id_rsa.pub`
3. 添加到Gitee: 设置 → SSH公钥 → 添加

### Q: 为什么有些仓库下载失败？
**A**: 可能的原因：
- 网络不稳定 → 程序会自动重试3次
- SSH未配置 → 切换到HTTPS模式
- 磁盘空间不足 → 使用浅克隆模式

### Q: 如何减少下载时间和空间？
**A**:
- 使用浅克隆（`--depth 1`）：节省60-70%空间和时间
- 减少爬取深度（`max_depth: 2`）
- 限制文件类型（仅下载需要的格式）

### Q: 监控频率如何设置？
**A**: 推荐频率：
- 官网内容: 每天1-2次
- Gitee仓库: 开发期每2-4小时，稳定期每天1次
- 紧急监控: 每30分钟（使用Windows任务计划程序）

### Q: 百度网盘链接如何自动下载？
**A**: 当前版本仅提取链接和提取码，需要：
1. 设置 `baidu_auto_download: true`
2. 配置百度网盘下载工具（BaiduPCS-Go或Aria2）
3. 详见 `download_config.json` 中的 `baidu` 配置段

## SSH密钥配置指南

### Windows系统

1. **生成SSH密钥**（如果还没有）:
```cmd
ssh-keygen -t rsa -b 4096 -C "your_email@example.com"
# 按提示操作，密钥默认保存到 C:\Users\你的用户名\.ssh\id_rsa
```

2. **查看公钥内容**:
```cmd
type %USERPROFILE%\.ssh\id_rsa.pub
```

3. **添加到Gitee**:
   - 登录 Gitee
   - 进入"设置" → "SSH公钥"
   - 粘贴公钥内容并保存

4. **测试连接**:
```cmd
ssh -T git@gitee.com
# 应显示: Hi xxx! You've successfully authenticated...
```

### 在软件中使用

- 克隆方式选择: **SSH**
- 仓库URL格式: `git@gitee.com:seekfree/仓库名.git`
- 系统会自动使用 `~/.ssh/id_rsa` 密钥

## 技术栈

- **Python 3.7+**: 核心语言
- **PyQt5**: GUI框架
- **BeautifulSoup4**: HTML解析
- **Requests**: HTTP请求
- **Git**: 仓库克隆
- **Gitee API v5**: 仓库信息获取

## 贡献指南

欢迎提交Issue和Pull Request！

1. Fork本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启Pull Request

## 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

## 免责声明

本工具仅用于个人学习和研究目的。使用本工具时请遵守：
- 逐飞科技网站的使用条款
- Gitee平台的服务条款
- 合理的爬取频率，避免对服务器造成压力

## 致谢

- 感谢 [逐飞科技](https://www.seekfree.com.cn/) 提供的开源资源
- 感谢所有开源库的贡献者

## 更新日志

### v1.3 (当前版本)
- ✅ 新增：自动获取所有69个逐飞科技Gitee仓库
- ✅ 优化：Git克隆添加浅克隆模式（--depth 1）
- ✅ 优化：添加重试机制（最多3次）
- ✅ 优化：实时进度显示 [1/69], [2/69]
- ✅ 修复：SSH URL解析错误导致克隆失败
- ✅ 修复：网络波动导致程序卡死
- ✅ 简化：移除SSH密钥路径配置，使用系统SSH

### v1.2
- 新增：PyQt5图形界面
- 新增：EXE打包支持
- 新增：配置文件管理

### v1.1
- 新增：百度网盘链接提取
- 新增：内容差异对比
- 新增：多渠道通知

### v1.0
- 基础监控功能
- Gitee仓库监控
- 网页下载

---

**项目主页**: https://github.com/yourusername/seekfree_monitor
**问题反馈**: https://github.com/yourusername/seekfree_monitor/issues
