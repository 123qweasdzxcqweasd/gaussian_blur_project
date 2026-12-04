# 运行与复现

本文命令在项目根目录的 PowerShell 中执行。下载包解压后，应能在同一层看到 `README.md`、`run_all.ps1`、`src` 和 `scripts`。

## 用独立目录一键复现

Windows 10/11 x64 上安装 64 位 Python 3.12。首次安装依赖或下载工具链时需要联网。在含有 `reproduce.ps1` 的仓库根目录运行。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile quick
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -Profile full
```

`quick` 用于确认流程可以运行，`full` 用于复现完整实验矩阵。`-PythonExecutable` 和 `-Compiler` 接受可执行文件路径。入口把源代码和原图复制到 `work/repro/<运行编号>/project/`，委托 `run_all.ps1` 完成构建和测量。成功后控制台打印归档路径 `experiments/reproductions/<运行编号>/`，其中包含 CSV、环境与构建配置、图表、该轮 PDF、`reproduction.json` 和文件清单。

上传复现结果时，将下例中的路径替换成实际打印的归档目录。根目录正式报告以 12 月 4 日实验为准。以后同样的代码可在不同硬件上得到对应环境的独立复现记录。

```powershell
git add -- 'experiments/reproductions/full_实际运行编号'
git diff --cached --name-only
git commit -m "Add Gaussian blur reproduction results"
git push origin main
```

## 恢复已经完成计时的实验

如果终端已输出测量汇总和加速比，随后在生成报告时中断，记录仍在控制台打印的 `Run workspace`。先修复报告错误，然后在仓库根目录执行下面的命令，将 `quick_实际运行编号` 换成原编号。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\reproduce.ps1 -ResumeRunId 'quick_实际运行编号'
```

如果错误是找不到 `make_report`，确认根目录中有 `scripts/make_report.py`。恢复入口会检查原测量记录和源码哈希，补齐工作目录中缺少的报告脚本，重用原虚拟环境生成 PDF 并完成归档。如果计时记录或图表尚未完成，应重新启动对应模式。

## Windows 前置条件

- Windows 10/11 x64，Python 3.12 的 64 位版本。
- 第一次安装 Python 包需要访问 PyPI；必要时从官方 GitHub 发布页下载 w64devkit。原图已附带，无需再下载。
- 自动工具链解压使用 Windows 的 `tar.exe`；编译器需要支持 GCC OpenMP。
- 本包没有复制旧 `.venv`、编译器安装目录或 `-march=native` 的 DLL。它们会在本地重建。

检查 Python 启动器：

```powershell
py -3.12 --version
```

如果找不到 `py`，在下面命令中传入真实存在的 `python.exe` 路径。`D:\Python312\python.exe` 只是路径示例。

## 运行原始实验入口

`run_all.ps1` 用于直接在当前项目中测量。它会更新根目录的 `results/`、`figures/`、`report/` 和数据清单。日常复现使用上面的独立目录入口。

```powershell
# 推荐先确认整条流程能跑通
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile quick

# 正式完整实验
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile full
```

显式选择 Python 和编译器：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile quick -PythonExecutable 'D:\Python312\python.exe'
powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Profile full -PythonExecutable 'D:\Python312\python.exe' -Compiler 'D:\w64devkit\bin\g++.exe'
```

`-PythonExecutable` 只在创建 `.venv` 时生效。新目录首次运行使用你指定的解释器。脚本在项目内完成依赖安装和工具链准备，然后重新编译；`CXX`、可用的 `g++` 或显式 `-Compiler` 可用于选择编译器。

| 模式 | 计算范围 | 计算计时记录 | 完整流程记录 | 线程扩展记录 |
| --- | --- | ---: | ---: | ---: |
| quick | coffee 1080p、3 个核、7 个版本、每配置 3 轮 | 63 | 18 | 12 |
| full | 3 张图、3 个尺寸、3 个核、7 个版本、每配置 10 轮 | 1890 | 60 | 40 |

两种模式均准备九张尺寸图并执行 240 项小规模数值检查。quick 的正式大图配置检查为 21 项，full 为 189 项。运行时间取决于硬件、温度和安装网络；首次安装耗时不属于滤波性能指标。

完成后查看 `report/实验报告.pdf`、`results/findings.json` 和 `figures/`。`run_all.ps1` 的根目录输出对应最近一次直接运行。12 月 4 日的正式归档存于 `experiments/rerun_20261204_102344/`，12 月 1 日的归档存于 `experiments/submitted_2026-12-01/`。

## 逐阶段执行

下列命令在已完成构建的项目目录中执行。通过 `reproduce.ps1` 构建时，该目录是控制台打印的 `Run workspace`。

```powershell
$python = Join-Path $PWD '.venv\Scripts\python.exe'
$cxx = (Get-Content -LiteralPath '.\work\compiler_path.txt' -Raw -Encoding UTF8).Trim()
& $python .\scripts\verify_inputs.py
& $python .\scripts\run.py --stage prepare
& $python .\scripts\run.py --stage validate --compiler $cxx
& $python .\scripts\run.py --stage bench --skip-build --profile full
& $python .\scripts\run.py --stage summarize
& $python .\scripts\run.py --stage report
```

`prepare` 准备输入，`validate` 构建并做小规模数值校验，`bench` 校准条带并执行计算、扩展和完整流程实验，`summarize` 从原始 CSV 重建统计和图表，`report` 从统计生成 PDF。`--skip-build` 仅在已经用本机编译过的情况下使用。指定 `--work-dir` 时，各步骤必须使用同一路径；它仅控制派生输入与临时文件，**不会迁移根目录的 results/figures/report**。

仅重建图表和 PDF 不需要重新计时：

```powershell
& .\.venv\Scripts\python.exe .\scripts\run.py --stage summarize
& .\.venv\Scripts\python.exe .\scripts\run.py --stage report
```

上述命令读取根目录当前 `results/`，不会自动选择固定提交快照。

## 自选图片应用

下列命令在与上节相同的已构建项目目录中执行。

```powershell
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_parallel' --version parallel --kernel 15 --threads 4 --tile 128
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_opencv' --version opencv --kernel 15 --threads 4 --tile 128
```

也可将 `--input` 指向一张 PNG/JPEG 等图片。输出保持宽高并转换为灰度，不保留彩色通道。核边长必须为正奇数，标准差为 `kernel/6`，边界为复制边界。输入目录不递归，支持 PNG、JPG、JPEG、BMP、TIF、TIFF；同名不同扩展名应分开处理，避免输出文件名冲突。

`processing_summary.csv` 中 `compute_ms` 是一次滤波调用耗时，`total_ms` 是这一张图片的读取至写出耗时。该入口没有采用基准程序的预热与十轮统计，首次调用可能更慢；不要把一张图片的单次时间直接替换正式报告的中位数。比较不同版本时使用相同输入、参数和各自的新输出目录。

`--tile 128` 是 12 月 4 日校准选出的参数。省略条带参数时会读取当前 `results/tuning.json`，缺少校准记录时使用 64。其它环境可以按各自的校准结果设置。

## 常见问题

**没有找到 Python 3.12。** 安装 64 位 Python 3.12，或用 `-PythonExecutable` 指向其可执行文件。

**依赖安装或工具链下载失败。** 查看错误中的下载地址和网络情况；可重试。已有支持 OpenMP 的 GCC 时用 `-Compiler` 指定，避免自动下载工具链。固定版本见 `requirements.txt`。

**GCC 报 libgomp.spec 或 OpenMP 链接失败。** 该编译器缺少相应支持；自动入口会探测可运行的 OpenMP 编译器，或显式传入 w64devkit 的 g++。不要仅复制一份 g++.exe。

**找不到 gaussian.dll。** 这是未构建的新目录。先运行 quick，或先执行 `run.py --stage validate --compiler ...`。不能直接跳过构建调用应用入口。

**输出已存在。** `process_images.py` 拒绝覆盖结果。换一个新输出目录。

**新结果与已提交结果不同。** 先检查 full/quick、线程数、条带、输入、编译选项和计时范围。性能还受温度、频率及调度影响。不同机器应报告各自数据，不要求复现完全相同的毫秒数。

## Linux

预先准备 Python 3.12、venv 和支持 OpenMP 的 GCC，在 Bash 中运行：

```bash
bash run_all.sh quick
bash run_all.sh full
```

Linux 入口沿用同一实验代码。本次提交的正式性能结果仅来自所记录的 Windows 电脑，没有将 Linux 入口描述为已完成的性能实测。
