"""Compiles every material in unreal/Shaders outside of Unreal, to find mistakes early.

python shaders.py DXC [DXC_LIB_DIR]
"""
import os
import re
import subprocess
import sys
from pathlib import Path

DIR = Path(__file__).parents[1] / 'unreal/Shaders'
sys.path.insert(0, str(DIR.parent / 'Scripts'))
from shaderfile import read          # noqa: E402

WIDE = dict(p=3, n=3, nw=3, c=4, uv=2, t=1, v=3, ax=3, ay=3, az=3, ix=3, iy=3, iz=3, depth=1)
HEAD = '''float2 dd(float2 a){return a;}
#ifdef RT
#define DDX(x) ((x)*0)
#define DDY(x) ((x)*0)
#else
#define DDX(x) ddx(x)
#define DDY(x) ddy(x)
#endif
struct FP { float4 pos : SV_Position; float4 a[8] : TEXCOORD0; };
'''
T = {1: 'float', 2: 'float2', 3: 'float3', 4: 'float4'}


def width(name):
    m = re.fullmatch(r'd(\d)', name)
    return ('d', int(m[1])) if m else (name, WIDE[name])


def wrap(s, part):
    """One part with everything it needs. Unreal puts what both share before each of them, in one file."""
    ins = [width(i) for i in part['in']]
    ins += [(k, len(v)) for k, v in s['params'].items() if re.search(r'\b%s\b' % k, part['code'])]
    if part is s['main']: ins += [(t, 4) for t in s['tex']]
    outs = s['out'] if part is s['main'] else []
    sig = ['FP Parameters'] + [f'{T[w]} {n}' for n, w in ins] + [f'inout {T[w]} {n}' for n, w in outs]
    f = f"float3 Custom({', '.join(sig)}) {{\n{part['code']}\n}}\n"
    call = ', '.join(['i'] + [f'i.a[{k % 8}].{"xyzw"[:w]}' for k, (n, w) in enumerate(ins)] + [f'o{k}' for k in range(len(outs))])
    decl = ''.join(f'{T[w]} o{k} = 0; ' for k, (n, w) in enumerate(outs))
    total = ' + '.join(['r.x'] + [f'dot(o{k}, 1)' for k in range(len(outs))])
    twice = s['shared'] + s['before'] if s['main'] and s['vertex'] else ''
    return HEAD + twice + s['shared'] + s['before'] + f + f'float4 main(FP i) : SV_Target {{ {decl}float3 r = Custom({call}); return float4(r, {total}); }}\n'


if __name__ == '__main__':
    env = dict(os.environ, LD_LIBRARY_PATH=sys.argv[2] if len(sys.argv) > 2 else '')
    bad = 0
    for f in sorted(DIR.glob('*.hlsl')):
        s = read(f)
        for name in ('main', 'vertex'):
            if not s[name]: continue
            for rt in ([], ['-D', 'RT']):
                Path('/tmp/shader.hlsl').write_text(wrap(s, s[name]))
                r = subprocess.run([sys.argv[1], '-T', 'ps_6_6', '-E', 'main', '-HV', '2021', '-Fo', '/dev/null', '/tmp/shader.hlsl', *rt], capture_output=True, text=True, env=env)
                if r.returncode or 'warning' in r.stderr:
                    print(f.name, name, r.stderr[:1500])
                    bad += r.returncode != 0
                    break
    print('shaders:', 'all fine' if not bad else f'{bad} do not compile')
    sys.exit(bad > 0)
