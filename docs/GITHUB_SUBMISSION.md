# GitHub 上传与课程提交

本项目通过**公开仓库地址**提交。上传解压后的文件，仓库首页应直接显示 README、源码目录和实验材料。不要只把压缩包作为仓库唯一内容。

## 1 新建公开空仓库

在 GitHub 新建仓库，例如 `gaussian-blur-optimization`，可见性选择 **Public**。因为本地已经有 README 和 .gitignore，网页创建时不要再初始化 README、.gitignore 或 License，避免首次推送产生两个独立历史。

本下载包没有虚拟环境、工具链或 CPU 专用 DLL。`.gitignore` 也会排除以后运行生成的这些目录，保留原图、源码、CSV、图表、报告和固定提交快照。

## 2 从 PowerShell 上传

下例适用于还没有 Git 历史的新解压目录。先安装 Git for Windows，并把目录和仓库地址替换成自己的实际值。

```powershell
Set-Location -LiteralPath 'E:\你的目录\gaussian_blur_project'
py -3.12 .\scripts\verify_submission.py --all-files
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Submit Gaussian blur optimization project"
git remote add origin https://github.com/YOUR_USERNAME/gaussian-blur-optimization.git
git remote -v
git push -u origin main
```

`YOUR_USERNAME` 必须换成自己的 GitHub 用户名。如果 Git 提示需要身份信息，先在这个仓库内配置，再重新执行 commit：

```powershell
git config user.name "你的 Git 提交署名"
git config user.email "你的 GitHub 提交邮箱"
```

第一次 HTTPS 推送按 Git 凭据管理器提示在浏览器登录。登录信息不写入项目文件，也不填到 remote URL。GitHub 的完整操作说明见本文末尾链接。

如果是在**已有本地仓库**中补充文件，保留原 `.git`，先检查 `git status`、`git remote -v` 和当前分支；无需再次初始化。确认远端正确后，正常 add、commit、push。若原文件夹已有虚拟环境但尚未跟踪，`.gitignore` 会排除它们；若曾将大目录提交进历史，仅补 .gitignore 不会清除既有历史，应先保留备份并单独处理。不要使用强制推送来跳过冲突。

## 3 检查公开访问

推送完成后打开仓库首页，再用未登录窗口访问同一地址，确认可以看到：

- README 中的应用用途、运行命令和实测结果。
- `src/`、`scripts/`、`data/` 与 `requirements.txt`。
- `experiments/rerun_20261204_102344/` 中的正式 full 原始记录、环境、图表和 PDF。
- `AI_USAGE.txt`。

提交的仓库地址示例为 `https://github.com/你的用户名/gaussian-blur-optimization`，不要填写本机路径、某个 ZIP 文件地址或只链接到一张截图。

## 4 邮件与收集表

按课程原先要求的收件地址和邮件格式发送提交邮件，提供公开仓库链接。**发送邮件后，再在老师发的收集表登记仓库地址和 AI 使用情况声明。** 本项目文件不会代发邮件，也不会代填收集表。

表中的 AI 使用说明可以直接使用与仓库一致的概括表述：

> 本项目在方案设计、代码实现、实验分析及文档整理中使用了 Codex 辅助。性能数据来自实际运行，原始记录与复现脚本随仓库提供；复现实验不依赖 AI 服务。

正式 Word 和 PDF 均采用 12 月 4 日的结果。综合计算加速为 47.60 倍，完整流程加速为 4.77 倍，条带高度为 128 行。后续通过 `reproduce.ps1` 生成的独立记录可单独上传，运行与归档路径见 [复现说明](RUNNING.md)。

## GitHub 官方说明

- [将本地代码添加到 GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github?platform=windows)
- [创建新仓库](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)
- [大文件限制](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)：普通 Git 仓库会阻止超过 100 MiB 的单文件。依赖和工具链通过脚本准备，不需要上传到仓库。
