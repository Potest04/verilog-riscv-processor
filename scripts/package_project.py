"""Package authored sources, project and verification evidence, excluding caches."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    files=[ROOT/'practice.xpr',ROOT/'README.md']
    for folder in ['rtl','tb','sim','vectors','scripts','output/pdf']:
        files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    for path in (ROOT/'results').rglob('*'):
        if not path.is_file() or 'xsim.dir' in path.parts: continue
        if path.suffix in {'.log','.rpt','.json','.vcd','.wdb','.csv','.dcp'}: files.append(path)
    files=sorted(set(files))
    manifest={str(p.relative_to(ROOT)).replace('\\','/'):{'bytes':p.stat().st_size,
        'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files}
    output=ROOT/'output/riscv_processor_11000.zip'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        for path in files:z.write(path,path.relative_to(ROOT))
        z.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(output) as z: assert z.testzip() is None
    print(f'{output}: {len(files)} files, {output.stat().st_size} bytes; ZIP CRC verified')

if __name__=='__main__':main()
