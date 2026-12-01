"""Read-only validation of the frozen submission; requires Python stdlib only."""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
SNAPSHOT=ROOT/'experiments/submitted_2026-12-01'

def require(condition,message):
    if not condition:raise ValueError(message)

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def close(a,b,label):
    require(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),f'Statistics mismatch: {label}: {a} != {b}')

def verify_manifest(base):
    records=load(base/'FILE_HASHES.json')
    require(bool(records),f'Empty manifest: {base}')
    for name,expected in records.items():
        path=(base/name).resolve()
        require(path.is_relative_to(base.resolve()),f'Invalid manifest path: {name}')
        require(path.is_file(),f'Missing file: {name}')
        require(path.stat().st_size==expected['bytes'],f'File size changed: {name}')
        require(digest(path)==expected['sha256'],f'File content changed: {name}')
    return len(records)

def repeats(rows,label,key,repeats_per_group):
    groups=defaultdict(list)
    for row in rows:groups[key(row)].append(row)
    for name,group in groups.items():
        require(len(group)==repeats_per_group,f'{label} {name}: wrong record count')
        require({int(x['repeat']) for x in group}==set(range(repeats_per_group)),f'{label} {name}: duplicate/missing repeats')
    return groups

def validate(all_files=False):
    checked=verify_manifest(SNAPSHOT)
    result_dir=SNAPSHOT/'results'
    env=load(result_dir/'environment.json')
    facts=load(result_dir/'findings.json')
    require(env['profile']=='full','Snapshot must contain the full experiment')
    require(env['timestamp'].startswith('2026-12-01'),'Unexpected snapshot date')
    require('i5-12500H' in env['cpu'],'Unexpected snapshot CPU')
    require(env['tile']==64,'Unexpected calibrated stripe height')
    source_checks={}
    for name,expected in env['source_hashes'].items():
        relative=Path(name.replace('\\','/'))
        require(digest(ROOT/relative)==expected,f'Measured source has changed: {relative}')
        require(digest(SNAPSHOT/'source'/relative)==expected,f'Archived source mismatch: {relative}')
        source_checks[relative.as_posix()]=True
    require(digest(result_dir/'measurement_driver.py')==digest(SNAPSHOT/'source/scripts/run.py'),
            'Measurement driver does not match the recorded source')
    manifest=load(SNAPSHOT/'source/data/manifest.json')
    originals={x['image']:x['original_sha256'] for x in manifest['images']}
    require(len(originals)==3,'Expected three original images')
    for name,expected in originals.items():
        require(digest(ROOT/'data/originals'/f'{name}.png')==expected,f'Original image mismatch: {name}')

    timings=read_csv(result_dir/'timings.csv')
    require(len(timings)==1890,'Expected 1890 compute timing records')
    groups=repeats(timings,'compute',lambda r:(r['image'],r['size'],int(r['kernel']),r['version']),10)
    require(len(groups)==189,'Expected 189 compute configurations')
    cases={key[:3] for key in groups}
    require(len(cases)==27,'Expected 27 workloads')
    versions=['V0','V1','V1S','V2','V3','OpenCV_1','OpenCV_4']
    require({key[3] for key in groups}==set(versions),'Unexpected compute variants')
    medians={key:statistics.median(float(r['ms']) for r in rows) for key,rows in groups.items()}
    for key,group in groups.items():
        for r in group:
            require(math.isfinite(float(r['ms'])) and float(r['ms'])>0,f'Invalid timing: {key}')
            require(int(r['inner_iterations'])>0,f'Invalid inner iteration count: {key}')
            close(float(r['ms'])*int(r['inner_iterations']),float(r['batch_ms']),str(key))
    gm={}
    for version in versions:
        ratios=[medians[(*case,'V0')]/medians[(*case,version)] for case in cases]
        gm[version]=math.exp(statistics.mean(math.log(x) for x in ratios))
        close(gm[version],facts['overall_geomean_speedup'][version],version+' geometric mean')
    for r in read_csv(result_dir/'summary.csv'):
        key=(r['image'],r['size'],int(r['kernel']),r['version'])
        close(float(r['median_ms']),medians[key],'summary '+str(key))
        close(float(r['speedup_vs_V0']),medians[(*key[:3],'V0')]/medians[key],'summary speedup '+str(key))

    pipeline=read_csv(result_dir/'pipeline.csv')
    require(len(pipeline)==60,'Expected 60 end-to-end records')
    pipe_groups=repeats(pipeline,'pipeline',lambda r:r['version'],10)
    require(set(pipe_groups)=={'V0','V1','V2','V3','OpenCV_1','OpenCV_4'},'Unexpected pipeline variants')
    for r in pipeline:
        require(int(r['images'])==3 and r['size']=='2160p' and int(r['kernel'])==15,'Unexpected pipeline workload')
        require(math.isfinite(float(r['total_ms'])) and float(r['total_ms'])>0,'Invalid pipeline time')
    pipe_medians={v:statistics.median(float(r['total_ms']) for r in rows) for v,rows in pipe_groups.items()}
    for r in facts['pipeline']:
        close(pipe_medians[r['version']],r['median_ms'],'pipeline '+r['version'])
        close(pipe_medians['V0']/pipe_medians[r['version']],r['speedup_vs_V0'],'pipeline speedup')
    metrics=load(result_dir/'business_metrics.json')
    for r in metrics['rows']:
        close(r['batch_median_ms'],pipe_medians[r['version']],'business batch latency')
        close(r['images_per_second'],3000/pipe_medians[r['version']],'business throughput')

    scaling=read_csv(result_dir/'scaling.csv')
    require(len(scaling)==40,'Expected 40 scaling records')
    scaling_groups=repeats(scaling,'scaling',lambda r:int(r['threads']),10)
    require(set(scaling_groups)=={1,2,4,8},'Expected 1/2/4/8 scaling threads')
    for r in facts['scaling']:
        close(statistics.median(float(x['ms']) for x in scaling_groups[r['threads']]),r['median_ms'],'scaling median')

    correct=read_csv(result_dir/'correctness.csv')
    large=read_csv(result_dir/'large_correctness.csv')
    require(len(correct)==240 and all(r['passed']=='True' for r in correct),'Small correctness checks failed')
    require(len(large)==189 and all(r['passed']=='True' for r in large),'Large correctness checks failed')
    close(max(float(r['max_abs_error']) for r in correct),facts['correctness']['max_abs_error'],'small maximum error')
    close(max(float(r['max_abs_error']) for r in large),facts['large_max_error'],'large maximum error')
    if all_files:checked+=verify_manifest(ROOT)
    return dict(status='PASS',method='Read-only archive, hash and statistics verification; no new performance run',
        formal_environment_timestamp=env['timestamp'],cpu=env['cpu'],profile=env['profile'],tile=env['tile'],
        compute_rows=len(timings),configurations=len(groups),compute_cases=len(cases),repeats_per_configuration=10,
        pipeline_rows=len(pipeline),scaling_rows=len(scaling),small_correctness_checks=len(correct),
        large_correctness_checks=len(large),measurement_source_hashes_verified=source_checks,
        manifest_entries_checked=checked,overall_geomean_speedup=gm,
        end_to_end_speedup_V3=pipe_medians['V0']/pipe_medians['V3'],
        V3_images_per_second=3000/pipe_medians['V3'],all_download_files_checked=all_files)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all-files',action='store_true',help='Also verify the entire original download manifest; rerunning or editing may change working files.')
    args=parser.parse_args()
    try:result=validate(args.all_files)
    except (ValueError,OSError,KeyError,csv.Error) as error:
        print(json.dumps(dict(status='FAIL',error=str(error)),ensure_ascii=False,indent=2))
        return 1
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0

if __name__=='__main__':sys.exit(main())
