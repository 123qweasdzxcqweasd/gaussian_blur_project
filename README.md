# 面向批量图像预处理的 CPU 高斯模糊性能优化

本项目提供一个可运行的离线图片批处理程序：读取图片或目录，转换为灰度浮点图像，执行高斯模糊，再量化并写出同尺寸 PNG。项目以**完整批次耗时和每秒处理图片数**评价应用性能，并通过独立滤波计时分析各层优化的贡献。

课件选题方向为**数据处理**，运行环境为 Windows PC。实验负载包含图像读取、灰度转换、CPU 高斯滤波与 PNG 输出。

Python 负责数据准备、数值校验、计时和结果汇总，C++ 实现计算内核。项目保留直接二维卷积、可分离滤波、连续访问与 SIMD、条带缓冲和 OpenMP 并行五个版本，并采用 OpenCV 作为成熟实现对照。

## 报告与实验材料

| 材料 | 内容 |
| --- | --- |
| [Word 课程实验报告](report/系统优化课程实验报告_高斯模糊性能优化.docx) | 研究背景、优化方法、实验分析和复现附录 |
| [PDF 实验报告](experiments/rerun_20261204_102344/report/实验报告.pdf) | 2026-12-04 完整实验的图表和分析 |
| [原始计时和统计结果](experiments/rerun_20261204_102344/results/) | 逐轮 CSV、统计汇总和数值校验 |
| [实验环境](experiments/rerun_20261204_102344/results/environment.json) · [构建配置](experiments/rerun_20261204_102344/build/build.json) | 处理器、软件版本、编译参数和源码哈希 |
| [优化源码](src/gaussian.cpp) · [运行说明](docs/RUNNING.md) | 五个实现版本和复现流程 |
| [AI 使用情况声明](AI_USAGE.txt) | 方案、代码、分析和文档中的辅助用途 |

Word 和 PDF 都使用 2026-12-04 的完整实验记录。12 月 1 日的结果和分析保存在原归档中，供回看此前的测量。[12 月 1 日归档](experiments/submitted_2026-12-01/) · [12 月 1 日性能分析](docs/PERFORMANCE.md)

## 本次提交的实测结果

2026-12-04 的完整实验使用 Intel Core i5-12500H，12 个物理核、16 个逻辑处理器，运行 Windows 11、64 位 Python 3.12.10 和 GCC 16.2.0。主比较请求 4 线程，独立校准选出的条带高度为 **128 行**。

| 指标与范围 | 基线 V0 | 优化 V3 | 结果 |
| --- | ---: | ---: | ---: |
| 三张 4K 灰度 PNG 的完整批次中位耗时 | 7796.58 ms | 1632.94 ms | 4.77 倍加速 |
| 由批次中位耗时换算的处理速率 | 0.38 张/秒 | 1.84 张/秒 | 三张图为一批 |
| coffee 4K、15×15 的滤波中位耗时 | 1425.71 ms | 11.70 ms | 121.80 倍加速 |
| 全部 27 个负载的配对几何平均计算加速 | 1.00 | 47.60 | 各负载等权 |

完整流程包含读取和浮点转换、缓冲准备、滤波、量化及 PNG 写出。处理速率按 `3 × 1000 / 批次中位耗时(ms)` 换算。OpenCV 四线程的完整批次中位耗时为 1588.77 ms，全部计算负载的几何平均加速为 65.70 倍，两项比较中均快于 V3。

![完整图片处理流程的耗时构成](experiments/rerun_20261204_102344/figures/04_pipeline.png)

## 测量 分析 优化 验证

| 环节 | 实现与证据 |
| --- | --- |
| 测量 | [run.py](scripts/run.py) 记录滤波调用、1/2/4/8 线程扩展和读取至 PNG 写出的完整流程；保留预热、随机化顺序及逐轮数据 |
| 分析 | [summarize.py](scripts/summarize.py) 计算中位数、IQR、配对加速比与几何平均，生成统计和图表；[本轮实验报告](experiments/rerun_20261204_102344/report/实验报告.pdf) 解释分层收益和端到端限制 |
| 优化 | [gaussian.cpp](src/gaussian.cpp) 保留 V0、V1、V1S、V2、V3，实现逐层对照 |
| 验证 | 小规模输入对照独立 NumPy float64 参考，正式大图对照 OpenCV；[verify_submission.py](scripts/verify_submission.py) 核验快照、源码哈希并从 CSV 复算主要统计 |

## 优化层次与版本

| 版本 | 层次 | 主要变化 |
| --- | --- | --- |
| V0 direct | 基线 | 直接二维卷积，复杂度 O(HWK²)，采用与其他自写版本相同的优化编译配置 |
| V1 separable | 算法层 | 利用高斯核可分离性，改为两遍一维滤波，复杂度降为 O(HWK) |
| V1S streaming | CPU 指令执行与循环组织 | 将独立像素循环移入内层，连续更新输出，并使用 SIMD |
| V2 tiled | 内存访问层 | 使用条带中间缓冲，减小工作区容量；条带边界的 halo 行需重算 |
| V3 parallel | 多核执行层 | OpenMP 静态分配输出条带，各线程使用独立工作区 |
| OpenCV | 成熟库对照 | 对齐输入精度、核参数、复制边界和线程数量 |

项目覆盖算法、CPU 指令执行、内存访问和多核执行等不同层次。V1S 的收益来自循环组织与 SIMD 的组合，现有对照未单独分离二者贡献；条带容量减少也不能直接等同于实测缓存命中率提高。本项目未采集硬件缓存或带宽计数器。

## 下载与完整性校验

可通过 Git 克隆，或在仓库页面选择 **Code → Download ZIP** 后解压。

```powershell
git clone https://github.com/123qweasdzxcqweasd/gaussian_blur_project.git
Set-Location -LiteralPath .\gaussian_blur_project

# 复算 12 月 1 日归档的主要统计，并核验原图与测量源码
py -3.12 .\scripts\verify_submission.py

# 额外核验清单中的文件字节，覆盖 12 月 4 日归档
py -3.12 .\scripts\verify_submission.py --all-files
```

校验脚本仅使用 Python 标准库，不安装依赖，不重新测量，也不改写结果。若后续编辑文档或重跑实验，`--all-files` 可能因文件与清单不一致而报告差异；不带该参数时仍可核验固定提交快照与测量源码。

## 一键复现

推荐 Windows 10/11 x64 和 64 位 Python 3.12。首次安装依赖或下载工具链需要联网。下载或克隆仓库后，在项目根目录打开 PowerShell。

```powershell
# 快速验证依赖、编译、正确性、测量、绘图和报告生成
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile quick

# 复现完整实验矩阵
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile full
```

若 Python 没有注册到启动器，可通过 `-PythonExecutable` 指定本机的 `python.exe`。已有支持 OpenMP 的 GCC 时，可通过 `-Compiler` 指定 `g++.exe`。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile quick -PythonExecutable 'D:\Python312\python.exe'
```

入口在 `work/repro/` 中创建独立工作目录，调用现有 `run_all.ps1` 安装依赖、准备编译器、重新构建、校准、计时、验证并生成图表和 PDF。完成后检查记录数、正确性结果及源码哈希，再把本轮材料归档到控制台打印的 `experiments/reproductions/<运行编号>/`。其中 `reproduction.json` 汇总本轮结果，`FILE_HASHES.json` 记录归档文件哈希。虚拟环境和编译产物留在 `work/repro/`。

脚本在开始前检查源码和图像。若计时及绘图已完成，只在生成 PDF 时中断，修复报错后可传入 `-ResumeRunId` 和原运行编号，直接完成报告和归档。命令见 [中断后的恢复步骤](docs/RUNNING.md#恢复已经完成计时的实验)。

| 模式 | 计算计时记录 | 完整流程记录 | 线程扩展记录 | 用途 |
| --- | ---: | ---: | ---: | --- |
| quick | 63 | 18 | 12 | 验证整个运行流程 |
| full | 1890 | 60 | 40 | 完整正式实验 |

正式报告采用 `experiments/rerun_20261204_102344/` 中的 12 月 4 日数据。后续复现作为独立记录，可提交单个运行目录。应结合该目录的 `environment.json` 解读性能差异。改用新一轮作为正式实验时，再同步更新正式报告和首页数据。

`run_all.ps1` 也可直接运行，并会更新根目录的实验输出。逐阶段操作见运行说明。已有 12 月 4 日数据时，可以只重建该轮 PDF。

```powershell
& .\.venv\Scripts\python.exe .\scripts\make_report.py --experiment-dir experiments/rerun_20261204_102344
```

逐阶段命令、编译器选择、归档上传和 Linux 入口见 [运行与复现说明](docs/RUNNING.md)。本次正式性能数据来自所记录的 Windows 环境。

## 处理自己的图片

在已构建的项目目录中运行以下命令。使用 `reproduce.ps1` 后，先进入控制台打印的 `Run workspace`，该目录包含本轮的虚拟环境和动态库。

```powershell
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_parallel' --version parallel --kernel 15 --threads 4 --tile 128
```

输入可以是单张图片或图片目录，目录不递归扫描。输出为保持原始宽高的灰度 PNG，并生成含每张图参数、滤波时间和完整处理时间的 `processing_summary.csv`。请使用新的输出目录，程序会拒绝覆盖已有结果。

可选版本为 `direct`、`separable`、`streaming`、`tiled`、`parallel`、`opencv`。核边长须为正奇数，标准差为 `kernel/6`，采用复制边界。此入口记录单次处理时间；正式基准采用预热和多轮统计，两者应按各自计时范围解释。

## 数据范围与正确性

- 数据为 coffee、chelsea、astronaut 三张公开照片，转灰度并缩放为 1080p、1440p、2160p。原图、来源和许可说明见 [data/SOURCES.txt](data/SOURCES.txt)。高分辨率输入由缩放得到。
- 计算矩阵为 3 张图 × 3 个尺寸 × 3 个核大小 × 7 个版本 × 10 轮，共 1890 条记录、189 个版本配置。
- 完整流程使用三张已准备好的 4K 灰度 PNG、K=15，6 种方案各 10 轮，共 60 个批次。采用热文件缓存和普通缓冲写出，没有 `fsync`。
- 240 项小规模独立 float64 参考检查和 189 项正式大图配置检查均通过。容限为 `abs_error <= 2e-5 + 2e-5 * abs(reference)`。这些检查属于数值测试，未使用形式化求解器。
- 统计先求每配置十轮的中位数，再计算同负载加速比和跨负载几何平均。滤波计时、线程扩展和完整批次分别来自不同实验。

结论限定于本次硬件、输入和灰度图片处理范围。实验没有控制温度、频率或强制绑核；对应局限见 [本轮 PDF](experiments/rerun_20261204_102344/report/实验报告.pdf)。

## 目录

```text
src/                              C++ 高斯模糊内核
scripts/                          构建、校验、基准、应用处理和报告脚本
reproduce.ps1                     独立运行并归档结果的 Windows 入口
data/                             原图、来源和输入清单
results/                          当前工作实验数据
figures/                          当前工作图表
report/                           Word 报告与 PDF
experiments/rerun_20261204_102344/   12 月 4 日正式结果、图表和构建配置
experiments/submitted_2026-12-01/   12 月 1 日 full 归档
experiments/reproductions/        后续复现产生的独立运行记录
docs/                             运行、性能分析、来源及历史资料说明
AI_USAGE.txt                      AI 使用情况声明
FILE_HASHES.json                   本版本文件完整性清单
```

`.venv/`、`work/`、本机构建二进制和缓存由脚本重建，不进入仓库。历史构建配置及向量化日志保存在固定提交目录中。`.gitattributes` 保留文件原始字节，避免换行转换影响记录哈希。

## AI 使用情况

本项目在方案设计、代码实现、实验分析及文档整理中使用了 Codex 辅助。性能数据来自实际运行，原始记录与复现脚本随仓库提供；复现实验不依赖 AI 服务。声明正文见 [AI_USAGE.txt](AI_USAGE.txt)。
