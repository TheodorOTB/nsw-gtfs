"""Moves a page's inline scripts into one shared file under site/assets/, named by a hash of its content.
Every state page runs the same code, so the browser downloads it once and reuses it for every state, and keeps
it cached across nightly rebuilds until the code itself changes. Page-specific values go in a small inline PG object."""
import re, os, json, hashlib

def externalise(html, out_path, name, pg, depth):
    """html: the finished page; out_path: where the page is written; depth: 0 for the site root, 1 for a state folder."""
    blocks = list(re.finditer(r'<script>(.*?)</script>', html, re.S))
    assert blocks, 'no inline scripts'
    js = '\n;\n'.join(m.group(1) for m in blocks)
    h = hashlib.sha1(js.encode()).hexdigest()[:10]
    root = os.path.dirname(os.path.abspath(out_path))
    for _ in range(depth): root = os.path.dirname(root)
    os.makedirs(os.path.join(root, 'assets'), exist_ok=True)
    fn = f'{name}.{h}.js'
    with open(os.path.join(root, 'assets', fn), 'w') as f: f.write(js)
    tag = (f'<script>const PG={json.dumps(pg, separators=(",", ":"))}</script>'
           f'<script src="{"../" * depth}assets/{fn}"></script>')
    out, last = [], 0
    for i, m in enumerate(blocks):
        out.append(html[last:m.start()]); out.append(tag if i == 0 else ''); last = m.end()
    out.append(html[last:])
    return ''.join(out)
