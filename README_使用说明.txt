面向批量图像预处理的 CPU 高斯模糊性能优化

请优先阅读 README.md；GitHub 会自动展示该文件。
运行说明：docs/RUNNING.md
指标与结果：docs/PERFORMANCE.md
GitHub 上传及课程提交：docs/GITHUB_SUBMISSION.md
记录来源说明：docs/PROVENANCE.md
AI 使用声明：AI_USAGE.txt

本次正式结果来自 2026-12-01 的 i5-12500H 电脑：V3 综合计算加速 37.93 倍，完整图片处理流程加速 4.30 倍。
固定提交结果、报告和测量源码保存在 experiments/submitted_2026-12-01/。
已经跑完 full 后无需为上传重复测量。先用 Python 3.12 执行：
  py -3.12 .\scripts\verify_submission.py --all-files

安装及快速运行：
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile quick
完整实验：
  powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile full

重跑会更新根目录的 results、figures、report；不会更新固定提交快照。
本包不包含虚拟环境、便携工具链和构建二进制，首次运行由脚本在本地重建。
