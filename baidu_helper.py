"""
百度网盘下载辅助工具
由于 BaiduPCS-Py 与 Python 3.13 不兼容，提供替代方案
"""

import json
import webbrowser
import time
import subprocess
import os
from pathlib import Path
from typing import List, Dict

class BaiduDownloadHelper:
    def __init__(self, links_file='seekfree_downloads/baidu_links/baidu_links.json'):
        self.links_file = Path(links_file)
        self.links = []

        if self.links_file.exists():
            with open(self.links_file, 'r', encoding='utf-8') as f:
                self.links = json.load(f)
        else:
            print(f"错误：找不到链接文件 {links_file}")
            print("请先运行 auto_downloader.py 收集链接")

    def show_links(self):
        """显示所有百度网盘链接"""
        if not self.links:
            print("没有百度网盘链接")
            return

        print("\n" + "="*70)
        print(f"共有 {len(self.links)} 个百度网盘链接")
        print("="*70 + "\n")

        for i, link in enumerate(self.links, 1):
            print(f"{i}. {link['url']}")
            if link.get('code'):
                print(f"   提取码: {link['code']}")
            print(f"   来源: {link['source'][:60]}...")
            print()

    def open_in_browser(self, start=0, count=5):
        """在浏览器中批量打开链接"""
        if not self.links:
            print("没有百度网盘链接")
            return

        end = min(start + count, len(self.links))

        print(f"\n准备在浏览器中打开链接 {start+1} 到 {end}...")
        print("提示：请手动输入提取码并保存到网盘\n")

        for i in range(start, end):
            link = self.links[i]
            print(f"[{i+1}/{len(self.links)}] {link['url']}")
            if link.get('code'):
                print(f"提取码: {link['code']}")

            webbrowser.open(link['url'])

            if i < end - 1:
                time.sleep(3)  # 等待3秒再打开下一个

        print("\n提示：")
        print("1. 在浏览器中输入提取码")
        print("2. 点击'保存到网盘'")
        print("3. 保存后在百度网盘客户端下载")

    def generate_batch_script(self, output_file='download_baidu.bat'):
        """生成批处理脚本（用于复制链接）"""
        script_content = "@echo off\n"
        script_content += "echo ============================================\n"
        script_content += "echo 百度网盘链接列表\n"
        script_content += "echo ============================================\n"
        script_content += "echo.\n\n"

        for i, link in enumerate(self.links, 1):
            script_content += f"echo [{i}] {link['url']}\n"
            if link.get('code'):
                script_content += f"echo    提取码: {link['code']}\n"
            script_content += "echo.\n"

        script_content += "\necho ============================================\n"
        script_content += "echo 请手动复制链接到百度网盘\n"
        script_content += "echo ============================================\n"
        script_content += "pause\n"

        with open(output_file, 'w', encoding='gbk') as f:
            f.write(script_content)

        print(f"\n批处理脚本已生成: {output_file}")
        print("运行此脚本可以查看所有链接")

    def export_for_pandownload(self, output_file='pandownload_links.txt'):
        """导出为 PanDownload 格式（如果可用）"""
        with open(output_file, 'w', encoding='utf-8') as f:
            for link in self.links:
                url = link['url']
                code = link.get('code', '')
                if code:
                    f.write(f"{url}#{code}\n")
                else:
                    f.write(f"{url}\n")

        print(f"\n链接已导出: {output_file}")
        print("格式: URL#提取码")

    def interactive_mode(self):
        """交互式模式"""
        while True:
            print("\n" + "="*70)
            print("百度网盘下载助手")
            print("="*70)
            print("\n选择操作:")
            print("1. 查看所有链接")
            print("2. 在浏览器中打开链接（批量）")
            print("3. 生成批处理脚本")
            print("4. 导出链接文件")
            print("5. 使用百度网盘客户端下载指南")
            print("0. 退出")
            print()

            choice = input("请输入选项: ").strip()

            if choice == '1':
                self.show_links()

            elif choice == '2':
                if not self.links:
                    print("没有链接")
                    continue

                start = int(input(f"从第几个开始？(1-{len(self.links)}): ").strip() or "1") - 1
                count = int(input("打开几个？(默认5): ").strip() or "5")
                self.open_in_browser(start, count)

            elif choice == '3':
                self.generate_batch_script()

            elif choice == '4':
                self.export_for_pandownload()

            elif choice == '5':
                self.show_client_guide()

            elif choice == '0':
                print("退出")
                break

            else:
                print("无效选项")

    def show_client_guide(self):
        """显示百度网盘客户端下载指南"""
        guide = """
╔════════════════════════════════════════════════════════════════════╗
║                 百度网盘客户端下载完整指南                          ║
╚════════════════════════════════════════════════════════════════════╝

📦 方法一：使用百度网盘PC客户端（推荐）

  1. 下载安装百度网盘客户端
     https://pan.baidu.com/download

  2. 保存分享文件
     方式A - 手动输入：
       ① 运行本脚本，选择"2"在浏览器中打开链接
       ② 在浏览器中输入提取码
       ③ 点击"保存到网盘"

     方式B - 批量操作：
       ① 运行本脚本，选择"4"导出链接文件
       ② 使用第三方工具批量保存（见下文）

  3. 在客户端下载
     ① 打开百度网盘PC客户端
     ② 找到刚才保存的文件
     ③ 选中文件，点击"下载"
     ④ 选择保存位置：seekfree_downloads/baidu_files/

  💡 提速技巧：
     - 开通超级会员（不限速）
     - 错峰下载（凌晨速度快）
     - 多任务并行下载

📱 方法二：使用手机百度网盘（备用）

  1. 在手机上打开百度网盘APP
  2. 保存分享文件到网盘
  3. 开启"自动备份"到电脑
  4. 或使用"传输助手"传到电脑

🔧 方法三：使用第三方工具（高级）

  ⚠️ 注意：第三方工具可能违反服务条款，使用需谨慎

  工具选项：

  1. BaiduPCS-Go（推荐）
     - 开源免费
     - 不限速
     - 支持命令行
     - 下载: https://github.com/qjfoidnh/BaiduPCS-Go

     使用方法：
     BaiduPCS-Go login
     BaiduPCS-Go share transfer <分享链接> <提取码>
     BaiduPCS-Go download /path/to/file

  2. Motrix（图形界面）
     - 支持多种协议
     - 界面友好
     - 需要获取直链
     - 下载: https://motrix.app/

  3. 油猴脚本（浏览器插件）
     - 安装Tampermonkey
     - 搜索"百度网盘直链下载"脚本
     - 在网页端获取直链后用下载器下载

📊 批量下载策略

  如果有很多链接（>20个）：

  1. 分批处理
     每次保存 10-20 个到网盘
     保存后立即下载，然后删除
     再保存下一批

  2. 使用脚本自动化
     运行本脚本的"2"选项
     会自动打开链接，你只需输入提取码

  3. 创建专门文件夹
     在网盘创建"逐飞科技资料"文件夹
     所有文件都保存到这里
     最后统一下载

🎯 推荐工作流程

  第一步：收集链接
    python auto_downloader.py

  第二步：批量保存（本脚本）
    python baidu_helper.py
    选择"2"，每次打开5个链接

  第三步：客户端下载
    打开百度网盘客户端
    选中所有文件
    下载到: seekfree_downloads/baidu_files/

  第四步：清理网盘
    下载完成后删除网盘文件
    释放空间供下次使用

💰 费用说明

  免费用户：
    - 限速（约100-300KB/s）
    - 网盘空间有限（5GB）
    - 可用，但慢

  超级会员（推荐）：
    - 不限速
    - 5TB空间
    - 约30元/月
    - 对于大量下载很值得

🔍 常见问题

  Q: 链接失效怎么办？
  A: 检查来源页面是否更新，重新运行 auto_downloader.py

  Q: 空间不够怎么办？
  A: 边下边删，或开通会员，或用多账号

  Q: 下载速度慢？
  A: 使用客户端，错峰下载，或开通会员

  Q: 提取码在哪里？
  A: 运行本脚本查看，或查看 baidu_links.txt

════════════════════════════════════════════════════════════════════

按任意键返回菜单...
        """
        print(guide)
        input()

def main():
    """主函数"""
    import sys

    print("\n百度网盘下载助手")
    print("由于 BaiduPCS-Py 与 Python 3.13 不兼容")
    print("提供替代方案帮助您下载百度网盘资源\n")

    helper = BaiduDownloadHelper()

    if not helper.links:
        print("\n💡 提示：请先运行 auto_downloader.py 收集百度网盘链接")
        return

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'show':
            helper.show_links()
        elif command == 'open':
            start = int(sys.argv[2]) - 1 if len(sys.argv) > 2 else 0
            count = int(sys.argv[3]) if len(sys.argv) > 3 else 5
            helper.open_in_browser(start, count)
        elif command == 'export':
            helper.export_for_pandownload()
        elif command == 'batch':
            helper.generate_batch_script()
        else:
            print(f"未知命令: {command}")
    else:
        helper.interactive_mode()

if __name__ == '__main__':
    main()
