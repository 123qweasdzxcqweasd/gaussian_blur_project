"""Use working GCC, or unpack a pinned portable Windows compiler locally."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
from build import ROOT

URL='https://github.com/skeeto/w64devkit/releases/download/v2.11.0/w64devkit-x64-2.11.0.7z.exe'
SHA256='54c2bb9962e8a30c8270e34c5efc3d5fee579f53087fa7d435b95fbba2af7b2b'

def usable(compiler,folder):
    if not compiler:return False
    src=folder/'openmp_probe.cpp';out=folder/('probe.exe' if os.name=='nt' else 'probe')
    src.write_text('#include <omp.h>\nint main(){return omp_get_max_threads()<1;}\n',encoding='ascii')
    try:
        result=subprocess.run([str(compiler),'-fopenmp',str(src),'-o',str(out)],capture_output=True)
        if result.returncode:return False
        env=os.environ.copy();env['PATH']=str(Path(compiler).resolve().parent)+os.pathsep+env.get('PATH','')
        return subprocess.run([str(out)],env=env,capture_output=True).returncode==0
    except OSError:return False

def bootstrap(work,explicit=None):
    work.mkdir(parents=True,exist_ok=True)
    compiler=explicit or os.environ.get('CXX') or shutil.which('g++')
    if compiler:compiler=shutil.which(str(compiler)) or compiler
    if explicit and not usable(compiler,work):
        raise RuntimeError('The explicitly selected compiler cannot compile/link/run an OpenMP program.')
    if not usable(compiler,work):
        if os.name!='nt':raise RuntimeError('Install GCC with OpenMP (for example g++ and libgomp), or set CXX.')
        compiler=work/'toolchain/w64devkit/bin/g++.exe'
        if not usable(compiler,work):
            archive=work/'w64devkit.7z.exe'
            if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:
                print('Downloading pinned portable w64devkit 2.11.0 into',work,flush=True)
                with urllib.request.urlopen(URL,timeout=120) as response:
                    with archive.open('wb') as f:shutil.copyfileobj(response,f)
            raw=archive.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=SHA256:raise RuntimeError('Toolchain SHA-256 mismatch')
            # Windows bsdtar supports 7z/BCJ2; strip the self-extracting executable stub.
            offset=raw.index(bytes([55,122,188,175,39,28]))
            payload=work/'toolchain.7z';payload.write_bytes(raw[offset:])
            destination=work/'toolchain';destination.mkdir(exist_ok=True)
            subprocess.run(['tar','-xf',str(payload),'-C',str(destination)],check=True)
            if not usable(compiler,work):raise RuntimeError('Portable OpenMP compiler smoke check failed')
    resolved=str(Path(compiler).resolve())
    (work/'compiler_path.txt').write_text(resolved,encoding='utf-8')
    print('OpenMP compiler:',resolved,flush=True)
    return resolved

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work-dir',type=Path,default=ROOT/'work')
    p.add_argument('--compiler');a=p.parse_args();bootstrap(a.work_dir.resolve(),a.compiler)
