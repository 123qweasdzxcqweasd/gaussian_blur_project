"""Reproducible experiment driver. See README_使用说明.txt before running."""
from __future__ import annotations
import argparse
import csv
import ctypes as ct
import datetime as dt
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
import urllib.request

os.environ.setdefault('OMP_DYNAMIC','FALSE')
os.environ.setdefault('OMP_WAIT_POLICY','PASSIVE')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')

import cv2
import numpy as np
from PIL import Image, ImageOps
import psutil
from build import ROOT, build

RESULTS=ROOT/'results'
NAMES=['coffee','chelsea','astronaut']
SIZES={'1080p':(1920,1080),'1440p':(2560,1440),'2160p':(3840,2160)}
LICENSES={'coffee':'CC0, Rachel Michetti','chelsea':'CC0, Stefan van der Walt',
          'astronaut':'NASA Eileen Collins image; no known copyright restrictions (scikit-image documentation)'}
ABS_TOL=2e-5
REL_TOL=2e-5

def dump(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_csv(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def prepare(work):
    records=[]
    for name in NAMES:
        url=f'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.25.2/skimage/data/{name}.png'
        path=ROOT/'data/originals'/f'{name}.png'
        if not path.exists():
            print('Downloading',name,flush=True)
            with urllib.request.urlopen(url,timeout=60) as resp: path.write_bytes(resp.read())
        with Image.open(path) as image:
            image.load()
            original_size=image.size
            for label,size in SIZES.items():
                target=work/'inputs'/f'{name}_{label}.png'
                target.parent.mkdir(parents=True,exist_ok=True)
                # Deliberate scale sweep from real images; these are NOT native 4K photographs.
                gray=ImageOps.fit(image.convert('L'),size,method=Image.Resampling.LANCZOS)
                gray.save(target,compress_level=1)
                records.append(dict(image=name,size=label,width=size[0],height=size[1],
                    original_size=list(original_size),original_sha256=sha(path),
                    prepared_sha256=sha(target),file=target.name,source=url,license=LICENSES[name]))
    dump(ROOT/'data/manifest.json',dict(source_tag='scikit-image v0.25.2',
         source_documentation='https://scikit-image.org/docs/0.25.x/api/skimage.data.html',
         preprocessing='Pillow L conversion, center crop + Lanczos resize; PNG compress_level=1',images=records))
    return records

def kernel(k):
    sigma=k/6.0
    x=np.arange(k,dtype=np.float64)-k//2
    g=np.exp(-x*x/(2*sigma*sigma));g/=g.sum()
    g=np.ascontiguousarray(g,dtype=np.float32)
    return g,np.ascontiguousarray(np.outer(g,g),dtype=np.float32)

class Native:
    def __init__(self):
        self.handles=[]
        if os.name=='nt':
            metadata=json.loads((ROOT/'build/build.json').read_text(encoding='utf-8'))
            compiler_bin=Path(metadata['command'][0]).parent
            for folder in [ROOT/'build',compiler_bin]:
                if folder.is_dir(): self.handles.append(os.add_dll_directory(str(folder)))
        self.lib=ct.CDLL(str(ROOT/'build'/('gaussian.dll' if os.name=='nt' else 'libgaussian.so')))
        ptr=np.ctypeslib.ndpointer(dtype=np.float32,flags='C_CONTIGUOUS')
        self.lib.gb_run.argtypes=[ptr,ptr,ptr,ct.c_int,ct.c_int,ptr,ptr,
                                 ct.c_int,ct.c_int,ct.c_int,ct.c_int]
        self.lib.gb_run.restype=ct.c_int
        self.lib.gb_workspace_floats.argtypes=[ct.c_int]*6
        self.lib.gb_workspace_floats.restype=ct.c_size_t

    def task(self,src,k,variant,threads=1,tile=64):
        g,g2=kernel(k);h,w=src.shape
        dst=np.empty_like(src)
        n=self.lib.gb_workspace_floats(w,h,k,variant,threads,tile)
        workspace=np.empty(n,dtype=np.float32)
        def execute():
            status=self.lib.gb_run(src,dst,workspace,w,h,g,g2,k,variant,threads,tile)
            if status: raise RuntimeError(f'gb_run returned {status}')
            return dst
        return execute,int(workspace.nbytes)

def reference64(src,g):
    r=len(g)//2
    padded=np.pad(src.astype(np.float64),((r,r),(r,r)),mode='edge')
    h,w=src.shape
    out=np.zeros((h,w),np.float64)
    for j in range(len(g)):
        for i in range(len(g)):
            out+=float(g[j])*float(g[i])*padded[j:j+h,i:i+w]
    return out

def validate(native):
    rng=np.random.default_rng(20261117)
    cases=[]
    for h,w in [(1,1),(1,17),(17,1),(2,3),(9,13),(65,67),(131,157)]:
        cases.append((f'random_{h}x{w}',rng.random((h,w),dtype=np.float32)))
    cases += [('constant',np.full((19,23),0.37,np.float32)),
              ('zeros',np.zeros((19,23),np.float32)),
              ('impulse',np.pad(np.ones((1,1),np.float32),((8,8),(9,9))))]
    rows=[]
    for name,src in cases:
        for k in [3,7,15]:
            g,_=kernel(k);ref=reference64(src,g)
            variants=[('V0',0,1),('V1',1,1),('V1S',4,1),('V2',2,1),
                      ('V3_t2',3,2),('V3_t4',3,4),('V3_t8',3,8)]
            for label,v,t in variants:
                execute,_=native.task(src,k,v,t,tile=16)
                got=execute().copy()
                err=np.abs(got-ref)
                ok=bool(np.isfinite(got).all() and np.all(err<=ABS_TOL+REL_TOL*np.abs(ref)))
                rows.append(dict(case=name,kernel=k,version=label,max_abs_error=float(err.max()),
                                 rmse=float(np.sqrt(np.mean(err**2))),passed=ok))
            cv2.setNumThreads(1)
            got=cv2.GaussianBlur(src,(k,k),k/6.0,sigmaY=k/6.0,borderType=cv2.BORDER_REPLICATE)
            err=np.abs(got-ref)
            rows.append(dict(case=name,kernel=k,version='OpenCV',max_abs_error=float(err.max()),
                             rmse=float(np.sqrt(np.mean(err**2))),
                             passed=bool(np.all(err<=ABS_TOL+REL_TOL*np.abs(ref)))))
    write_csv(RESULTS/'correctness.csv',rows)
    summary=dict(checks=len(rows),passed=sum(r['passed'] for r in rows),
        max_abs_error=max(r['max_abs_error'] for r in rows),abs_tol=ABS_TOL,rel_tol=REL_TOL,
        reference='Independent NumPy float64 direct convolution of float32 1D coefficients',
        scope='Small arrays, odd sizes, stripes/halos, images smaller than kernel, 1/2/4/8 threads')
    dump(RESULTS/'correctness.json',summary)
    if not all(r['passed'] for r in rows): raise AssertionError('Correctness validation failed')
    print('Correctness:',summary,flush=True)

def median(values): return float(np.median(values))

def tune(native,profile):
    # Fixed synthetic calibration image, separate from the reported photographs.
    src=np.random.default_rng(1949).random((1024,1024),dtype=np.float32)
    rows=[];rng=random.Random(1201)
    tiles=[16,32,64,128,256]
    tasks={b:native.task(src,7,2,1,b)[0] for b in tiles}
    for f in tasks.values(): f();f()
    for rep in range(7 if profile=='full' else 3):
        order=tiles[:];rng.shuffle(order)
        for b in order:
            start=time.perf_counter_ns()
            for _ in range(4): tasks[b]()
            elapsed=(time.perf_counter_ns()-start)/4e6
            rows.append(dict(repeat=rep,tile=b,ms=elapsed))
    best=min(tiles,key=lambda b:median([r['ms'] for r in rows if r['tile']==b]))
    write_csv(RESULTS/'tuning.csv',rows)
    dump(RESULTS/'tuning.json',dict(selected_tile=best,calibration='seed=1949, 1024x1024 float32, k=7, single thread',
        policy='Lowest median among 16/32/64/128/256; fixed before photographic benchmarks',
        medians_ms={str(b):median([r['ms'] for r in rows if r['tile']==b]) for b in tiles}))
    print('Selected tile:',best,flush=True)
    return best

def version_specs(physical=4):
    t=min(4,physical)
    return [('V0',0,1),('V1',1,1),('V1S',4,1),('V2',2,1),('V3',3,t),
            ('OpenCV_1',-1,1),('OpenCV_4',-1,t)]

def make_task(native,src,k,spec,tile):
    label,version,threads=spec
    if version>=0: return native.task(src,k,version,threads,tile)
    dst=np.empty_like(src)
    def execute():
        cv2.GaussianBlur(src,(k,k),k/6.0,dst=dst,sigmaY=k/6.0,borderType=cv2.BORDER_REPLICATE)
        return dst
    return execute,None

def configure(spec):
    # OpenCV configuration is outside the measured filtering interval.
    if spec[1]<0: cv2.setNumThreads(spec[2])

def measured(execute,iterations):
    cpu0=time.process_time_ns();t0=time.perf_counter_ns()
    for _ in range(iterations): execute()
    wall=(time.perf_counter_ns()-t0)/1e6
    cpu=(time.process_time_ns()-cpu0)/1e6
    return wall/iterations,cpu/iterations,wall,cpu

def benchmark(native,work,records,tile,profile,physical):
    repeats=10 if profile=='full' else 3
    target_ms=40.0 if profile=='full' else 12.0
    specs=version_specs(physical);rng=random.Random(20261117)
    groups=[(r,k) for r in records for k in [3,7,15]]
    if profile=='quick': groups=[(r,k) for r,k in groups if r['image']=='coffee' and r['size']=='1080p']
    rng.shuffle(groups)
    path=RESULTS/'timings.csv'
    rows=[];large_errors=[]
    for group,(record,k) in enumerate(groups):
        with Image.open(work/'inputs'/record['file']) as image:
            src=np.ascontiguousarray(np.array(image,dtype=np.float32)/255.0)
        tasks={};inner={};scratch={}
        cv2.setNumThreads(1)
        ref=cv2.GaussianBlur(src,(k,k),k/6.0,sigmaY=k/6.0,borderType=cv2.BORDER_REPLICATE)
        for spec in specs:
            configure(spec)
            task,n=make_task(native,src,k,spec,tile)
            got=task();task()
            err=np.abs(got-ref)
            ok=bool(np.isfinite(got).all() and np.all(err<=ABS_TOL+REL_TOL*np.abs(ref)))
            large_errors.append(dict(image=record['image'],size=record['size'],kernel=k,
                version=spec[0],max_abs_error=float(err.max()),passed=ok))
            if not ok: raise AssertionError('Large-image validation failed')
            probe=measured(task,1)[0]
            inner[spec[0]]=max(1,min(50,math.ceil(target_ms/max(probe,.001))))
            tasks[spec[0]]=task;scratch[spec[0]]=n
        for rep in range(repeats):
            order=specs[:];rng.shuffle(order)
            for order_index,spec in enumerate(order):
                configure(spec)
                task=tasks[spec[0]]
                task() # warm after configuration switch; not recorded
                ms,cpu_ms,batch_ms,batch_cpu_ms=measured(task,inner[spec[0]])
                rows.append(dict(image=record['image'],size=record['size'],width=record['width'],
                    height=record['height'],kernel=k,sigma=k/6.0,version=spec[0],threads=spec[2],
                    tile=tile if spec[1] in (2,3) else 0,repeat=rep,order=order_index,
                    inner_iterations=inner[spec[0]],ms=ms,cpu_ms=cpu_ms,batch_ms=batch_ms,
                    batch_cpu_ms=batch_cpu_ms,scratch_bytes=scratch[spec[0]],
                    unix_time=time.time(),system_cpu_percent=psutil.cpu_percent(None)))
        write_csv(path,rows)
        write_csv(RESULTS/'large_correctness.csv',large_errors)
        print(f'Compute groups {group+1}/{len(groups)}: {record["image"]} {record["size"]} k={k}',flush=True)
    return rows

def scaling(native,work,tile,profile):
    with Image.open(work/'inputs/coffee_2160p.png') as image:
        src=np.ascontiguousarray(np.array(image,dtype=np.float32)/255.0)
    counts=sorted(set(t for t in [1,2,4,8] if t<=psutil.cpu_count()))
    tasks={t:native.task(src,15,3,t,tile)[0] for t in counts}
    rows=[];rng=random.Random(37)
    for task in tasks.values():task();task()
    for rep in range(10 if profile=='full' else 3):
        order=counts[:];rng.shuffle(order)
        for t in order:
            tasks[t]()
            ms,cpu_ms,bw,bc=measured(tasks[t],3)
            rows.append(dict(threads=t,repeat=rep,ms=ms,cpu_ms=cpu_ms,batch_ms=bw,batch_cpu_ms=bc))
    write_csv(RESULTS/'scaling.csv',rows)
    print('Thread scaling complete',flush=True)

def end_to_end(native,work,records,tile,profile,physical):
    chosen=[r for r in records if r['size']=='2160p']
    specs=[s for s in version_specs(physical) if s[0] in ['V0','V1','V2','V3','OpenCV_1','OpenCV_4']]
    output=work/'pipeline_output';output.mkdir(exist_ok=True)
    rng=random.Random(1926);rows=[]
    def pipeline(spec,rep):
        configure(spec)
        begin=time.perf_counter_ns();decode=allocation=compute=encode=0.0
        for rec in chosen:
            start=time.perf_counter_ns()
            with Image.open(work/'inputs'/rec['file']) as image:
                src=np.ascontiguousarray(np.array(image.convert('L'),dtype=np.float32)/255.0)
            decode+=(time.perf_counter_ns()-start)/1e6
            start=time.perf_counter_ns()
            task,_=make_task(native,src,15,spec,tile)
            allocation+=(time.perf_counter_ns()-start)/1e6
            start=time.perf_counter_ns();got=task()
            compute+=(time.perf_counter_ns()-start)/1e6
            start=time.perf_counter_ns()
            quantized=np.clip(np.rint(got*255.0),0,255).astype(np.uint8)
            Image.fromarray(quantized).save(output/(rec['image']+'.png'),compress_level=1)
            encode+=(time.perf_counter_ns()-start)/1e6
        total=(time.perf_counter_ns()-begin)/1e6
        return dict(version=spec[0],threads=spec[2],repeat=rep,images=len(chosen),
                    size='2160p',kernel=15,decode_ms=decode,allocation_ms=allocation,
                    compute_ms=compute,encode_ms=encode,total_ms=total,
                    unaccounted_ms=total-decode-allocation-compute-encode)
    for spec in specs:pipeline(spec,-1)
    for rep in range(10 if profile=='full' else 3):
        order=specs[:];rng.shuffle(order)
        for spec in order:rows.append(pipeline(spec,rep))
        write_csv(RESULTS/'pipeline.csv',rows)
        print(f'End-to-end repeats {rep+1}/{10 if profile=="full" else 3}',flush=True)
    # Save visible demonstration images; do not redistribute generated 4K copies.
    preview=ROOT/'figures'
    preview.mkdir(parents=True,exist_ok=True)
    for rec in chosen:
        with Image.open(output/(rec['image']+'.png')) as image:
            image.thumbnail((640,360));image.save(preview/(rec['image']+'_blurred.png'))

def environment(profile,tile):
    packages=['numpy','Pillow','opencv-python-headless','matplotlib','psutil','reportlab','pypdf']
    versions={n:importlib.metadata.version(n) for n in packages}
    (ROOT/'requirements.txt').write_text('\n'.join(f'{k}=={v}' for k,v in versions.items())+'\n',encoding='utf-8')
    cpu=platform.processor()
    if os.name=='nt':
        try:
            cpu=subprocess.check_output(['powershell','-NoProfile','-Command',
                '(Get-CimInstance Win32_Processor).Name'],text=True).strip()
        except (OSError,subprocess.CalledProcessError):pass
    metadata=dict(timestamp=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(),
        timezone='Asia/Shanghai',platform=platform.platform(),cpu=cpu,
        physical_cores=psutil.cpu_count(logical=False),logical_cpus=psutil.cpu_count(),
        ram_bytes=psutil.virtual_memory().total,python=sys.version,packages=versions,
        compiler=json.loads((ROOT/'build/build.json').read_text(encoding='utf-8')),
        profile=profile,tile=tile,compute_repeats=10 if profile=='full' else 3,
        warmup_calls=2,random_seed=20261117,border='replicate',input='float32 grayscale [0,1]',
        kernel_rule='odd k in 3,7,15; sigma=k/6; normalized float32 1D Gaussian',
        omp_dynamic=os.environ['OMP_DYNAMIC'],omp_wait_policy=os.environ['OMP_WAIT_POLICY'],
        affinity='Default OS scheduling; no forced core binding or governor changes',
        host_power='Power/frequency/thermal state not controlled; record variability rather than assume fixed clocks',
        process_affinity=psutil.Process().cpu_affinity() if hasattr(psutil.Process(),'cpu_affinity') else None,
        pmu_counters='Not collected; compiler vectorization evidence and working-set calculation only',
        disk_policy='Warm OS file cache, normal buffered PNG writes; no fsync, not durable storage latency',
        source_hashes={str(p.relative_to(ROOT)):sha(p) for p in [ROOT/'src/gaussian.cpp',ROOT/'scripts/run.py',ROOT/'scripts/build.py']})
    dump(RESULTS/'environment.json',metadata)
    (RESULTS/'opencv_build.txt').write_text(cv2.getBuildInformation(),encoding='utf-8')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',choices=['all','prepare','validate','bench','summarize','report'],default='all')
    p.add_argument('--profile',choices=['full','quick'],default='full')
    p.add_argument('--work-dir',type=Path,default=ROOT/'work')
    p.add_argument('--compiler');p.add_argument('--skip-build',action='store_true')
    args=p.parse_args();work=args.work_dir.resolve();work.mkdir(parents=True,exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    if args.stage in ['all','prepare']:
        records=prepare(work)
        print('Prepared',len(records),'real-image scale cases',flush=True)
    if args.stage in ['all','validate','bench']:
        if not args.skip_build:build(args.compiler)
        native=Native()
        validate(native)
    if args.stage in ['all','bench']:
        records=json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8'))['images']
        tile=tune(native,args.profile)
        environment(args.profile,tile)
        physical=psutil.cpu_count(logical=False) or 1
        benchmark(native,work,records,tile,args.profile,physical)
        scaling(native,work,tile,args.profile)
        end_to_end(native,work,records,tile,args.profile,physical)
    if args.stage in ['all','summarize']:
        from summarize import summarize
        summarize()
    if args.stage in ['all','report']:
        from make_report import make_report
        make_report()

if __name__=='__main__':main()
