"""Reduce raw measurements without hiding slowdowns; generate standalone figures."""
from pathlib import Path
import csv
import json
import math
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from build import ROOT

R=ROOT/'results';F=ROOT/'figures'
ORDER=['V0','V1','V1S','V2','V3','OpenCV_1','OpenCV_4']
LABELS={'V0':'Direct 2D','V1':'Separable','V1S':'Streaming + SIMD',
        'V2':'Tiled + SIMD','V3':'Tiled + SIMD + 4T','OpenCV_1':'OpenCV 1T','OpenCV_4':'OpenCV 4T'}
COLORS=['#9aa9bb','#516c94','#24a6a0','#168d88','#e3a238','#a38dbb','#71528f']

def read(path):
    with path.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def save_csv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def gm(xs):return float(np.exp(np.mean(np.log(xs))))

def stats(xs):
    a=np.array(xs,dtype=float)
    return dict(n=len(a),median_ms=float(np.median(a)),q25_ms=float(np.quantile(a,.25)),
                q75_ms=float(np.quantile(a,.75)),min_ms=float(a.min()),max_ms=float(a.max()),
                mean_ms=float(a.mean()),std_ms=float(a.std(ddof=1)) if len(a)>1 else 0.0)

def savefig(name):
    plt.savefig(F/(name+'.png'),dpi=180,bbox_inches='tight',facecolor='white')
    plt.savefig(F/(name+'.svg'),bbox_inches='tight',facecolor='white')
    plt.close()

def summarize():
    F.mkdir(exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.grid':True,'grid.alpha':.18,
                         'axes.axisbelow':True,'figure.figsize':(8.5,4.2)})
    raw=read(R/'timings.csv');groups=defaultdict(list)
    for row in raw:groups[(row['image'],row['size'],int(row['kernel']),row['version'])].append(row)
    out=[];lookup={}
    for key,items in groups.items():
        s=stats([x['ms'] for x in items])
        image,size,k,version=key
        cpu_ratios=[float(x['batch_cpu_ms'])/float(x['batch_ms']) for x in items]
        row=dict(image=image,size=size,kernel=k,version=version,**s,
                 mpx_per_second=int(items[0]['width'])*int(items[0]['height'])/(s['median_ms']*1000),
                 median_cpu_equivalents=float(np.median(cpu_ratios)),
                 scratch_bytes=items[0]['scratch_bytes'])
        out.append(row);lookup[key]=row
    for row in out:
        row['speedup_vs_V0']=lookup[(row['image'],row['size'],row['kernel'],'V0')]['median_ms']/row['median_ms']
        row['speedup_vs_V1']=lookup[(row['image'],row['size'],row['kernel'],'V1')]['median_ms']/row['median_ms']
    save_csv(R/'summary.csv',sorted(out,key=lambda x:(x['size'],x['kernel'],x['image'],ORDER.index(x['version']))))
    overall={v:gm([x['speedup_vs_V0'] for x in out if x['version']==v]) for v in ORDER}
    by_kernel={str(k):{v:gm([x['speedup_vs_V0'] for x in out if x['version']==v and x['kernel']==k]) for v in ORDER}
               for k in [3,7,15]}
    pipe=read(R/'pipeline.csv');pout=[]
    for version in [v for v in ORDER if any(x['version']==v for x in pipe)]:
        rows=[x for x in pipe if x['version']==version]
        pout.append(dict(version=version,**stats([x['total_ms'] for x in rows]),
            **{stage:float(np.median([float(x[stage]) for x in rows])) for stage in
               ['decode_ms','allocation_ms','compute_ms','encode_ms','unaccounted_ms']}))
    pbase=next(x for x in pout if x['version']=='V0')['median_ms']
    for row in pout:row['speedup_vs_V0']=pbase/row['median_ms']
    save_csv(R/'pipeline_summary.csv',pout)
    sraw=read(R/'scaling.csv');sout=[]
    for t in sorted(set(int(x['threads']) for x in sraw)):
        rows=[x for x in sraw if int(x['threads'])==t]
        sout.append(dict(threads=t,**stats([x['ms'] for x in rows]),
           cpu_equivalents=float(np.median([float(x['batch_cpu_ms'])/float(x['batch_ms']) for x in rows]))))
    for row in sout:
        row['speedup_vs_1T']=sout[0]['median_ms']/row['median_ms']
        row['parallel_efficiency']=row['speedup_vs_1T']/row['threads']
    save_csv(R/'scaling_summary.csv',sout)
    representative=[lookup[('coffee','2160p',15,v)] for v in ORDER if ('coffee','2160p',15,v) in lookup]
    if not representative:representative=[lookup[('coffee','1080p',15,v)] for v in ORDER]
    pair_gm={}
    for before,after in [('V0','V1'),('V1','V1S'),('V1S','V2'),('V2','V3')]:
        pair_gm[f'{before}_to_{after}']=gm([lookup[(x['image'],x['size'],x['kernel'],before)]['median_ms']/x['median_ms']
                                          for x in out if x['version']==after])
    summary=dict(compute_rows=len(raw),compute_cases=len(groups)//len(ORDER),
        compute_groups=len(groups),overall_geomean_speedup=overall,
        by_kernel_geomean_speedup=by_kernel,incremental_geomean=pair_gm,
        representative=representative,pipeline=pout,scaling=sout,
        correctness=json.loads((R/'correctness.json').read_text(encoding='utf-8')),
        large_correctness_checks=len(read(R/'large_correctness.csv')),
        large_max_error=max(float(x['max_abs_error']) for x in read(R/'large_correctness.csv')),
        all_large_passed=all(x['passed']=='True' for x in read(R/'large_correctness.csv')),
        geometric_mean_rule='Geometric mean of paired per-case median ratios; no pooling of unlike workloads',
        pipeline_scope='3 resized grayscale 4K PNGs, k=15, buffered warm-cache read/filter/PNG output')
    (R/'findings.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')

    fig,ax=plt.subplots(figsize=(8.5,4.1))
    vals=[x['median_ms'] for x in representative]
    ax.bar(np.arange(len(vals)),vals,color=COLORS)
    ax.set_xticks(np.arange(len(vals)),[x['version'] for x in representative])
    ax.set_yscale('log');ax.set_ylabel('Median filter time (ms, log scale)')
    dimensions='3840 x 2160' if representative[0]['size']=='2160p' else '1920 x 1080'
    ax.set_title(f'Coffee | {dimensions} | 15 x 15 Gaussian')
    for i,v in enumerate(vals):ax.text(i,v*1.12,f'{v:.2f}',ha='center',fontsize=9)
    ax.set_ylim(min(vals)*.6,max(vals)*1.8)
    fig.tight_layout();savefig('01_filter_time')

    fig,ax=plt.subplots(figsize=(8.5,4.2));x=np.arange(3);width=.14
    for j,v in enumerate(['V1','V1S','V2','V3','OpenCV_1','OpenCV_4']):
        ax.bar(x+(j-2.5)*width,[by_kernel[str(k)][v] for k in [3,7,15]],width,
               label=v,color=COLORS[j+1])
    ax.set_xticks(x,['3 x 3','7 x 7','15 x 15']);ax.set_xlabel('Kernel size')
    image_count=len(set(row['image'] for row in out));resolution_count=len(set(row['size'] for row in out))
    ax.set_ylabel('Geometric mean speedup vs V0')
    ax.set_title(f'Paired ratios across {image_count} image(s) and {resolution_count} resolution(s)')
    ax.legend(ncols=3,frameon=False,fontsize=9);fig.tight_layout();savefig('02_speedup')

    fig,ax=plt.subplots(figsize=(8.5,4.1))
    threads=[x['threads'] for x in sout]
    ax.plot(threads,[x['speedup_vs_1T'] for x in sout],'o-',color='#168d88',lw=2,label='Measured')
    ax.plot(threads,threads,'--',color='#9aa9bb',label='Ideal')
    ax.set_xticks(threads);ax.set_xlabel('OpenMP threads');ax.set_ylabel('Speedup vs 1 thread')
    ax.set_title('Thread scaling | Coffee 4K | 15 x 15 | tiled SIMD')
    ax.legend(frameon=False);fig.tight_layout();savefig('03_scaling')

    fig,ax=plt.subplots(figsize=(8.5,4.4));bottom=np.zeros(len(pout))
    for key,label,color in [('decode_ms','Decode + float conversion','#9aa9bb'),
                            ('allocation_ms','Kernel + buffers','#516c94'),
                            ('compute_ms','Filtering','#168d88'),('encode_ms','Quantize + PNG write','#e3a238')]:
        values=np.array([x[key] for x in pout]);ax.bar(range(len(pout)),values,bottom=bottom,label=label,color=color)
        bottom+=values
    ax.set_xticks(range(len(pout)),[x['version'] for x in pout]);ax.set_ylabel('Batch time (ms)')
    ax.set_title('Complete pipeline | 3 grayscale 4K PNGs | 15 x 15')
    ax.legend(frameon=False,fontsize=8,ncols=2);fig.tight_layout();savefig('04_pipeline')

    tuning=json.loads((R/'tuning.json').read_text(encoding='utf-8'))
    fig,ax=plt.subplots(figsize=(8.5,3.8))
    items=tuning['medians_ms'];ax.bar(range(len(items)),list(items.values()),color='#24a6a0')
    ax.set_xticks(range(len(items)),list(items));ax.set_xlabel('Output stripe height (rows)')
    ax.set_ylabel('Median filter time (ms)');ax.set_title('Separate synthetic calibration | 1024 x 1024 | 7 x 7')
    fig.tight_layout();savefig('05_tuning')
    print(json.dumps(dict(overall_geomean_speedup=overall,incremental=pair_gm,
          pipeline_speedups={x['version']:x['speedup_vs_V0'] for x in pout}),indent=2),flush=True)
    return summary

if __name__=='__main__':summarize()
