面向批量图像预处理的 CPU 高斯模糊性能优化

请优先阅读 README.md；GitHub 会自动展示该文件。
运行说明：docs/RUNNING.md
正式结果与报告：README.md 中的 12 月 4 日实验链接
GitHub 上传及课程提交：docs/GITHUB_SUBMISSION.md
记录来源说明：docs/PROVENANCE.md
AI 使用声明：AI_USAGE.txt

正式报告采用 2026-12-04 的 i5-12500H 实验。V3 综合计算加速 47.60 倍，完整图片处理流程加速 4.77 倍。
正式结果位于 experiments/rerun_20261204_102344/。可用 Python 3.12 校验仓库文件：
  py -3.12 .\scripts\verify_submission.py --all-files

安装及快速运行：
  powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile quick
完整实验：
  powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile full

一键复现完成后，在 experiments/reproductions/ 下查看本轮的原始数据、图表和 PDF。复现记录可单独提交。依赖环境和编译产物由脚本在 work/repro/ 中准备。
