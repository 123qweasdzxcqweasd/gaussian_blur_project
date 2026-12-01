"""Build the same optimized native library used by every custom variant."""
from pathlib import Path
import argparse
import json
import os
import platform
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def build(compiler=None):
    compiler = compiler or os.environ.get('CXX') or shutil.which('g++')
    if not compiler:
        raise RuntimeError('Install a GCC C++ compiler with OpenMP, then put g++ on PATH or set CXX.')
    out = ROOT / 'build'
    out.mkdir(exist_ok=True)
    library = out / ('gaussian.dll' if os.name == 'nt' else 'libgaussian.so')
    flags = ['-std=c++17','-O3','-march=native','-fopenmp','-fno-fast-math',
             '-ffp-contract=off','-shared']
    if os.name != 'nt':
        flags += ['-fPIC']
    command = [str(compiler), *flags, str(ROOT/'src/gaussian.cpp'), '-o', str(library),
               '-fopt-info-vec-optimized='+str(out/'vectorization.txt')]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout + '\n' + result.stderr)
    version = subprocess.check_output([str(compiler),'--version'],text=True).splitlines()[0]
    metadata = dict(compiler=version, platform=platform.platform(), command=command,
                    flags=flags, library=library.name, native_cpu_specific=True)
    (out/'build.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built:',library,flush=True)
    return library

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--compiler');args=p.parse_args()
    build(args.compiler)
