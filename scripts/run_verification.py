"""Run installed Vivado XSim, archive logs, and demand explicit PASS markers."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import time
import generate_vectors

ROOT=Path(__file__).resolve().parents[1]
BIN=Path('C:/Xilinx/Vivado/2022.2/bin')

def command(args,cwd,log):
    start=time.time()
    process=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           text=True,encoding='utf-8',errors='replace',timeout=180)
    Path(log).write_text(process.stdout,encoding='utf-8')
    if process.returncode:
        raise RuntimeError(f'Command failed ({process.returncode}): {args}\n'+process.stdout[-6000:])
    return process.stdout,round(time.time()-start,2)

def execute(name,top,case=None,mutation=None):
    work=ROOT/'results'/name;work.mkdir(parents=True,exist_ok=True)
    rtl=sorted((ROOT/'rtl').glob('*.v'))
    if mutation:
        filename,before,after=mutation
        original=ROOT/'rtl'/filename
        content=original.read_text()
        assert before in content
        altered=work/filename;altered.write_text(content.replace(before,after,1))
        rtl=[altered if p.name==filename else p for p in rtl]
    sources=rtl+sorted((ROOT/'sim').glob('*.v'))+sorted((ROOT/'tb').glob('*.v'))
    command([str(BIN/'xvlog.bat'),'--incr']+[str(p) for p in sources],work,work/'compile.log')
    command([str(BIN/'xelab.bat'),top,'-s','snapshot','-debug','typical'],work,work/'elaborate.log')
    if case:
        shutil.copyfile(ROOT/'vectors'/f'{case}.data',work/'directed.data')
        shutil.copyfile(ROOT/'vectors'/f'{case}.golden',work/'directed.golden')
    shutil.copyfile(ROOT/'vectors'/'alu.golden',work/'alu.golden')
    (work/'run.tcl').write_text('log_wave -r /\nrun all\nquit\n')
    # XSim sometimes exits zero even after $fatal; inspect its text as well.
    output,seconds=command([str(BIN/'xsim.bat'),'snapshot','-tclbatch','run.tcl',
                            '-wdb',name+'.wdb'],work,work/'simulate.log')
    passed=('PASS '+('top_proc_tb' if top=='top_proc_relocated_tb' else top)+':') in output
    fatal='Fatal:' in output or 'FATAL' in output
    if mutation:
        if passed or not fatal: raise RuntimeError(f'Mutation {name} was not rejected\n{output[-4000:]}')
        status='EXPECTED_FAILURE'
    else:
        if not passed or fatal: raise RuntimeError(f'Test {name} failed\n{output[-6000:]}')
        status='PASS'
    line=next((s for s in output.splitlines() if 'PASS ' in s or 'Fatal:' in s),'')
    record={'name':name,'top':top,'case':case,'status':status,'seconds':seconds,'summary':line}
    print(json.dumps(record),flush=True)
    return record

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mutations',action='store_true')
    args=parser.parse_args();generate_vectors.main()
    results=[]
    for top in ['alu_tb','regfile_tb','calc_tb','datapath_tb','reset_tb']:
        results.append(execute(top,top))
    for case in ['directed','random_11000','random_2026','relocated']:
        top='top_proc_relocated_tb' if case=='relocated' else 'top_proc_tb'
        results.append(execute(case,top,case))
    if args.mutations:
        mutations=[
          ('mut_unsigned_slt','alu_tb',None,('alu.v','$signed(op1) < $signed(op2)','op1 < op2')),
          ('mut_logical_sra','alu_tb',None,('alu.v','$signed(op1) >>> op2[4:0]','op1 >> op2[4:0]')),
          ('mut_forwarding','regfile_tb',None,('regfile.v','if (BYPASS && write)','if (0 && write)')),
          ('mut_calc_decode','calc_tb',None,('calc_enc.v','or  (alu_op[0], a, b);','and (alu_op[0], a, b);')),
          ('mut_early_write','top_proc_tb','directed',('top_proc.v','state == WB && (valid_alu','state == EX && (valid_alu')),
          ('mut_branch','top_proc_tb','directed',('datapath.v','PC + imm_b','PC + imm_b + 32\'d4')),
          ('mut_store_phase','top_proc_tb','directed',('top_proc.v','state == MEM && is_sw','state == EX && is_sw')),
          ('mut_reset_write','reset_tb',None,('top_proc.v','assign MemWrite = !rst &&','assign MemWrite =')),
        ]
        for name,top,case,mutation in mutations:
            results.append(execute(name,top,case,mutation))
    (ROOT/'results'/'verification_summary.json').write_text(json.dumps(results,indent=2)+'\n')
    verified_files=[]
    for folder in ['rtl','tb','sim','vectors']:
        verified_files.extend(p for p in (ROOT/folder).glob('*') if p.is_file())
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(verified_files)}
    (ROOT/'results'/'verified_source_hashes.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('VERIFICATION COMPLETE',flush=True)

if __name__=='__main__': main()
