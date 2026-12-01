"""Verify the exact bundled public-domain/CC0 source files before experiments."""
from pathlib import Path
import hashlib
from build import ROOT

EXPECTED={
    'coffee':'cc02f8ca188b167c775a7101b5d767d1e71792cf762c33d6fa15a4599b5a8de7',
    'chelsea':'596aa1e7cb875eb79f437e310381d26b338a81c2da23439704a73c4651e8c4bb',
    'astronaut':'88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5'}

def verify():
    for name,expected in EXPECTED.items():
        path=ROOT/'data/originals'/f'{name}.png'
        actual=hashlib.sha256(path.read_bytes()).hexdigest()
        if actual!=expected:raise RuntimeError(f'Source image hash mismatch: {name}')
    print('All three source image SHA-256 hashes match.',flush=True)

if __name__=='__main__':verify()
