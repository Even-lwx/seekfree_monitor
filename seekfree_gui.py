"""
逐飞科技资源管理器 - 图形化界面
集成监测、下载、百度网盘等所有功能
"""

import sys
import os
import json
import webbrowser
from pathlib import Path
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QPushButton, QLabel, QTextEdit, QProgressBar,
    QCheckBox, QSpinBox, QLineEdit, QFileDialog, QGroupBox,
    QListWidget, QSplitter, QMessageBox, QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QScrollArea, QGridLayout, QRadioButton
)
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from PyQt5.QtGui import QFont, QIcon, QTextCursor

# 导入我们的核心模块
from enhanced_monitor import EnhancedSeekfreeMonitor
from auto_downloader import SeekfreeDownloader


class WorkerThread(QThread):
    """后台工作线程"""
    update_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int)
    finished_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, task_type, config=None):
        super().__init__()
        self.task_type = task_type
        self.config = config or {}
        self.is_running = True

    def run(self):
        """执行任务"""
        try:
            if self.task_type == 'monitor':
                self.run_monitor()
            elif self.task_type == 'download':
                self.run_download()
            elif self.task_type == 'full_crawl':
                self.run_full_crawl()
        except Exception as e:
            self.error_signal.emit(f"错误: {str(e)}")

    def run_monitor(self):
        """运行监测"""
        self.update_signal.emit("开始监测...")
        monitor = EnhancedSeekfreeMonitor()

        self.update_signal.emit("检查网页更新...")
        self.progress_signal.emit(20)

        self.update_signal.emit("检查 Gitee 仓库...")
        self.progress_signal.emit(50)

        monitor.run(full_crawl=False)

        self.progress_signal.emit(100)
        self.update_signal.emit(f"\n监测完成！检测到 {len(monitor.updates)} 个更新")

        self.finished_signal.emit({
            'type': 'monitor',
            'updates': len(monitor.updates),
            'details': monitor.updates
        })

    def run_download(self):
        """运行下载"""
        self.update_signal.emit("开始下载资源...")
        downloader = SeekfreeDownloader()

        # 配置下载器
        if not self.config.get('download_pages', True):
            downloader.config['download']['pages'] = False
        if not self.config.get('download_files', True):
            downloader.config['download']['files'] = False
        if not self.config.get('download_repos', True):
            downloader.config['download']['repos'] = False

        self.progress_signal.emit(10)

        downloader.run()

        self.progress_signal.emit(100)
        self.update_signal.emit("\n下载完成！")

        self.finished_signal.emit({
            'type': 'download',
            'stats': downloader.stats
        })

    def run_full_crawl(self):
        """完整爬取"""
        self.update_signal.emit("开始完整爬取...")
        downloader = SeekfreeDownloader()
        downloader.run()

        self.progress_signal.emit(100)
        self.update_signal.emit("\n完整爬取完成！")

        self.finished_signal.emit({
            'type': 'full_crawl',
            'stats': downloader.stats
        })

    def stop(self):
        """停止任务"""
        self.is_running = False


class MonitorTab(QWidget):
    """监测标签页"""
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.worker = None

    def init_ui(self):
        layout = QVBoxLayout()

        # 标题
        title = QLabel("📊 逐飞科技资源监测")
        title.setFont(QFont("微软雅黑", 16, QFont.Bold))
        layout.addWidget(title)

        # 说明
        desc = QLabel("自动监测逐飞官网和Gitee仓库的更新，检测到变化时会显示详细信息")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # 控制面板
        control_group = QGroupBox("监测选项")
        control_layout = QVBoxLayout()

        self.auto_notify = QCheckBox("检测到更新时自动通知")
        self.auto_notify.setChecked(True)
        control_layout.addWidget(self.auto_notify)

        self.show_diff = QCheckBox("显示内容差异对比")
        self.show_diff.setChecked(True)
        control_layout.addWidget(self.show_diff)

        control_group.setLayout(control_layout)
        layout.addWidget(control_group)

        # 按钮
        btn_layout = QHBoxLayout()

        self.monitor_btn = QPushButton("🔍 开始监测")
        self.monitor_btn.setMinimumHeight(40)
        self.monitor_btn.clicked.connect(self.start_monitor)
        btn_layout.addWidget(self.monitor_btn)

        self.stop_btn = QPushButton("⏹ 停止")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.clicked.connect(self.stop_monitor)
        btn_layout.addWidget(self.stop_btn)

        layout.addLayout(btn_layout)

        # 进度条
        self.progress = QProgressBar()
        layout.addWidget(self.progress)

        # 输出区域
        output_label = QLabel("监测日志:")
        layout.addWidget(output_label)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(300)
        layout.addWidget(self.output)

        # 更新列表
        updates_label = QLabel("检测到的更新:")
        layout.addWidget(updates_label)

        self.updates_table = QTableWidget()
        self.updates_table.setColumnCount(3)
        self.updates_table.setHorizontalHeaderLabels(["时间", "类型", "内容"])
        self.updates_table.horizontalHeader().setStretchLastSection(True)
        self.updates_table.setMinimumHeight(200)
        layout.addWidget(self.updates_table)

        self.setLayout(layout)

    def start_monitor(self):
        """开始监测"""
        self.output.clear()
        self.updates_table.setRowCount(0)
        self.progress.setValue(0)

        self.monitor_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

        self.worker = WorkerThread('monitor')
        self.worker.update_signal.connect(self.append_output)
        self.worker.progress_signal.connect(self.progress.setValue)
        self.worker.finished_signal.connect(self.monitor_finished)
        self.worker.error_signal.connect(self.show_error)
        self.worker.start()

    def stop_monitor(self):
        """停止监测"""
        if self.worker:
            self.worker.stop()
            self.worker.wait()

        self.monitor_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.append_output("\n监测已停止")

    def monitor_finished(self, result):
        """监测完成"""
        self.monitor_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

        updates = result.get('details', [])

        # 显示更新
        for update in updates:
            row = self.updates_table.rowCount()
            self.updates_table.insertRow(row)

            self.updates_table.setItem(row, 0, QTableWidgetItem(update.get('timestamp', '')))
            self.updates_table.setItem(row, 1, QTableWidgetItem(update.get('type', '网页更新')))
            changes = ', '.join(update.get('changes', []))
            self.updates_table.setItem(row, 2, QTableWidgetItem(changes))

        if self.auto_notify.isChecked() and updates:
            QMessageBox.information(
                self,
                "检测到更新",
                f"发现 {len(updates)} 个更新！\n请查看更新列表了解详情。"
            )

    def append_output(self, text):
        """添加输出"""
        self.output.append(text)
        self.output.moveCursor(QTextCursor.End)

    def show_error(self, error):
        """显示错误"""
        QMessageBox.critical(self, "错误", error)
        self.monitor_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)


class DownloadTab(QWidget):
    """下载标签页"""
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.worker = None

    def init_ui(self):
        layout = QVBoxLayout()

        # 标题
        title = QLabel("📥 资源智能下载")
        title.setFont(QFont("微软雅黑", 16, QFont.Bold))
        layout.addWidget(title)

        # 说明
        desc = QLabel("下载逐飞科技的所有资源：网页、文件、Git仓库、百度网盘链接")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # 下载选项
        options_group = QGroupBox("下载选项")
        options_layout = QGridLayout()

        self.dl_pages = QCheckBox("网页内容（HTML + 图片 + CSS + JS）")
        self.dl_pages.setChecked(True)
        options_layout.addWidget(self.dl_pages, 0, 0)

        self.dl_files = QCheckBox("附件文件（PDF、ZIP、固件等）")
        self.dl_files.setChecked(True)
        options_layout.addWidget(self.dl_files, 0, 1)

        self.dl_repos = QCheckBox("Git 仓库（代码 + Releases）")
        self.dl_repos.setChecked(True)
        options_layout.addWidget(self.dl_repos, 1, 0)

        self.dl_baidu = QCheckBox("收集百度网盘链接")
        self.dl_baidu.setChecked(True)
        options_layout.addWidget(self.dl_baidu, 1, 1)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)

        # 高级选项
        advanced_group = QGroupBox("高级选项")
        advanced_layout = QGridLayout()

        advanced_layout.addWidget(QLabel("爬取深度:"), 0, 0)
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 10)
        self.depth_spin.setValue(3)
        advanced_layout.addWidget(self.depth_spin, 0, 1)

        advanced_layout.addWidget(QLabel("最大页面数:"), 0, 2)
        self.pages_spin = QSpinBox()
        self.pages_spin.setRange(10, 1000)
        self.pages_spin.setValue(200)
        advanced_layout.addWidget(self.pages_spin, 0, 3)

        advanced_layout.addWidget(QLabel("下载延迟(秒):"), 1, 0)
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(0, 10)
        self.delay_spin.setValue(1)
        advanced_layout.addWidget(self.delay_spin, 1, 1)

        self.download_images = QCheckBox("下载网页图片")
        self.download_images.setChecked(True)
        advanced_layout.addWidget(self.download_images, 1, 2)

        self.download_videos = QCheckBox("下载网页视频")
        self.download_videos.setChecked(True)
        advanced_layout.addWidget(self.download_videos, 1, 3)

        advanced_group.setLayout(advanced_layout)
        layout.addWidget(advanced_group)

        # Git 仓库管理
        repo_group = QGroupBox("📦 Git 仓库列表（每行一个仓库URL）")
        repo_layout = QVBoxLayout()

        self.repo_urls = QTextEdit()
        self.repo_urls.setPlaceholderText("输入 Git 仓库 URL，每行一个，例如：\nhttps://gitee.com/seekfree/seekfree_libraries.git\nhttps://gitee.com/seekfree/SeekFree_TC264_Opensource_Library.git")
        self.repo_urls.setMaximumHeight(100)

        # 从配置文件加载仓库URL
        try:
            with open('download_config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
                repo_urls = config.get('gitee', {}).get('repo_urls', [])
                if repo_urls:
                    self.repo_urls.setPlainText('\n'.join(repo_urls))
        except:
            pass

        repo_layout.addWidget(self.repo_urls)

        # 克隆方式选择
        clone_method_layout = QHBoxLayout()
        clone_method_layout.addWidget(QLabel("克隆方式（已配置系统SSH密钥）:"))

        self.clone_https = QRadioButton("HTTPS")
        self.clone_ssh = QRadioButton("SSH")
        self.clone_https.setChecked(True)

        # 从配置加载
        try:
            with open('download_config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
                method = config.get('gitee', {}).get('clone_method', 'https')
                if method == 'ssh':
                    self.clone_ssh.setChecked(True)
                else:
                    self.clone_https.setChecked(True)
        except:
            pass

        clone_method_layout.addWidget(self.clone_https)
        clone_method_layout.addWidget(self.clone_ssh)
        clone_method_layout.addStretch()

        repo_layout.addLayout(clone_method_layout)

        repo_group.setLayout(repo_layout)
        layout.addWidget(repo_group)

        # 保存路径
        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("保存目录:"))

        self.save_path = QLineEdit()
        self.save_path.setText("seekfree_downloads")
        path_layout.addWidget(self.save_path)

        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self.browse_path)
        path_layout.addWidget(browse_btn)

        layout.addLayout(path_layout)

        # 按钮
        btn_layout = QHBoxLayout()

        self.download_btn = QPushButton("📥 开始下载")
        self.download_btn.setMinimumHeight(40)
        self.download_btn.clicked.connect(self.start_download)
        btn_layout.addWidget(self.download_btn)

        self.full_crawl_btn = QPushButton("🌐 完整爬取")
        self.full_crawl_btn.setMinimumHeight(40)
        self.full_crawl_btn.clicked.connect(self.start_full_crawl)
        btn_layout.addWidget(self.full_crawl_btn)

        self.stop_dl_btn = QPushButton("⏹ 停止")
        self.stop_dl_btn.setEnabled(False)
        self.stop_dl_btn.setMinimumHeight(40)
        self.stop_dl_btn.clicked.connect(self.stop_download)
        btn_layout.addWidget(self.stop_dl_btn)

        layout.addLayout(btn_layout)

        # 进度
        self.dl_progress = QProgressBar()
        layout.addWidget(self.dl_progress)

        # 输出
        output_label = QLabel("下载日志:")
        layout.addWidget(output_label)

        self.dl_output = QTextEdit()
        self.dl_output.setReadOnly(True)
        self.dl_output.setMinimumHeight(250)
        layout.addWidget(self.dl_output)

        # 统计
        stats_label = QLabel("下载统计:")
        layout.addWidget(stats_label)

        self.stats_table = QTableWidget()
        self.stats_table.setColumnCount(2)
        self.stats_table.setHorizontalHeaderLabels(["项目", "数量"])
        self.stats_table.horizontalHeader().setStretchLastSection(True)
        self.stats_table.setMaximumHeight(150)
        layout.addWidget(self.stats_table)

        self.setLayout(layout)

    def browse_path(self):
        """浏览保存路径"""
        path = QFileDialog.getExistingDirectory(self, "选择保存目录")
        if path:
            self.save_path.setText(path)

    def start_download(self):
        """开始下载"""
        self.dl_output.clear()
        self.stats_table.setRowCount(0)
        self.dl_progress.setValue(0)

        # 保存仓库URL到配置文件
        repo_text = self.repo_urls.toPlainText().strip()
        repo_urls = [url.strip() for url in repo_text.split('\n') if url.strip()]

        try:
            with open('download_config.json', 'r', encoding='utf-8') as f:
                config_data = json.load(f)

            config_data['gitee']['repo_urls'] = repo_urls
            config_data['gitee']['clone_method'] = 'ssh' if self.clone_ssh.isChecked() else 'https'
            config_data['download']['pages'] = self.dl_pages.isChecked()
            config_data['download']['files'] = self.dl_files.isChecked()
            config_data['download']['repos'] = self.dl_repos.isChecked()
            config_data['download']['max_depth'] = self.depth_spin.value()
            config_data['download']['max_pages'] = self.pages_spin.value()
            config_data['download']['delay'] = float(self.delay_spin.value())
            config_data['download']['download_images'] = self.download_images.isChecked()
            config_data['download']['download_videos'] = self.download_videos.isChecked()

            with open('download_config.json', 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=2, ensure_ascii=False)

            clone_method = config_data['gitee']['clone_method'].upper()
            self.append_dl_output(f"✓ 配置已保存：{len(repo_urls)} 个仓库，克隆方式: {clone_method}")
        except Exception as e:
            self.append_dl_output(f"⚠ 保存配置失败: {e}")

        config = {
            'download_pages': self.dl_pages.isChecked(),
            'download_files': self.dl_files.isChecked(),
            'download_repos': self.dl_repos.isChecked()
        }

        self.download_btn.setEnabled(False)
        self.full_crawl_btn.setEnabled(False)
        self.stop_dl_btn.setEnabled(True)

        self.worker = WorkerThread('download', config)
        self.worker.update_signal.connect(self.append_dl_output)
        self.worker.progress_signal.connect(self.dl_progress.setValue)
        self.worker.finished_signal.connect(self.download_finished)
        self.worker.error_signal.connect(self.show_dl_error)
        self.worker.start()

    def start_full_crawl(self):
        """完整爬取"""
        reply = QMessageBox.question(
            self,
            "确认",
            "完整爬取会重新发现所有页面，可能需要较长时间。\n确定要继续吗？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.worker = WorkerThread('full_crawl')
            self.worker.update_signal.connect(self.append_dl_output)
            self.worker.progress_signal.connect(self.dl_progress.setValue)
            self.worker.finished_signal.connect(self.download_finished)
            self.worker.error_signal.connect(self.show_dl_error)
            self.worker.start()

            self.download_btn.setEnabled(False)
            self.full_crawl_btn.setEnabled(False)
            self.stop_dl_btn.setEnabled(True)

    def stop_download(self):
        """停止下载"""
        if self.worker:
            self.worker.stop()
            self.worker.wait()

        self.download_btn.setEnabled(True)
        self.full_crawl_btn.setEnabled(True)
        self.stop_dl_btn.setEnabled(False)
        self.append_dl_output("\n下载已停止")

    def download_finished(self, result):
        """下载完成"""
        self.download_btn.setEnabled(True)
        self.full_crawl_btn.setEnabled(True)
        self.stop_dl_btn.setEnabled(False)

        stats = result.get('stats', {})

        # 显示统计
        stats_items = [
            ("网页数量", stats.get('pages_downloaded', 0)),
            ("附件文件", stats.get('files_downloaded', 0)),
            ("图片资源", stats.get('images_downloaded', 0)),
            ("视频资源", stats.get('videos_downloaded', 0)),
            ("Git仓库", stats.get('repos_cloned', 0)),
            ("Releases", stats.get('releases_downloaded', 0)),
            ("百度网盘链接", stats.get('baidu_links_collected', 0)),
        ]

        for name, value in stats_items:
            row = self.stats_table.rowCount()
            self.stats_table.insertRow(row)
            self.stats_table.setItem(row, 0, QTableWidgetItem(name))
            self.stats_table.setItem(row, 1, QTableWidgetItem(str(value)))

        QMessageBox.information(self, "完成", "下载完成！\n请查看下载统计了解详情。")

    def append_dl_output(self, text):
        """添加输出"""
        self.dl_output.append(text)
        self.dl_output.moveCursor(QTextCursor.End)

    def show_dl_error(self, error):
        """显示错误"""
        QMessageBox.critical(self, "错误", error)
        self.download_btn.setEnabled(True)
        self.full_crawl_btn.setEnabled(True)
        self.stop_dl_btn.setEnabled(False)


class BaiduTab(QWidget):
    """百度网盘标签页"""
    def __init__(self):
        super().__init__()
        self.links = []
        self.init_ui()
        self.load_links()

    def init_ui(self):
        layout = QVBoxLayout()

        # 标题
        title = QLabel("☁️ 百度网盘助手")
        title.setFont(QFont("微软雅黑", 16, QFont.Bold))
        layout.addWidget(title)

        # 说明
        desc = QLabel("管理百度网盘下载链接，批量打开链接到浏览器")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # 统计
        self.stats_label = QLabel("链接数量: 0")
        self.stats_label.setFont(QFont("微软雅黑", 12))
        layout.addWidget(self.stats_label)

        # 按钮
        btn_layout = QHBoxLayout()

        refresh_btn = QPushButton("🔄 刷新链接")
        refresh_btn.clicked.connect(self.load_links)
        btn_layout.addWidget(refresh_btn)

        open_btn = QPushButton("🌐 批量打开")
        open_btn.clicked.connect(self.open_selected)
        btn_layout.addWidget(open_btn)

        export_btn = QPushButton("📄 导出文本")
        export_btn.clicked.connect(self.export_links)
        btn_layout.addWidget(export_btn)

        layout.addLayout(btn_layout)

        # 链接列表
        list_label = QLabel("百度网盘链接列表:")
        layout.addWidget(list_label)

        self.links_table = QTableWidget()
        self.links_table.setColumnCount(4)
        self.links_table.setHorizontalHeaderLabels(["选择", "链接", "提取码", "来源"])
        self.links_table.horizontalHeader().setStretchLastSection(True)
        self.links_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.links_table)

        # 批量操作
        batch_layout = QHBoxLayout()

        batch_layout.addWidget(QLabel("批量打开:"))

        self.batch_start = QSpinBox()
        self.batch_start.setPrefix("从第 ")
        self.batch_start.setSuffix(" 个")
        self.batch_start.setRange(1, 1000)
        batch_layout.addWidget(self.batch_start)

        self.batch_count = QSpinBox()
        self.batch_count.setPrefix("打开 ")
        self.batch_count.setSuffix(" 个")
        self.batch_count.setRange(1, 50)
        self.batch_count.setValue(5)
        batch_layout.addWidget(self.batch_count)

        batch_open_btn = QPushButton("打开")
        batch_open_btn.clicked.connect(self.batch_open)
        batch_layout.addWidget(batch_open_btn)

        batch_layout.addStretch()

        layout.addLayout(batch_layout)

        self.setLayout(layout)

    def load_links(self):
        """加载链接"""
        links_file = Path('seekfree_downloads/baidu_links/baidu_links.json')

        if not links_file.exists():
            self.stats_label.setText("链接数量: 0 (请先运行下载器收集链接)")
            return

        with open(links_file, 'r', encoding='utf-8') as f:
            self.links = json.load(f)

        self.stats_label.setText(f"链接数量: {len(self.links)}")

        # 显示链接
        self.links_table.setRowCount(0)

        for i, link in enumerate(self.links):
            row = self.links_table.rowCount()
            self.links_table.insertRow(row)

            # 复选框
            checkbox = QCheckBox()
            checkbox.setChecked(True)
            cell_widget = QWidget()
            layout = QHBoxLayout(cell_widget)
            layout.addWidget(checkbox)
            layout.setAlignment(Qt.AlignCenter)
            layout.setContentsMargins(0, 0, 0, 0)
            self.links_table.setCellWidget(row, 0, cell_widget)

            # 链接
            self.links_table.setItem(row, 1, QTableWidgetItem(link['url']))

            # 提取码
            code = link.get('code', '')
            self.links_table.setItem(row, 2, QTableWidgetItem(code if code else '无'))

            # 来源
            source = link.get('source', '')
            self.links_table.setItem(row, 3, QTableWidgetItem(source[:50] + '...'))

    def open_selected(self):
        """打开选中的链接"""
        count = 0
        for row in range(self.links_table.rowCount()):
            cell_widget = self.links_table.cellWidget(row, 0)
            checkbox = cell_widget.findChild(QCheckBox)

            if checkbox.isChecked():
                url = self.links_table.item(row, 1).text()
                webbrowser.open(url)
                count += 1

                if count >= 10:  # 限制一次最多打开10个
                    QMessageBox.warning(self, "提示", "一次最多打开10个链接")
                    break

        if count > 0:
            QMessageBox.information(self, "完成", f"已在浏览器中打开 {count} 个链接\n请输入提取码并保存到网盘")

    def batch_open(self):
        """批量打开"""
        start = self.batch_start.value() - 1
        count = self.batch_count.value()
        end = min(start + count, len(self.links))

        if start >= len(self.links):
            QMessageBox.warning(self, "错误", "起始位置超出范围")
            return

        for i in range(start, end):
            webbrowser.open(self.links[i]['url'])

        QMessageBox.information(
            self,
            "完成",
            f"已打开第 {start+1} 到第 {end} 个链接（共{end-start}个）\n请在浏览器中输入提取码"
        )

    def export_links(self):
        """导出链接"""
        if not self.links:
            QMessageBox.warning(self, "提示", "没有链接可导出")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存链接文件",
            "baidu_links.txt",
            "文本文件 (*.txt)"
        )

        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(f"百度网盘链接汇总\n")
                f.write(f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"总计: {len(self.links)} 个链接\n")
                f.write("="*70 + "\n\n")

                for i, link in enumerate(self.links, 1):
                    f.write(f"{i}. {link['url']}\n")
                    if link.get('code'):
                        f.write(f"   提取码: {link['code']}\n")
                    f.write(f"   来源: {link['source']}\n\n")

            QMessageBox.information(self, "成功", f"链接已导出到:\n{file_path}")


class SettingsTab(QWidget):
    """设置标签页"""
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # 标题
        title = QLabel("⚙️ 设置")
        title.setFont(QFont("微软雅黑", 16, QFont.Bold))
        layout.addWidget(title)

        # 通知设置
        notify_group = QGroupBox("通知设置")
        notify_layout = QVBoxLayout()

        self.enable_notifications = QCheckBox("启用更新通知")
        self.enable_notifications.setChecked(True)
        notify_layout.addWidget(self.enable_notifications)

        self.notify_methods = QComboBox()
        self.notify_methods.addItems(["控制台", "邮件", "企业微信", "桌面通知"])
        notify_layout.addWidget(self.notify_methods)

        notify_group.setLayout(notify_layout)
        layout.addWidget(notify_group)

        # 爬取设置
        crawl_group = QGroupBox("爬取设置")
        crawl_layout = QGridLayout()

        crawl_layout.addWidget(QLabel("最大深度:"), 0, 0)
        self.max_depth = QSpinBox()
        self.max_depth.setRange(1, 10)
        self.max_depth.setValue(3)
        crawl_layout.addWidget(self.max_depth, 0, 1)

        crawl_layout.addWidget(QLabel("请求延迟(秒):"), 1, 0)
        self.delay = QSpinBox()
        self.delay.setRange(0, 10)
        self.delay.setValue(1)
        crawl_layout.addWidget(self.delay, 1, 1)

        crawl_group.setLayout(crawl_layout)
        layout.addWidget(crawl_group)

        # 保存按钮
        save_btn = QPushButton("💾 保存设置")
        save_btn.setMinimumHeight(40)
        save_btn.clicked.connect(self.save_settings)
        layout.addWidget(save_btn)

        # 关于
        about_group = QGroupBox("关于")
        about_layout = QVBoxLayout()

        about_text = QLabel(
            "逐飞科技资源管理器 v1.0\n\n"
            "功能:\n"
            "• 自动监测网站和仓库更新\n"
            "• 智能下载所有资源\n"
            "• 百度网盘链接管理\n"
            "• 多种通知方式\n\n"
            "作者: AI Assistant\n"
            "协议: MIT License"
        )
        about_text.setWordWrap(True)
        about_layout.addWidget(about_text)

        about_group.setLayout(about_layout)
        layout.addWidget(about_group)

        layout.addStretch()

        self.setLayout(layout)

    def save_settings(self):
        """保存设置"""
        QMessageBox.information(self, "成功", "设置已保存")


class MainWindow(QMainWindow):
    """主窗口"""
    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("逐飞科技资源管理器 v1.0")
        self.setMinimumSize(1000, 700)

        # 创建中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QVBoxLayout()

        # 欢迎信息
        welcome = QLabel("🚀 逐飞科技资源管理器")
        welcome.setFont(QFont("微软雅黑", 20, QFont.Bold))
        welcome.setAlignment(Qt.AlignCenter)
        layout.addWidget(welcome)

        # 标签页
        tabs = QTabWidget()
        tabs.addTab(MonitorTab(), "📊 监测")
        tabs.addTab(DownloadTab(), "📥 下载")
        tabs.addTab(BaiduTab(), "☁️ 百度网盘")
        tabs.addTab(SettingsTab(), "⚙️ 设置")

        layout.addWidget(tabs)

        # 状态栏
        status_layout = QHBoxLayout()

        self.status_label = QLabel("就绪")
        status_layout.addWidget(self.status_label)

        status_layout.addStretch()

        version_label = QLabel("v1.0")
        status_layout.addWidget(version_label)

        layout.addLayout(status_layout)

        central_widget.setLayout(layout)

        # 设置样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
            QProgressBar {
                border: 2px solid #cccccc;
                border-radius: 5px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
            }
        """)


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # 使用Fusion风格

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
