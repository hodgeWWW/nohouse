"""Reads the files in Shaders. See the README there."""
import re


def read(path):
    s = dict(blend='opaque', shading='lit', usage=[], twosided=False, out=[], params={}, tex=[], shared='', before='', main=None, vertex=None)
    part, code = 'before', {'before': [], 'main': [], 'vertex': []}
    takes = {}
    with open(path, encoding='utf-8') as f: lines = f.read().split('\n')
    for l in lines:
        if not l.startswith('//!'):
            code[part].append(l)
            continue
        k, *a = l[3:].split()
        if k in ('blend', 'shading'): s[k] = a[0]
        elif k == 'usage': s['usage'] = a
        elif k == 'twosided': s['twosided'] = True
        elif k == 'tex': s['tex'] = a
        elif k == 'in': takes['main'] = a
        elif k == 'out': s['out'] = [(o[:-1], int(o[-1])) for o in a]
        elif k == 'param':
            for x in a:
                n, v = x.split('=')
                s['params'][n] = [float(c) for c in v.split(',')]
        elif k == 'use':
            with open(re.sub(r'[^/\\]+$', a[0] + '.inc', str(path)), encoding='utf-8') as f: s['shared'] += f.read()
        elif k == 'main': part = 'main'
        elif k == 'vertex':
            part = 'vertex'
            takes['vertex'] = a
    s['before'] = '\n'.join(code['before']) + '\n'
    for k in ('main', 'vertex'):
        if k in takes: s[k] = {'in': takes[k], 'code': '\n'.join(code[k]).strip()}
    return s
