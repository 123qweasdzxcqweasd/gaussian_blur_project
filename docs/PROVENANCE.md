# 实验结果与文件来源

## 12 月 4 日正式材料与后续复现

正式 Word 和 PDF 使用 `experiments/rerun_20261204_102344/` 的数据。根目录的计时 CSV 和绘图文件来自该轮实验，`results/business_metrics.json` 与 `results/business_metrics.csv` 根据该轮完整批次中位耗时计算。`experiments/reproductions/` 保存后续各次复现，每轮目录都有自己的环境、计时、图表和文件哈希。可通过 [仓库首页](../README.md) 找到正式报告与复现命令。

## 12 月 1 日历史归档

12 月 1 日归档采用原上传目录中 `results/environment.json` 标识的运行：2026-12-01 16:47:24 +08:00，Intel Core i5-12500H，Windows 11，Python 3.12.10，GCC 16.2.0，full，条带 64。其主要计算结果为 V3 37.93 倍，完整处理流程为 4.30 倍。

`timings.csv`、`pipeline.csv`、`scaling.csv`、数值校验 CSV、现有图表和 12 页 PDF 均沿用上传包原始字节，没有将另一次电脑的计时填入本次结果。README、应用指标解释、GitHub 指南和只读校验脚本是在整理提交材料时补充的；`business_metrics.json/csv` 仅从已记录的批次中位数换算速率。

`experiments/submitted_2026-12-01/` 保存这次 full 的固定副本，包括结果、图表、报告、构建参数及向量化日志、输入清单和测量源码。原有实验入口只写根目录的工作结果，不写这份副本。固定副本自己的 `FILE_HASHES.json` 用于核验其字节完整性。

重新整理时核验了环境记录的三个源码哈希：`src/gaussian.cpp`、`scripts/run.py`、`scripts/build.py` 均与上传包中的对应源码一致。历史归档保留了已通过记录哈希校验的测量驱动副本 `measurement_driver.py`。

## 旧记录

上传目录中还带有原始项目在 2026-11-17 的快速复现记录、旧驱动副本、旧依赖列表和旧整包哈希清单。它们并非 2026-12-01 新电脑 full 的新增验证。因此将这些文件移到 `docs/history/`，保留原始字节，并明确其历史用途。

`results/delivery_validation.json` 保存的是 12 月 1 日归档的完整性与统计核验记录。

`results/dependencies_from_uploaded_venv.json` 是从 12 月 1 日上传的 `.venv` 中读取的依赖元数据。各轮测量的直接依赖版本见对应的 `environment.json`。

## 下载包与公开仓库

下载包保留可复现实验必需的原图、源代码、脚本、固定依赖和实测材料，省略可重建的 `.venv/`、`work/` 与本机二进制。构建日志移入固定提交目录，供检查实际编译参数。第一次复现需联网安装依赖；自动入口可在本地准备经过固定 SHA-256 校验的工具链。

根目录 `FILE_HASHES.json` 针对本下载包生成，不再冒用上传包中已经过期的旧清单。Git 禁用文本换行转换，以保留源码与 CSV 的记录哈希。修改源码、文档或重新运行后，清单差异应按实际变更理解。
