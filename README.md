# 面向批量图像预处理的 CPU 高斯模糊性能优化

本项目提供一个可运行的离线图片批处理程序：读取图片或目录，转换为灰度浮点图像，执行高斯模糊，再量化并写出同尺寸 PNG。它面向图片分析前的平滑预处理，以**完整批次耗时和每秒处理图片数**评价应用性能，并用独立滤波计时解释各层优化的贡献。

Python 负责输入准备、校验、计时和汇总，C++ 实现计算内核。实验依次比较直接二维卷积、可分离滤波、连续访问与 SIMD、条带缓冲以及 OpenMP 并行，并保留 OpenCV 对照。选题来自完整图片处理任务，不采用课上矩阵乘法和 Redis 两个示例。

## 本次提交的实测结果

本仓库的正式结果来自 **2026-12-01 的 Intel Core i5-12500H 电脑**，Windows 11、Python 3.12.10、GCC 16.2.0。环境记录为 12 个物理核、16 个逻辑处理器；主比较固定使用 4 线程，条带高度由独立校准选为 **64 行**。

| 指标与范围 | 基线 V0 | 优化 V3 | 结果 |
| --- | ---: | ---: | ---: |
| 三张 4K 灰度 PNG 的完整批次中位耗时 | 2485.87 ms | 577.98 ms | 4.30 倍加速 |
| 由上述批次中位耗时换算的处理速率 | 1.21 张/秒 | 5.19 张/秒 | 同一批次定义 |
| coffee 4K、15×15 的滤波中位耗时 | 2259.06 ms | 19.68 ms | 114.80 倍加速 |
| 全部 27 个负载的配对几何平均计算加速 | 1.00 | 37.93 | 各负载等权 |

完整流程包含读取及浮点转换、核与缓冲准备、滤波、量化及 PNG 编码写出。处理速率按 `3 × 1000 / 批次中位耗时(ms)` 换算，是本批处理实现的实测速率，不是并发服务吞吐上限。OpenCV 四线程的完整批次中位耗时为 553.25 ms，快于本项目 V3 的 577.98 ms；全部计算负载的几何平均加速为 49.57 倍，也优于 V3。

[详细性能分析](docs/PERFORMANCE.md) · [原始逐轮数据](experiments/submitted_2026-12-01/results/timings.csv) · [本次环境](experiments/submitted_2026-12-01/results/environment.json) · [实验报告 PDF](experiments/submitted_2026-12-01/report/实验报告.pdf)

## 已经完成实验时如何使用

下载并解压后，文件夹中包含提交所需的源码、原图、数据、图表、报告和说明。**已经跑完 full 时，不必为了上传再跑一次。** 可先执行下面的只读校验，再按 [GitHub 提交步骤](docs/GITHUB_SUBMISSION.md) 上传解压后的项目文件。

```powershell
py -3.12 .\scripts\verify_submission.py --all-files
```

校验只使用 Python 标准库，不安装依赖，不重测性能，也不改写结果。

## 复现实验

推荐 Windows 10/11 x64、64 位 Python 3.12。首次安装依赖和准备工具链需要网络。请在项目根目录打开 PowerShell：

```powershell
# 验证安装、编译、正确性和完整流程能否跑通
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile quick

# 完整正式矩阵
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile full
```

Python 没有注册到启动器时，显式指定实际安装路径：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile quick -PythonExecutable 'D:\Python312\python.exe'
```

入口会创建本目录的 `.venv`，安装固定依赖，检查 OpenMP 编译器，必要时在 `work/` 下载并校验固定版本 w64devkit，再构建、校验、测量、汇总和生成 PDF。源码包含 `-march=native`，换电脑需要重新编译。

**重跑会更新根目录下的 `results/`、`figures/`、`report/` 和输入清单。** 本次提交结果另存于 `experiments/submitted_2026-12-01/`，原有实验脚本不会写入该目录。因此即使先跑 quick，也能继续查阅已保存的 full 数据。新的 quick 结果不应当作 full 结果提交。

[完整运行说明与常见问题](docs/RUNNING.md) 包括逐阶段命令、自选图片处理和 Linux 入口。

## 处理自己的图片

完成 quick 或 full 的依赖和构建后：

```powershell
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_parallel' --version parallel --kernel 15 --threads 4 --tile 64
```

输入可为单张图片或图片目录，目录不递归扫描。输出为同尺寸灰度 PNG，并生成 `processing_summary.csv`，包含每张图的滤波时间、完整处理时间和参数。输出目录应使用新路径，程序拒绝覆盖已存在的结果。可选版本为 `direct`、`separable`、`streaming`、`tiled`、`parallel`、`opencv`。

## 各版本的优化内容

| 版本 | 实现方式 | 主要变化 |
| --- | --- | --- |
| V0 direct | 直接二维卷积 | 优化编译的统一基线，复杂度 O(HWK²) |
| V1 separable | 横向和纵向两遍一维滤波 | 利用高斯核可分离性，复杂度降为 O(HWK) |
| V1S streaming | 调整循环顺序并使用 SIMD | 连续更新独立输出像素，组合改善循环组织与向量执行 |
| V2 tiled | 单线程条带缓冲 | 减小中间缓冲容量，代价为 halo 行重算 |
| V3 parallel | OpenMP 并行条带 | 多个线程处理不同输出行，各线程使用独立工作区 |
| OpenCV | 成熟库对照 | 对齐输入精度、核参数、复制边界和线程数量 |

所有自写版本采用相同优化编译配置。V1S 的收益是循环组织和 SIMD 的组合，不能全归于 SIMD；条带容量减少也不等于已测得缓存命中率提高。本项目没有采集硬件缓存或带宽计数器。

## 实验范围与正确性

- 数据：coffee、chelsea、astronaut 三张公开照片，转灰度并缩放到 1080p、1440p、2160p；原图和许可说明见 [data/SOURCES.txt](data/SOURCES.txt)。高分辨率输入由缩放得到，并非原生 4K 摄影数据集。
- 计算矩阵：3 张图 × 3 个尺寸 × 3 个核大小 × 7 个版本 × 10 轮，共 1890 条记录、189 个版本配置。
- 完整流程：三张已准备好的 4K 灰度 PNG、K=15；6 种方案各 10 轮，共 60 个批次。热文件缓存、普通缓冲写出，没有 `fsync`。
- 数值校验：240 项小规模独立 float64 参考检查和 189 项正式大图配置检查均通过。容限为 `abs_error <= 2e-5 + 2e-5 * abs(reference)`，不是逐位一致或形式化证明。
- 统计：先求每配置 10 轮的中位数，再计算同负载加速比及跨负载几何平均。滤波计时、线程扩展和完整批次来自不同实验，不能拼接成同一组耗时。

结论适用于本次硬件和灰度图片处理范围。正式实验保留预热和分轮记录，但未控制电源、温度和频率；本项目没有宣称已部署生产图片服务。

## 目录

```text
src/                         C++ 高斯模糊内核
scripts/                     构建、校验、基准、应用处理和报告脚本
data/                        三张原图、来源和输入清单
results/                     工作目录中的当前实验数据
figures/                     工作目录中的当前图表
report/                      工作目录中的当前 PDF
experiments/submitted_2026-12-01/  本次 full 的固定结果与测量源码
docs/RUNNING.md              运行、复现和排障
docs/PERFORMANCE.md          指标定义和本次结果解释
docs/GITHUB_SUBMISSION.md    公开仓库上传与课程提交步骤
docs/PROVENANCE.md           数据来源和旧记录的归档说明
AI_USAGE.txt                 AI 使用情况声明
FILE_HASHES.json             本下载包的文件完整性清单
```

`.venv/`、`work/`、本机构建二进制与缓存不进入仓库；它们由脚本重建。历史构建参数和向量化日志保存在提交快照中。`.gitattributes` 保留原始字节，避免 Git 换行转换使测量源码哈希失效。

## AI 使用情况

本项目在方案设计、代码实现、实验分析及文档整理中使用了 Codex 辅助。性能数据来自实际运行，原始记录与复现脚本随仓库提供；复现实验不依赖 AI 服务。声明正文见 [AI_USAGE.txt](AI_USAGE.txt)。
