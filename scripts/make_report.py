"""Generate a Chinese research report from measured CSV/JSON, never invented data."""
from __future__ import annotations
import csv
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER,TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle,getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,
                               PageBreak,Image,KeepTogether)
from build import ROOT

NAVY=colors.HexColor('#17304c');TEAL=colors.HexColor('#168d88');GRAY=colors.HexColor('#526274')
LIGHT=colors.HexColor('#eef4f7');GOLD=colors.HexColor('#c28625')

def make_report(experiment_dir=None):
    experiment = Path(experiment_dir).resolve() if experiment_dir is not None else ROOT
    R, F = experiment / 'results', experiment / 'figures'

    def load(name):
        return json.loads((R / name).read_text(encoding='utf-8'))

    def read(name):
        with (R / name).open(encoding='utf-8', newline='') as stream:
            return list(csv.DictReader(stream))

    data=load('findings.json');env=load('environment.json');tune=load('tuning.json')
    for name,candidates in [('CN',['C:/Windows/Fonts/simsun.ttc','/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc']),
                            ('HEAD',['C:/Windows/Fonts/simhei.ttf','/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'])]:
        font=next((p for p in candidates if Path(p).exists()),None)
        if font:pdfmetrics.registerFont(TTFont(name,font,subfontIndex=0))
        else:pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    registered=pdfmetrics.getRegisteredFontNames()
    body='CN' if 'CN' in registered else 'STSong-Light'
    head='HEAD' if 'HEAD' in registered else body
    styles={
      'title':ParagraphStyle('title',fontName=head,fontSize=27,leading=37,textColor=NAVY,spaceAfter=13),
      'subtitle':ParagraphStyle('subtitle',fontName=body,fontSize=13,leading=21,textColor=GRAY,spaceAfter=12),
      'h1':ParagraphStyle('h1',fontName=head,fontSize=18,leading=25,textColor=NAVY,spaceAfter=12),
      'h2':ParagraphStyle('h2',fontName=head,fontSize=11.8,leading=18,textColor=TEAL,spaceBefore=9,spaceAfter=6),
      'body':ParagraphStyle('body',fontName=body,fontSize=10.2,leading=16.1,textColor=NAVY,
                            wordWrap='CJK',spaceAfter=8),
      'small':ParagraphStyle('small',fontName=body,fontSize=8.5,leading=12.8,textColor=GRAY,
                             wordWrap='CJK',spaceAfter=6),
      'cell':ParagraphStyle('cell',fontName=body,fontSize=8.8,leading=13,wordWrap='CJK',textColor=NAVY),
      'th':ParagraphStyle('th',fontName=head,fontSize=8.8,leading=13,wordWrap='CJK',textColor=colors.white),
      'code':ParagraphStyle('code',fontName='Courier',fontSize=8.0,leading=12,textColor=NAVY,
                            backColor=LIGHT,borderPadding=8,spaceAfter=10),
      'caption':ParagraphStyle('caption',fontName=body,fontSize=8.5,leading=13,textColor=GRAY,
                               alignment=TA_CENTER,spaceAfter=8,wordWrap='CJK')}
    story=[]
    def p(text,style='body'):return Paragraph(escape(str(text)).replace('\n','<br/>'),styles[style])
    def add(text,style='body'):story.append(p(text,style))
    def heading(n,title):add(f'{n:02d}  {title}','h1')
    def sub(title):add(title,'h2')
    def page():story.append(PageBreak())
    def table(headers,rows,widths=None):
        contents=[[p(x,'th') for x in headers]]+[[p(x,'cell') for x in row] for row in rows]
        t=Table(contents,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('VALIGN',(0,0),(-1,-1),'TOP'),
              ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
              ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
              ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),
              ('LINEBELOW',(0,-1),(-1,-1),.4,colors.HexColor('#d8e2eb'))]))
        story.append(t);story.append(Spacer(1,8))
    def figure(name,caption,height=None):
        path=F/(name+'.png');image=Image(str(path))
        width=174*mm
        image.drawHeight=width*image.imageHeight/image.imageWidth;image.drawWidth=width
        if height and image.drawHeight>height:
            ratio=height/image.drawHeight;image.drawHeight*=ratio;image.drawWidth*=ratio
        story.append(image);add(caption,'caption')
    def fmt(v,n=2):return f'{float(v):.{n}f}'
    overall=data['overall_geomean_speedup'];increment=data['incremental_geomean']
    pipeline={x['version']:x for x in data['pipeline']}
    rep={x['version']:x for x in data['representative']}
    measured_threads=min(4,env['physical_cores'])
    profile_prefix='完整实验' if env['profile']=='full' else '快速复现实验（非正式完整结果）'
    is_full=env['profile']=='full'
    tiled_delta=increment['V1S_to_V2']

    # 1: Executive page.
    story.append(Spacer(1,14*mm))
    add('系统优化课程项目','subtitle')
    add('面向批量图像预处理的\nCPU 高斯模糊性能优化','title')
    add('算法可分离性 · 连续访存与 SIMD · 条带缓冲 · OpenMP 多核并行','subtitle')
    add(f'{profile_prefix} | {env["timestamp"][:10]} | 本机真实测量','small')
    story.append(Spacer(1,6*mm))
    table(['全部计算负载','代表性负载','完整图片处理流程'],[[
        f'{overall["V3"]:.2f} 倍\nV3 相对 V0 的配对几何平均加速',
        f'{rep["V3"]["speedup_vs_V0"]:.2f} 倍\ncoffee，{rep["V3"]["size"]}，15×15',
        f'{pipeline["V3"]["speedup_vs_V0"]:.2f} 倍\n三张灰度 4K PNG，读取到写出']], [58*mm]*3)
    sub('摘要')
    add(f'本项目以灰度图像高斯模糊为可复现的实际计算负载，保留常规二维卷积作为基线，逐步引入可分离滤波、连续访存与 SIMD、条带中间缓冲，以及 {measured_threads} 线程 OpenMP。'
        f'在 {env["cpu"]} 上，对三张公开图片进行尺寸扫描，形成 {data["compute_cases"]} 个图片、尺寸与滤波核组合，每个版本重复 {env["compute_repeats"]} 次。')
    add(f'全部计算负载中，V3 相对基线的配对几何平均加速为 {overall["V3"]:.2f} 倍；'
        f'完整 PNG 处理流程加速为 {pipeline["V3"]["speedup_vs_V0"]:.2f} 倍。'
        f'独立 float64 参考实现的 {data["correctness"]["checks"]} 项数值检查全部通过，'
        f'正式大图的 {data["large_correctness_checks"]} 项检查也全部通过。')
    add('报告同时给出 OpenCV 成熟实现的实测对照。性能结论限定于本机、指定图像处理流程和测量条件；缩放得到的高分辨率图片用于尺寸扫描，不代表原生 4K 摄影数据集。','small')
    sub('交付索引')
    add('src/ 源码；scripts/ 自动化；results/ 原始与汇总数据；data/ 原图与哈希；figures/ PNG/SVG 图表；report/ 本报告。','small')
    page()

    # 2: problem and environment.
    heading(1,'研究问题与实验环境')
    sub('应用意义与研究问题')
    add('高斯模糊是图像平滑和视觉预处理中的常见步骤。研究问题是：相同输入、滤波核、边界规则和输出精度下，算法降阶、访存调整和多核执行分别贡献多少收益？计算部分的收益能有多少传递到完整图片处理流程？')
    table(['优化层次','本项目实现','验证证据'],[
        ['算法层','二维核分解为两个一维核','V0 与 V1 配对测量；数学等价说明'],
        ['微体系结构相关实现','连续访问、SIMD、条带工作区','V1/V1S/V2 消融；编译器向量化日志'],
        ['多核执行层','线程独立处理输出条带','V2/V3 对照；1/2/4/8 线程扩展实验']],
        [35*mm,65*mm,74*mm])
    sub('实测环境')
    table(['配置项','实际值'],[
        ['CPU',env['cpu']],['核心 / 逻辑处理器',f'{env["physical_cores"]} 核 / {env["logical_cpus"]} 线程'],
        ['操作系统',env['platform']],['可用物理内存配置',f'{env["ram_bytes"]/2**30:.2f} GiB'],
        ['编译器',env['compiler']['compiler']],['共同编译配置','-O3 -march=native -fopenmp\n-fno-fast-math -ffp-contract=off'],
        ['软件',f'Python {env["python"].split()[0]}；NumPy {env["packages"]["numpy"]}；OpenCV {env["packages"]["opencv-python-headless"]}'],
        ['线程策略',f'自写 V3 与 OpenCV 多线程对照均请求 {measured_threads} 线程；另测至 8 线程']],
        [39*mm,135*mm])
    add('机器保持日常 Windows 调度与电源设置，没有强制绑核、锁频或修改系统服务。结果用于本机案例分析；波动通过重复实验和分位数呈现。-march=native 生成针对当前 CPU 的代码，迁移机器时必须重新编译。','small')
    page()

    # 3: implementations.
    heading(2,'实现与优化原理')
    sub('统一计算定义')
    add('输入是 [0,1] 范围的 float32 灰度数组；奇数核 K∈{3,7,15}，标准差 sigma=K/6。先计算并归一化一维高斯系数 g，再形成二维外积核。边界统一采用复制边界（BORDER_REPLICATE）。所有版本均输出完整尺寸，使用独立输出数组。')
    sub('算法层：可分离滤波')
    add('二维高斯核满足 G(i,j)=g(i)g(j)。实数域中：\nC(y,x)=sum_j sum_i g(j)g(i) A(y+j,x+i)\n         =sum_j g(j) [sum_i g(i) A(y+j,x+i)]。')
    add('因此可以先横向、再纵向滤波。每像素的主要乘加项从 K² 降为 2K，复杂度从 O(H*W*K²) 降为 O(H*W*K)。K=15 时，乘加项由 225 降至约 30；实际耗时还受循环、边界、向量化、缓存和线程开销影响。')
    table(['版本','实现方式','主要变量'],[
        ['V0','常规直接二维卷积，内部区域避免边界夹取','保留相同 -O3 编译优化'],
        ['V1','两遍一维卷积；逐像素累加；整幅中间图','只引入可分离性'],
        ['V1S','内层改为相邻 x 输出；连续读写；SIMD','保持整幅中间图，隔离循环/SIMD收益'],
        ['V2','按输出条带计算横向结果并立即做纵向滤波','工作区只需 tile+K-1 行'],
        ['V3','同一条带实现，OpenMP 静态分配条带','各线程有独立工作区与输出行']],
        [17*mm,99*mm,58*mm])
    sub('缓存与线程正确性')
    add('条带之间的 halo 行会重复计算，避免共享中间结果。每个线程只写自己负责的输出行，工作区由线程编号分隔；输入与系数只读。该结构支持并行执行，且不会改变每个输出像素的累加顺序。')
    add('V1S/V2 令 x 成为内层循环，向量化跨越独立输出像素。编译日志记录了 32 字节和 16 字节向量；本项目没有采集 PMU 缓存缺失计数，因此只将缓存容量计算和性能差异作为证据，不推断未经测量的命中率。','small')
    page()

    # 4: measurement methodology.
    heading(3,'数据与测量方法')
    sub('固定数据与规模')
    add('使用 scikit-image v0.25.2 的 coffee、chelsea、astronaut 三张真实公开图片，来源和许可见 data/SOURCES.txt。将原图转灰度、居中裁剪，并按 Lanczos 缩放为 1920×1080、2560×1440、3840×2160。原图及派生输入均记录 SHA-256。')
    add(f'完整矩阵为 3 张图片 × 3 个尺寸 × 3 个核大小 × 7 个版本 × 10 轮，共 1890 条配置/轮次记录。当前报告读取的实际记录数为 {data["compute_rows"]}，覆盖 {data["compute_groups"]} 个版本配置。快速模式只用于安装和运行验证，不能替代完整模式。')
    sub('计时边界与公平性')
    table(['项目','约定'],[
        ['计算计时','输入解码、系数生成、输出和工作区分配在计时外；滤波调用在计时内。OpenCV 内部工作区属于库实现。'],
        ['重复与预热',f'每配置 {env["compute_repeats"]} 轮；初始两次预热，配置切换后额外预热一次；短任务批量调用后折算单次耗时。'],
        ['随机化','固定种子打乱负载顺序；每轮交错随机运行各版本，减少顺序与温度漂移影响。'],
        ['统计','每配置报告中位数、IQR、最小/最大值；跨负载采用配对加速比的几何平均，不混合不同规模的绝对耗时。'],
        ['CPU 时间','同时记录进程 CPU 时间/墙钟时间，用于观察等效占用核数；短窗口仍受系统计时粒度影响。'],
        ['完整流程','三张灰度 4K PNG，K=15；读取/转浮点、配置与分配、滤波、量化/PNG编码与写出全部计入。']],
        [29*mm,145*mm])
    sub('参数选择与干扰控制')
    add(f'条带高度只在独立的种子固定 1024×1024 合成图、K=7、单线程条件下校准，候选值为 16/32/64/128/256，按中位耗时选择 {tune["selected_tile"]} 行，然后冻结用于正式照片实验。')
    add('磁盘实验使用操作系统热文件缓存与普通缓冲写，不执行 fsync，也不代表冷盘或持久化落盘延迟。原图内容在不同尺寸之间不独立，本实验研究的是尺寸扩展；笔记本热状态、后台任务与线程运行库均可能引入波动。','small')
    page()

    # 5: correctness.
    heading(4,'正确性验证')
    correct=read('correctness.csv')
    names=list(dict.fromkeys(x['version'] for x in correct))
    table(['版本','小规模检查数','最大绝对误差','全部通过'],[
        [v,str(sum(x['version']==v for x in correct)),
         f'{max(float(x["max_abs_error"]) for x in correct if x["version"]==v):.3e}',
         '是' if all(x['passed']=='True' for x in correct if x['version']==v) else '否'] for v in names],
        [38*mm,42*mm,54*mm,40*mm])
    sub('独立参考与容限')
    add('小规模参考实现采用 NumPy float64，直接进行二维卷积，使用一维 float32 系数的双精度乘积。它不调用待测 C++ 代码或 OpenCV。固定验收规则为：\nabs(output-reference) <= 2e-5 + 2e-5 * abs(reference)。\n该容限在实验前设定，覆盖浮点累加次序与系数乘积舍入差异。')
    add('检查覆盖 1×1、单行、单列、图片小于滤波核、非整齐尺寸、跨条带尺寸、随机输入、常量图、全零图、脉冲图，以及 1/2/4/8 线程。每次运行失败都会使脚本立即停止。')
    sub('正式大图验证')
    add(f'正式计时前，各版本输出分别对照单线程 OpenCV GaussianBlur。共执行 {data["large_correctness_checks"]} 项大图检查，全部通过，最大绝对误差为 {data["large_max_error"]:.3e}。这些检查覆盖所有正式图片、尺寸、核大小和版本配置。')
    sub('证据的范围')
    add('实数域可分离性推导解释算法等价，线程输出行互不重叠解释并行实现的设计。有限样本数值校验提供运行证据；本项目没有使用定理证明器或 SMT 求解器，因此不声称完成了形式化验证。')
    add('原始证据：results/correctness.csv、correctness.json、large_correctness.csv。为避免编译器改变数值语义，所有自写版本均禁用 fast-math 和浮点乘加收缩。','small')
    page()

    # 6: performance.
    heading(5,'计算性能结果')
    figure('01_filter_time','图 1. 代表性 coffee 负载的中位计算耗时；纵轴为对数尺度。')
    table(['版本','中位 ms','IQR ms','相对 V0','MPixel/s'],[
        [v,fmt(rep[v]['median_ms']),f'{fmt(rep[v]["q25_ms"])} - {fmt(rep[v]["q75_ms"])}',
         fmt(rep[v]['speedup_vs_V0'])+'×',fmt(rep[v]['mpx_per_second'])] for v in rep],
        [25*mm,30*mm,49*mm,34*mm,36*mm])
    sub('跨负载结论')
    add(f'全部 {data["compute_cases"]} 个负载的配对几何平均加速：V1 为 {overall["V1"]:.2f} 倍，V1S 为 {overall["V1S"]:.2f} 倍，V2 为 {overall["V2"]:.2f} 倍，V3 为 {overall["V3"]:.2f} 倍。所有数字都相对于相同优化编译的 V0。')
    add('V0 是教学型常规二维实现，不能代表工业库的最优起点。因此，大幅超过 V0 说明优化路径有效，不能直接推导出超过成熟库或具有同等生产价值。原始逐轮数据和每配置分位数已保留。','small')
    page()

    # 7: attribution.
    heading(6,'优化收益归因与负载差异')
    figure('02_speedup','图 2. 按滤波核分组，对三张图和三个分辨率的配对加速比取几何平均。')
    table(['受控比较','隔离的变化','几何平均收益'],[
        ['V0 → V1','算法可分离性',f'{increment["V0_to_V1"]:.2f}×'],
        ['V1 → V1S','连续访存与 SIMD 循环',f'{increment["V1_to_V1S"]:.2f}×'],
        ['V1S → V2','条带中间缓冲（含 halo 重算）',f'{tiled_delta:.2f}×'],
        ['V2 → V3',f'{measured_threads} 线程并行',f'{increment["V2_to_V3"]:.2f}×']],
        [34*mm,99*mm,41*mm])
    add('算法的理论工作量比随 K 增大而增大；运行时还叠加了访存方式与向量化差异。不能把总加速全部归因于计算量减少。V1S 是为此增加的中间消融版本。')
    if tiled_delta>=1:
        add(f'条带缓冲在本次完整矩阵上相对 V1S 的平均收益为 {tiled_delta:.2f} 倍。该收益小于主算法与循环/SIMD改动，说明继续优化必须考虑工作区容量、halo 重算和访问模式的折中。')
    else:
        add(f'条带缓冲相对 V1S 的几何平均收益仅 {tiled_delta:.2f} 倍，即整体变慢。此结果保留为负面证据：减少工作区容量并不保证更快，halo 重算和额外循环可能抵消收益。')
    add('这里的“连续访存与 SIMD”是组合改动，不能进一步分离二者各自贡献。没有硬件缓存计数器数据，报告不把收益解释为已证实的缓存命中率提升。','small')
    page()

    # 8: tile selection, working sets.
    heading(7,'条带参数与工作区')
    figure('05_tuning','图 3. 独立合成校准图上的条带选择；选择后固定，不对每个正式负载单独挑最优值。')
    b=tune['selected_tile'];w=3840;h=2160;k=15
    full=w*h*4/2**20;tile=w*(min(b,h)+k-1)*4/2**20
    table(['4K / K=15 工作区','额外 float32 中间数组容量'],[
        ['V0','基本无中间图（不计共同输入/输出）'],['V1 / V1S',f'{full:.2f} MiB，整幅中间图'],
        ['V2',f'{tile:.2f} MiB，单条带缓冲'],['V3',f'{tile*measured_threads:.2f} MiB，{measured_threads} 份线程私有缓冲']],
        [75*mm,99*mm])
    add('容量公式：完整中间图为 W*H*4 字节；单线程条带为 W*(min(tile,H)+K-1)*4 字节。V3 再乘实际配置的线程数。输入与输出数组对各版本相同，不计入此额外容量比较。')
    add('条带越小，额外中间存储越少，但相邻条带会重复计算更多 halo 行；条带越大，重复计算比例更低，却增大中间工作区。单个配置下的最优值不能推断为所有 CPU、图像尺寸、滤波核与线程数的通用最优值。')
    add('编译器向量化证据保存在 build/vectorization.txt。该日志能证明编译器生成了向量循环；它不能证明运行时一定由缓存瓶颈转为计算瓶颈，也不能代替 PMU 数据。','small')
    page()

    # 9: scaling.
    heading(8,'多核扩展与 CPU 占用')
    figure('03_scaling','图 4. 固定 coffee 4K、15×15 滤波核，比较同一条带实现的线程扩展性。')
    table(['线程数','中位 ms','相对 1T','并行效率','等效占用核数'],[
        [str(x['threads']),fmt(x['median_ms']),fmt(x['speedup_vs_1T'])+'×',
         fmt(x['parallel_efficiency']*100,1)+'%',fmt(x['cpu_equivalents'])] for x in data['scaling']],
        [26*mm,35*mm,35*mm,36*mm,42*mm])
    add('等效占用核数定义为进程 CPU 时间 / 墙钟时间；一段时间内多个线程同时占用处理器时，该值可大于 1。该指标受操作系统计时分辨率和线程同步影响，只作辅助诊断。')
    add(f'环境记录显示，本机有 {env["physical_cores"]} 个物理核和 {env["logical_cpus"]} 个逻辑处理器。实验采用系统默认调度，线程的实际分配由操作系统决定。同步、条带数量、访存和频率变化都可能影响扩展。主比较请求 {measured_threads} 线程，扩展实验另外扫描线程数。')
    best=min(data['scaling'],key=lambda x:x['median_ms'])
    add(f'该固定负载下，实测最低中位耗时出现在 {best["threads"]} 线程，为 {best["median_ms"]:.2f} ms；这属于本机该场景的观察，不代表其他场景都应采用相同线程数。')
    page()

    # 10: end-to-end.
    heading(9,'完整图片处理流程')
    figure('04_pipeline','图 5. 三张灰度 4K PNG 的批处理；各阶段分别取中位数，堆叠和可能略异于总耗时中位数。')
    table(['版本','总中位 ms','滤波中位 ms','相对 V0','总耗时 IQR ms'],[
        [v,fmt(x['median_ms']),fmt(x['compute_ms']),fmt(x['speedup_vs_V0'])+'×',
         f'{fmt(x["q25_ms"])} - {fmt(x["q75_ms"])}'] for v,x in pipeline.items()],
        [27*mm,35*mm,38*mm,29*mm,45*mm])
    f=pipeline['V0']['compute_ms']/pipeline['V0']['median_ms']
    ceiling=1/max(1-f,1e-9)
    add(f'基线流程中，滤波约占 {100*f:.1f}% 的墙钟时间。若仅把滤波耗时降到零且其他阶段不变，Amdahl 估算的端到端上限约为 {ceiling:.2f} 倍。实际 V3 的完整流程收益为 {pipeline["V3"]["speedup_vs_V0"]:.2f} 倍，需与图像解码、浮点转换、量化和 PNG 编码一起解读。')
    base_rate = 3000 / pipeline['V0']['median_ms']
    optimized_rate = 3000 / pipeline['V3']['median_ms']
    add(f'按三张图除以批次中位耗时换算，处理速率从 {base_rate:.2f} 张/秒提升至 {optimized_rate:.2f} 张/秒。')
    add('这里包括正常缓存下的 PNG 文件读取与缓冲写出，未强制磁盘同步；数据准备、进程启动和 Python 模块导入不计入批次。该指标适用于本项目的持续批处理流程，不代表任意应用的端到端延迟。','small')
    page()

    # 11: related work + limitations.
    heading(10,'成熟实现对比与局限')
    sub('OpenCV 对照')
    ratio1=overall['V3']/overall['OpenCV_1'];ratio4=overall['V3']/overall['OpenCV_4']
    add(f'OpenCV GaussianBlur 使用同一 float32 灰度输入、sigma、核大小和复制边界，分别请求 1 与 {measured_threads} 线程。实测 OpenCV 单线程相对 V0 的几何平均加速为 {overall["OpenCV_1"]:.2f} 倍，多线程为 {overall["OpenCV_4"]:.2f} 倍。')
    add(f'将“OpenCV 耗时 / V3 耗时”作为比值，单线程对照为 {ratio1:.2f}，多线程对照为 {ratio4:.2f}；大于 1 表示 V3 更快，小于 1 表示 OpenCV 更快。报告保留库实现更快或更慢的真实结果。')
    add('OpenCV 提供 GaussianBlur、getGaussianKernel 和 sepFilter2D 等接口，说明可分离滤波属于已有技术。本项目贡献是组织本机可复现实验、分层消融和边界/并行验证，不声称提出新的滤波算法。[2]')
    sub('可归因范围与外部有效性')
    for text in [
      '负载范围：只有灰度 float32 高斯滤波；未覆盖彩色交错通道、视频解码、GPU、其他边界规则或图像质量评估任务。',
      '数据规模：三张真实照片经过缩放，图片内容样本较少；高分辨率实验是尺寸扫描，并非原生高分辨率数据集验证。',
      '实现范围：V1S 同时改变循环组织和 SIMD，二者贡献未单独拆分；V2 存在 halo 重算开销。',
      '平台范围：仅一台笔记本；未锁频或隔离后台负载，没有跨机器、跨编译器验证，也没有采集 PMU 或内核调用栈。',
      '统计范围：重复测量与 IQR 描述本次波动，未进行总体显著性检验，结果不能直接外推到所有硬件和业务。']:
        add(text)
    sub('后续可验证方向')
    add('在本机证据基础上，可进一步拆分纯 SIMD 与纯循环交换收益，采集 PMU 缓存/带宽指标，测试原生高分辨率彩色图，并在受控电源和第二台机器上重复。正式完成范围以本报告及原始数据为准。')
    page()

    # 12: reproduction and references.
    heading(11,'复现、材料与参考资料')
    sub('Windows 一键执行')
    add('需要 Python 3.12、网络连接（首次安装依赖/工具链），以及能解压 7z 的 Windows tar。先解压完整项目，保存已有结果副本，再运行：')
    add('powershell -ExecutionPolicy Bypass -File .\\run_all.ps1\n# Smoke check: add -Profile quick','code')
    add('脚本创建项目内 .venv，按 requirements.txt 安装固定版本；探测 OpenMP 编译器，必要时下载并校验官方便携 w64devkit 2.11.0；核验原图，重新编译，依次运行正确性、校准、性能、汇总和报告生成。重跑将更新本地 results/、figures/ 和报告。')
    sub('逐步运行')
    add('python scripts/run.py --stage prepare\npython scripts/run.py --stage validate --compiler PATH_TO_GXX\npython scripts/run.py --stage bench --skip-build --profile full\npython scripts/run.py --stage summarize\npython scripts/run.py --stage report','code')
    add('Linux 可执行 bash run_all.sh full，前提为 Python 3.12、venv 与支持 OpenMP 的 GCC；该入口提供跨平台代码路径，本次正式性能结果仅在 Windows 上取得。中文 PDF 生成优先读取系统中文字体，Windows 使用宋体/黑体；字体不可用时退回 STSong。','small')
    sub('可追溯材料与 AI 辅助')
    if experiment_dir is not None:
        add(f'本报告的逐轮计时、环境和图表来自实验归档 {experiment.name}。生成报告直接读取这组记录。')
    add('逐轮 CSV、环境配置、向量化日志及输入哈希随仓库提供。AI_USAGE.txt 说明 AI 在方案、代码、分析和文档中的辅助用途。复现实验不依赖 AI 服务。')
    sub('参考资料')
    references=[
      '[1] 郭健美：《L8 系统优化的两个案例》，第 48-49 页：性能工程方法与课程项目要求。',
      '[2] OpenCV, Image Filtering API：\nhttps://docs.opencv.org/4.13.0/d4/d86/group__imgproc__filter.html',
      '[3] OpenMP, Worksharing-Loop Constructs：\nhttps://www.openmp.org/spec-html/5.2/openmpse66.html',
      '[4] scikit-image, data documentation / v0.25.2 source：\nhttps://scikit-image.org/docs/0.25.x/api/skimage.data.html',
      '[5] w64devkit 2.11.0 official release：\nhttps://github.com/skeeto/w64devkit/releases/tag/v2.11.0']
    for text in references:add(text,'small')

    path=experiment/'report/实验报告.pdf';path.parent.mkdir(exist_ok=True)
    def decorate(canvas,doc):
        canvas.saveState();w,h=A4
        canvas.setStrokeColor(colors.HexColor('#d8e2eb'));canvas.line(18*mm,h-16*mm,w-18*mm,h-16*mm)
        canvas.setFont(head,8);canvas.setFillColor(GRAY)
        canvas.drawString(18*mm,h-12*mm,'系统优化课程项目 / 可复现实验')
        canvas.setFont(body,8);canvas.drawString(18*mm,12*mm,'CPU 高斯模糊 · 实测数据与分层优化')
        canvas.drawRightString(w-18*mm,12*mm,str(doc.page));canvas.restoreState()
    doc=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,
        topMargin=23*mm,bottomMargin=21*mm,title='面向批量图像预处理的 CPU 高斯模糊性能优化',
        author='课程项目实验材料',subject='测量、分析、优化与验证；完整代码与实验数据随包提供')
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    # Machine-readable section text supports review without re-extracting the PDF.
    (experiment/'report/report_metrics.json').write_text(json.dumps(dict(
        headline_geomean=overall['V3'],representative_speedup=rep['V3']['speedup_vs_V0'],
        pipeline_speedup=pipeline['V3']['speedup_vs_V0'],profile=env['profile']),indent=2),encoding='utf-8')
    print('Report:',path,flush=True)
    return path

if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Build a PDF from recorded benchmark results.')
    parser.add_argument('--experiment-dir', type=Path, help='Read results and figures from this experiment directory.')
    make_report(parser.parse_args().experiment_dir)
