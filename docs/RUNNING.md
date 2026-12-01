# 运行与复现

本文命令在项目根目录的 PowerShell 中执行。下载包解压后，应能在同一层看到 `README.md`、`run_all.ps1`、`src` 和 `scripts`。

## 已经在另一台电脑完成 full

无需为了上传再重跑。将旧文件夹改名备份，把本下载包解压到一个干净目录，再进行校验和 Git 上传即可。可以继续使用原父目录，但不要把旧 `.venv` 和旧 DLL 混入干净目录；它们记录了旧路径或本机指令集。

```powershell
Set-Location -LiteralPath 'E:\你的目录\gaussian_blur_project'
py -3.12 .\scripts\verify_submission.py --all-files
```

这一步不需要 NumPy、OpenCV 或 GCC。校验应输出 `status: PASS`。`--all-files` 检查本下载包的全部清单文件；如果之后有意修改 README 或重跑实验，全部文件校验出现差异是正常的。此时不带 `--all-files` 可继续核验固定提交快照、原图和测量源码。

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

## 一键运行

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

完成后查看 `report/实验报告.pdf`、`results/findings.json` 和 `figures/`。根目录显示的是**最近一次运行**结果；本次已完成 full 的固定材料始终在 `experiments/submitted_2026-12-01/`。

## 逐阶段执行

一键脚本成功初始化环境后，可使用同一解释器执行：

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

完成环境与编译后，下面命令处理输入目录中的图片：

```powershell
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_parallel' --version parallel --kernel 15 --threads 4 --tile 64
& .\.venv\Scripts\python.exe .\scripts\process_images.py --input 'D:\images' --output 'D:\blurred_opencv' --version opencv --kernel 15 --threads 4 --tile 64
```

也可将 `--input` 指向一张 PNG/JPEG 等图片。输出保持宽高并转换为灰度，不保留彩色通道。核边长必须为正奇数，标准差为 `kernel/6`，边界为复制边界。输入目录不递归，支持 PNG、JPG、JPEG、BMP、TIF、TIFF；同名不同扩展名应分开处理，避免输出文件名冲突。

`processing_summary.csv` 中 `compute_ms` 是一次滤波调用耗时，`total_ms` 是这一张图片的读取至写出耗时。该入口没有采用基准程序的预热与十轮统计，首次调用可能更慢；不要把一张图片的单次时间直接替换正式报告的中位数。比较不同版本时使用相同输入、参数和各自的新输出目录。

`--tile 64` 对应本次机器的校准值；省略该参数会读取当前 `results/tuning.json`，没有校准记录时采用 64。条带值并非所有机器的通用最优值。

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
