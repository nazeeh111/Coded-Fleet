"""Build a portable, network-free trajectory viewer from the benchmark log."""
from pathlib import Path
import json

def build():
    samples=json.loads(Path('results/sample.json').read_text())
    Path('output/replay.html').write_text(Path('viewer.html').read_text().replace(
        '/*DATA*/[]',json.dumps(samples,separators=(',',':')).replace('<','\\u003c')))

if __name__=='__main__':
    build()
