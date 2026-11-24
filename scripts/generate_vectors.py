"""Deterministic instruction encoder and independent architectural reference model.

The model executes decoded binary words, not the assembly descriptors. Golden
traces include every retirement, register and memory transaction for the HDL TB.
"""
from pathlib import Path
import json
import random

ROOT = Path(__file__).resolve().parents[1]
MASK = 0xffffffff
R_OPS = {'ADD':(0,0),'SUB':(0,32),'AND':(7,0),'OR':(6,0),
         'XOR':(4,0),'SLT':(2,0),'SLL':(1,0),'SRL':(5,0),'SRA':(5,32)}
I_OPS = {'ADDI':0,'ANDI':7,'ORI':6,'XORI':4,'SLTI':2,
         'SLLI':1,'SRLI':5,'SRAI':5}
CTRL = {'ADD':2,'SUB':6,'AND':0,'OR':1,'XOR':5,'SLT':4,
        'SLL':9,'SRL':8,'SRA':10,'LW':2,'SW':2,'BEQ':6}

def signed(x, bits=32):
    x &= (1<<bits)-1
    return x-(1<<bits) if x & (1<<(bits-1)) else x

def encode(op, rd=0, a=0, b=0, imm=0):
    if op in R_OPS:
        f3,f7=R_OPS[op]
        return f7<<25 | b<<20 | a<<15 | f3<<12 | rd<<7 | 0x33
    if op in I_OPS or op=='LW':
        f3=2 if op=='LW' else I_OPS[op]
        if op in ('SLLI','SRLI','SRAI'):
            assert 0<=imm<=31
            imm |= 0x400 if op=='SRAI' else 0
        else: assert -2048<=imm<=2047
        return (imm&0xfff)<<20 | a<<15 | f3<<12 | rd<<7 | (3 if op=='LW' else 0x13)
    if op=='SW':
        assert -2048<=imm<=2047
        n=imm&0xfff
        return (n>>5)<<25 | b<<20 | a<<15 | 2<<12 | (n&31)<<7 | 0x23
    if op=='BEQ':
        assert -4096<=imm<=4094 and imm%2==0
        n=imm&0x1fff
        return ((n>>12)&1)<<31 | ((n>>5)&63)<<25 | b<<20 | a<<15 | ((n>>1)&15)<<8 | ((n>>11)&1)<<7 | 0x63
    raise ValueError(op)

def decode(word):
    code=word&127; rd=(word>>7)&31; f=(word>>12)&7
    a=(word>>15)&31; b=(word>>20)&31; upper=word>>25
    ii=signed(word>>20,12)
    ss=signed(((word>>25)<<5)|((word>>7)&31),12)
    bb=signed(((word>>31)<<12)|(((word>>7)&1)<<11)|(((word>>25)&63)<<5)|(((word>>8)&15)<<1),13)
    if code==0x33:
        op=next((n for n,(f3,f7) in R_OPS.items() if (f,upper)==(f3,f7)), 'INVALID')
    elif code==0x13:
        op={0:'ADDI',2:'SLTI',4:'XORI',6:'ORI',7:'ANDI'}.get(f,'INVALID')
        if f==1 and upper==0: op='SLLI'
        if f==5 and upper in (0,32): op='SRAI' if upper else 'SRLI'
    else: op={(3,2):'LW',(0x23,2):'SW',(0x63,0):'BEQ'}.get((code,f),'INVALID')
    return op,rd,a,b, ss if op=='SW' else bb if op=='BEQ' else ii

def simulate(words, base, max_steps=10000):
    regs=[0]*32; mem=[0]*4096; pc=base; rows=[]; coverage={}; branches=[0,0]
    while 0 <= (pc-base)//4 < len(words):
        assert pc%4==0 and len(rows)<max_steps
        w=words[(pc-base)//4]; op,rd,ra,rb,imm=decode(w)
        a=regs[ra]; b=regs[rb]; result=0; addr=0; wb=0
        is_i=op in I_OPS; is_mem=op in ('LW','SW'); valid=op!='INVALID'
        operand=(imm&MASK) if is_i or is_mem else b
        stem=op[:-1] if is_i else op
        if stem in ('ADD','LW','SW'): result=a+operand
        elif stem in ('SUB','BEQ'): result=a-operand
        elif stem=='AND': result=a&operand
        elif stem=='OR': result=a|operand
        elif stem=='XOR': result=a^operand
        elif stem=='SLT': result=int(signed(a)<signed(operand))
        elif stem=='SLL': result=a << (operand%32)
        elif stem=='SRL': result=a >> (operand%32)
        elif stem=='SRA': result=signed(a) >> (operand%32)
        result &= MASK; addr=result; wb=result
        nxt=(pc+4)&MASK; mr=int(op=='LW'); mw=int(op=='SW')
        if is_mem:
            assert addr%4==0 and addr//4<len(mem), (pc,op,addr)
            if mr: wb=mem[addr//4]
            else: mem[addr//4]=b
        if op=='BEQ':
            taken=a==b; branches[int(taken)]+=1
            if taken: nxt=(pc+imm)&MASK
        wen=int(op in R_OPS or is_i or mr)
        if wen and rd: regs[rd]=wb
        regs[0]=0
        ctrl=CTRL.get(stem,2)
        rows.append([pc,w,nxt,wen,rd,wb,addr,b,mr,mw,int(is_i or is_mem),mr,ctrl,int(result==0),int(valid)]+regs[:])
        coverage[op]=coverage.get(op,0)+1
        pc=nxt
    return rows,coverage,branches,mem

def directed():
    p=[]
    def emit(op,rd=0,a=0,b=0,imm=0): p.append(encode(op,rd,a,b,imm))
    emit('ADDI',1,imm=-8); emit('ADDI',2,imm=4); emit('ADDI',3,imm=31)
    emit('SLLI',4,2,imm=29) # 0x80000000
    emit('ADDI',5,4,imm=-1) # 0x7fffffff overflow wrap
    for op in R_OPS: emit(op,6,1,2)
    for op in I_OPS: emit(op,7,1,imm=3 if op in ('SLLI','SRLI','SRAI') else -1)
    # destination/source aliasing, both sources alias, x0, x31, shamt masking
    emit('ADDI',1,1,imm=1); emit('ADD',1,1,1); emit('SUB',2,1,2)
    emit('ADDI',0,imm=100); emit('ADDI',31,0,imm=-2048)
    emit('ADDI',30,0,imm=2047); emit('ADDI',29,0,imm=-1)
    for sh in (0,1,31):
        for op in ('SLLI','SRLI','SRAI'): emit(op,28,4,imm=sh)
    emit('ADDI',3,imm=32); emit('SLL',6,5,3)
    emit('ADDI',3,imm=63); emit('SRA',6,4,3); emit('SLT',6,4,5)
    emit('ADDI',20,imm=1024); emit('SW',a=20,b=4,imm=-1024)
    emit('LW',21,20,imm=-1024); emit('SW',a=20,b=5,imm=1020)
    emit('LW',22,20,imm=1020); emit('LW',20,20,imm=-1024) # base == rd
    emit('BEQ',a=21,b=4,imm=8); emit('ADDI',23,imm=999)
    emit('BEQ',a=21,b=22,imm=8); emit('ADDI',23,imm=7)
    # Backward taken branch, then not taken; bounded loop using only BEQ.
    emit('ADDI',24,imm=2); loop=len(p)
    emit('ADDI',24,24,imm=-1); emit('BEQ',a=24,b=0,imm=8)
    emit('BEQ',a=0,b=0,imm=4*(loop-len(p)))
    # Exercise bit 11 in the branch encoding across a ROM gap.
    emit('BEQ',a=0,b=0,imm=2052)
    p.extend([encode('ADDI',25,imm=777)]*512)
    emit('ADDI',25,imm=19)
    p.extend([0xffffffff, 0x020000b3, 0x00101093, 0x00003083, 0x00001063])
    emit('SW',a=0,b=25,imm=4)
    return p

def random_program(seed, count=600):
    rng=random.Random(seed); p=[]
    for r in range(1,32): p.append(encode('ADDI',r,imm=rng.randint(-2048,2047)))
    for i in range(count):
        kind=rng.randrange(10); rd=rng.randrange(32); a=rng.randrange(32); b=rng.randrange(32)
        if kind<4:
            op=rng.choice(list(R_OPS)); rd=a if i%5==0 else rd
            p.append(encode(op,rd,a,b))
        elif kind<8:
            op=rng.choice(list(I_OPS)); rd=a if i%5==0 else rd
            imm=rng.randrange(32) if op in ('SLLI','SRLI','SRAI') else rng.randint(-2048,2047)
            p.append(encode(op,rd,a,imm=imm))
        elif kind==8:
            off=rng.randrange(0,512)*4
            p += [encode('SW',a=0,b=b,imm=off),encode('LW',rd,a=0,imm=off)]
        else:
            p += [encode('BEQ',a=a,b=a if i%2 else b,imm=8),encode('ADDI',rd,a,imm=-1)]
    return p

def main():
    # Known encodings anchor the assembler independently of the DUT/model.
    assert encode('ADDI',1,imm=1)==0x00100093
    assert encode('SUB',3,1,2)==0x402081b3
    assert encode('BEQ',a=0,b=0,imm=-4)==0xfe000ee3
    assert encode('SW',a=2,b=1,imm=0)==0x00112023
    out=ROOT/'vectors'; out.mkdir(exist_ok=True)
    metadata={}
    cases={'directed':(directed(),0x400000),
           'random_11000':(random_program(11000),0x400000),
           'random_2026':(random_program(2026),0x400000),
           'relocated':(directed(),0x1000)}
    for name,(words,base) in cases.items():
        rows,cov,branches,mem=simulate(words,base)
        expected=set(R_OPS)|set(I_OPS)|{'LW','SW','BEQ'}
        assert expected<=set(cov), expected-set(cov)
        if name in ('directed','relocated'):
            assert rows[-1][15+23]==7 and rows[-1][15+24]==0
            assert rows[-1][15+25]==19 and mem[1]==19
            assert rows[-1][15]==0
        (out/f'{name}.data').write_text('\n'.join(f'{w:08x}' for w in words+[0x13]*(4096-len(words)))+'\n')
        (out/f'{name}.golden').write_text(str(len(rows))+'\n'+'\n'.join(' '.join(f'{v:08x}' for v in row) for row in rows)+'\n')
        listing=[]
        for i,w in enumerate(words):
            op,rd,a,b,imm=decode(w)
            if op in R_OPS: asm=f'{op.lower()} x{rd}, x{a}, x{b}'
            elif op in I_OPS: asm=f'{op.lower()} x{rd}, x{a}, {imm&31 if op in ("SLLI","SRLI","SRAI") else imm}'
            elif op=='LW': asm=f'lw x{rd}, {imm}(x{a})'
            elif op=='SW': asm=f'sw x{b}, {imm}(x{a})'
            elif op=='BEQ': asm=f'beq x{a}, x{b}, {imm:+d}'
            else: asm='.word 0x%08x ; unsupported encoding'%w
            listing.append(f'{base+4*i:08x}  {w:08x}  {asm}')
        (out/f'{name}.lst').write_text('\n'.join(listing)+'\n')
        metadata[name]={'base':base,'rom_words':len(words),'retirements':len(rows),'coverage':cov,'branches_not_taken_taken':branches}
    (out/'metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
    rng=random.Random(11000)
    edges=[0,1,0xffffffff,0x80000000,0x7fffffff,31,32,63,0xaaaaaaaa,0x55555555]
    vectors=[]
    for code in range(16):
        pairs=[(a,b) for a in edges for b in edges]
        pairs += [(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(300)]
        for a,b in pairs:
            # Multiply/divide implement shifts independently from the HDL operators.
            sh=b%32
            val={0:a&b,1:a|b,2:a+b,6:a-b,4:int(signed(a)<signed(b)),
                 8:a//(2**sh),9:a*(2**sh),10:signed(a)//(2**sh),5:a^b}.get(code,0)&MASK
            vectors.append(f'{a:08x} {b:08x} {code:x} {val:08x} {int(val==0):x}')
    (out/'alu.golden').write_text(str(len(vectors))+'\n'+'\n'.join(vectors)+'\n')
    for name,info in metadata.items():
        print(f'Generated {name}: {info["rom_words"]} ROM words, {info["retirements"]} retirements, all 20 instructions covered')

if __name__=='__main__': main()
