"""Process user-selected images with the measured implementation (grayscale PNG)."""
import argparse
import csv
import json
from pathlib import Path
import time
from run import Native,make_task,configure,ROOT
import numpy as np
from PIL import Image
import psutil

def main():
    p=argparse.ArgumentParser(description='Batch Gaussian blur; outputs grayscale PNG images, preserving input dimensions.')
    p.add_argument('--input',type=Path,required=True,help='Input image file or directory (non-recursive).')
    p.add_argument('--output',type=Path,required=True,help='Output directory; existing output files are rejected.')
    p.add_argument('--version',choices=['direct','separable','streaming','tiled','parallel','opencv'],default='parallel')
    p.add_argument('--kernel',type=int,default=15,help='Positive odd size, sigma=kernel/6.')
    p.add_argument('--threads',type=int,default=min(4,psutil.cpu_count(logical=False) or 1))
    p.add_argument('--tile',type=int,default=None)
    args=p.parse_args()
    if args.kernel<1 or args.kernel%2==0 or args.threads<1: p.error('Kernel must be positive and odd; threads must be positive.')
    tile=args.tile
    if tile is None:
        tune=ROOT/'results/tuning.json'
        tile=json.loads(tune.read_text(encoding='utf-8'))['selected_tile'] if tune.exists() else 64
    if tile<1:p.error('tile must be positive')
    if args.input.is_file():files=[args.input]
    elif args.input.is_dir():
        files=sorted(f for f in args.input.iterdir() if f.suffix.lower() in ['.png','.jpg','.jpeg','.bmp','.tif','.tiff'])
    else:p.error('Input does not exist')
    if not files:p.error('No supported input images')
    targets=[args.output/(f.stem+'_blur.png') for f in files]
    if len(set(targets))!=len(targets):p.error('Input names with different extensions map to the same output; use separate directories.')
    for f in targets:
        if f.exists():p.error(f'Output already exists: {f}')
    if (args.output/'processing_summary.csv').exists():p.error('processing_summary.csv already exists in output directory')
    args.output.mkdir(parents=True,exist_ok=True)
    mapping={'direct':0,'separable':1,'streaming':4,'tiled':2,'parallel':3,'opencv':-1}
    spec=(args.version,mapping[args.version],args.threads)
    configure(spec);native=Native() if spec[1]>=0 else None
    rows=[]
    for source,target in zip(files,targets):
        total0=time.perf_counter_ns()
        with Image.open(source) as image:
            src=np.ascontiguousarray(np.array(image.convert('L'),dtype=np.float32)/255.0)
        task,scratch=make_task(native,src,args.kernel,spec,tile)
        start=time.perf_counter_ns();got=task();compute_ms=(time.perf_counter_ns()-start)/1e6
        output=np.clip(np.rint(got*255),0,255).astype(np.uint8)
        Image.fromarray(output).save(target,compress_level=1)
        rows.append(dict(input=str(source),output=str(target),width=src.shape[1],height=src.shape[0],
            version=args.version,kernel=args.kernel,sigma=args.kernel/6,threads=args.threads,tile=tile,
            compute_ms=compute_ms,total_ms=(time.perf_counter_ns()-total0)/1e6,scratch_bytes=scratch))
        print(f'{source.name} -> {target.name}: filter {compute_ms:.3f} ms',flush=True)
    with (args.output/'processing_summary.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

if __name__=='__main__':main()
