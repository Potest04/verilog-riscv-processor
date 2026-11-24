"""Build the final illustrated PDF from verified source, logs and XSim VCDs."""
from pathlib import Path
from xml.sax.saxutils import escape
import csv
import hashlib
import json
import re
import textwrap
from reportlab.pdfgen import canvas
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, PageBreak,
    Preformatted, Table, TableStyle, Flowable, KeepTogether)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/pdf';OUT.mkdir(parents=True,exist_ok=True)
pdfmetrics.registerFont(TTFont('Body','C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('BodyBold','C:/Windows/Fonts/arialbd.ttf'))
pdfmetrics.registerFont(TTFont('Mono','C:/Windows/Fonts/consola.ttf'))
BLUE=colors.HexColor('#173e65'); TEAL=colors.HexColor('#087d87')
LIGHT=colors.HexColor('#edf3f8'); GRAY=colors.HexColor('#536274')
WIDTH=A4[0]-92
ST=getSampleStyleSheet()
for name in ('Normal','BodyText'):
    ST[name].fontName='Body';ST[name].fontSize=10;ST[name].leading=14
    ST[name].spaceAfter=8
for name in ('Title','Heading1','Heading2','Heading3'):
    ST[name].fontName='BodyBold';ST[name].textColor=BLUE
ST['Title'].fontSize=30;ST['Title'].leading=35
ST['Heading1'].fontSize=20;ST['Heading1'].leading=25;ST['Heading1'].spaceAfter=12
ST['Heading2'].fontSize=13;ST['Heading2'].leading=17
ST.add(ParagraphStyle('Small',fontName='Body',fontSize=8,leading=11,textColor=GRAY,spaceAfter=7))
ST['Code'].fontName='Mono';ST['Code'].fontSize=7;ST['Code'].leading=9.2;ST['Code'].spaceAfter=10
ST.add(ParagraphStyle('DenseCode',parent=ST['Code'],fontSize=6.7,leading=8.1))
ST.add(ParagraphStyle('Cover',fontName='Body',fontSize=13,leading=19,textColor=GRAY))
ST.add(ParagraphStyle('Cell',fontName='Body',fontSize=8,leading=10))
ST.add(ParagraphStyle('CellHead',fontName='BodyBold',fontSize=8,leading=10,textColor=colors.white))
story=[]

def p(text,style='BodyText'): story.append(Paragraph(text,ST[style]))
def h(text): p(text,'Heading2')
def page(title): story.append(PageBreak());p(title,'Heading1')
def table(rows,widths=None):
    formatted=[[Paragraph(escape(str(v)),ST['CellHead' if i==0 else 'Cell']) for v in row] for i,row in enumerate(rows)]
    t=Table(formatted,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),BLUE),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),
        ('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),
        ('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.5,BLUE)]))
    story.extend([t,Spacer(1,10)])

def listing(relative):
    h(relative)
    text=(ROOT/relative).read_text(encoding='utf-8')
    lines=[]
    for n,line in enumerate(text.splitlines(),1):
        pieces=textwrap.wrap(line,width=108,expand_tabs=False,replace_whitespace=False,
                             drop_whitespace=False,break_long_words=True,break_on_hyphens=False) or ['']
        lines.append(f'{n:3d} | '+pieces[0])
        lines.extend('    |     '+x for x in pieces[1:])
    story.append(Preformatted('\n'.join(lines),ST['Code']))

class FSM(Flowable):
    def __init__(self): Flowable.__init__(self);self.width=WIDTH;self.height=150
    def draw(self):
        c=self.canv;xs=[38,144,250,356,462];y=80
        c.setFont('BodyBold',11)
        for x,name in zip(xs,['IF','ID','EX','MEM','WB']):
            c.setFillColor(LIGHT);c.setStrokeColor(BLUE);c.circle(x,y,24,fill=1)
            c.setFillColor(BLUE);c.drawCentredString(x,y-4,name)
        for x in xs[:-1]:
            c.line(x+24,y,x+82,y);c.line(x+82,y,x+76,y+3);c.line(x+82,y,x+76,y-3)
        c.line(xs[-1],y-24,xs[-1],25);c.line(xs[-1],25,xs[0],25);c.line(xs[0],25,xs[0],y-24)
        c.line(xs[0],y-24,xs[0]-3,y-30);c.line(xs[0],y-24,xs[0]+3,y-30)
        c.setFont('Body',9);c.drawCentredString(250,9,'Unconditional transitions on each rising edge; WB commits and updates PC')
        c.setDash(3,2);c.line(38,140,38,106);c.setDash()
        c.line(38,106,35,112);c.line(38,106,41,112)
        c.drawString(68,133,'rst = 1 at a rising edge: any state -> IF, PC -> INITIAL_PC')

def read_vcd(path):
    scope=[];signals={};events={};time=0;header=True
    for raw in path.read_text().splitlines():
        line=raw.strip()
        if header:
            parts=line.split()
            if line.startswith('$scope'): scope.append(parts[2])
            elif line.startswith('$upscope'): scope.pop()
            elif line.startswith('$var'):
                signals['.'.join(scope+[parts[4]])]=(parts[3],int(parts[2]))
                events.setdefault(parts[3],[])
            elif line.startswith('$enddefinitions'): header=False
        elif line.startswith('#'): time=int(line[1:])/1000
        elif line and line[0] in '01xz':
            code=line[1:]
            if code in events: events[code].append((time,line[0]))
        elif line.startswith('b'):
            value,code=line[1:].split()
            if code in events: events[code].append((time,value))
    return signals,events

class Wave(Flowable):
    def __init__(self,path,prefix,names,start,end):
        Flowable.__init__(self);self.signals,self.events=read_vcd(path)
        self.prefix=prefix;self.names=names;self.start=start;self.end=end
        self.width=WIDTH;self.height=28*len(names)+33
    def draw(self):
        c=self.canv;left=91;plot=WIDTH-left-4;top=self.height-20
        X=lambda t:left+(t-self.start)/(self.end-self.start)*plot
        c.setFont('Body',7);c.setStrokeColor(colors.HexColor('#dce4ec'))
        for i in range(7):
            t=self.start+(self.end-self.start)*i/6;x=X(t)
            c.line(x,12,x,top+9);c.setFillColor(GRAY)
            if i==6:c.drawRightString(x,0,f'{t:g}')
            else:c.drawCentredString(x,0,f'{t:g}')
        c.drawString(0,0,'Time (ns)')
        for row,name in enumerate(self.names):
            code,bits=self.signals[self.prefix+'.'+name];ev=self.events[code]
            y=top-row*28;c.setFillColor(BLUE);c.setFont('Mono',8);c.drawString(0,y-1,name)
            current='x'
            for t,v in ev:
                if t<=self.start: current=v
                else: break
            selected=[(self.start,current)]+[(t,v) for t,v in ev if self.start<t<self.end]+[(self.end,current)]
            c.setStrokeColor(TEAL);c.setLineWidth(.7)
            previous=None
            for i,((t,v),(stop,_)) in enumerate(zip(selected,selected[1:])):
                x1,x2=X(t),X(stop)
                if bits==1:
                    yy=y+5 if v=='1' else y-5
                    c.line(x1,yy,x2,yy)
                    if previous is not None:c.line(x1,previous,x1,yy)
                    previous=yy
                else:
                    c.line(x1,y-6,x2,y-6);c.line(x1,y+6,x2,y+6)
                    if i:c.line(x1-2,y-6,x1+2,y+6);c.line(x1-2,y+6,x1+2,y-6)
                    try:
                        num=int(v,2)
                        label=['IF','ID','EX','MEM','WB'][num] if name=='state' and num<5 else f'{num:0{(bits+3)//4}x}'
                    except ValueError:label='X'
                    c.setFont('Mono',6.5);c.setFillColor(TEAL)
                    if pdfmetrics.stringWidth(label,'Mono',6.5)+5<x2-x1:
                        c.drawCentredString((x1+x2)/2,y-2,label)

def footer(c,doc):
    c.saveState();c.setStrokeColor(colors.HexColor('#d4dfea'))
    c.line(46,40,A4[0]-46,40);c.setFont('Body',8);c.setFillColor(GRAY)
    c.drawString(46,27,'Christos Arvanitidis | AEM 11000 | RISC-V processor')
    c.drawRightString(A4[0]-46,27,str(doc.page));c.restoreState()

def main():
    manifest=json.loads((ROOT/'results/verified_source_hashes.json').read_text())
    for name,digest in manifest.items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, 'Source changed after verification: '+name
    summary=json.loads((ROOT/'results/verification_summary.json').read_text())
    metadata=json.loads((ROOT/'vectors/metadata.json').read_text())
    positive=[x for x in summary if x['status']=='PASS']
    negative=[x for x in summary if x['status']=='EXPECTED_FAILURE']
    assert len(positive)==9 and len(negative)==8, 'Final verification must finish first'
    p('DIGITAL HARDWARE DESIGN','Cover');story.append(Spacer(1,35))
    p('A five-cycle<br/>RISC-V processor','Title');story.append(Spacer(1,20))
    p('Implementation, verification and source report','Cover')
    story.append(Spacer(1,35));p('<b>Christos Arvanitidis</b><br/>AEM: 11000','Cover')
    p('17 October 2026 | Vivado / XSim 2022.2','Cover');story.append(Spacer(1,35))
    table([['Delivered design','Verified outcome'],
        ['20-instruction RISC-V subset','9 passing simulation configurations'],
        ['IF -> ID -> EX -> MEM -> WB','1,560 architectural instruction retirements'],
        ['ALU, calculator, register file, datapath, controller','8 deliberate faults detected'],
        ['xc7z030ffg676-2 synthesis','0 errors; 0 critical warnings; 0 combinational loops']], [WIDTH*.51,WIDTH*.49])
    p('Prepared against the supplied Greek assignment, exercises 1-5. Required source listings follow the assignment order. The course processor memory files were unavailable; new ROM, RAM and program assets were implemented with the user\'s explicit authorization.','Small')
    page('Implementation and verification scope')
    p('The final exercise was implemented together with its prerequisite ALU, register file and datapath. The calculator and structural button encoder were also included to satisfy the report deliverables, including the exercise 2 waveform. All RTL and testbenches are Verilog; Python supplies independent golden vectors and reproducible execution.')
    table([['Report order','Contents'],['1. Exercise 1','Nine-operation signed/logic ALU and verification'],['2. Exercise 2','Calculator, gate-level encoder, testbench and measured waveform'],['3. Exercise 3','Parameterized 32-entry register file and forwarding'],['4. Exercise 4','Immediate generation, PC, operands, writeback'],['5. Exercise 5','Controller, FSM, processor testbench, ROM decoding and waveforms'],['Appendices','Additional tests, memory models and reproduction instructions']], [120,WIDTH-120])
    h('What passing means')
    p('Every positive test prints PASS only after its comparisons complete; any mismatch terminates with $fatal. The runner checks both the exit code and simulator text, because a simulator can return zero after an HDL fatal. The processor is compared with an independent Python architectural interpreter that decodes the binary ROM words and produces expected retirements. Known instruction encodings and directed final-state assertions anchor that interpreter.')
    p('This establishes tested correctness for the specified instruction subset and documented memory timing. It is not an exhaustive formal proof. No FPGA board was programmed, and the unavailable course program was not executed. The replacement programs are fully decoded in vectors/*.lst.')
    h('Memory timing and reset contract')
    p('The replacement ROM uses byte addresses and a registered word output. PC remains unchanged for five cycles, so the instruction is valid from ID through WB. RAM performs an enabled clocked read at the edge ending MEM and holds its output through WB; stores commit at that same MEM edge. A RAM that drives zero as soon as MemRead is low would need adaptation.')
    p('Synchronous rst restarts PC and FSM and suppresses all side-effect enables while asserted. It preserves register and RAM contents. The register array is initialized to zero at FPGA configuration / simulation startup, matching exercise 3. The processor fixes x0 at zero; the standalone generic register file permits writes to entry zero by default.')
    page('1. Exercise 1 - Arithmetic / logic unit')
    p('The ALU is combinational. A complete case statement selects one of the nine specified operations and gives unsupported controls a deterministic zero result. Arithmetic wraps to 32 bits. SLT explicitly casts both operands to signed values; SRA casts its first operand to signed. Every shift uses only op2[4:0]. Zero reflects the selected result.')
    table([['Control','Operation'],['0000 / 0001','AND / OR'],['0010 / 0110','ADD / SUB'],['0100 / 0101','signed SLT / XOR'],['1000 / 1001 / 1010','SRL / SLL / SRA']], [130,WIDTH-130])
    p('alu_tb checks 6,400 independently calculated vectors (12,800 value/zero comparisons): all 16 controls, signed extrema, zero, alternating patterns, shift counts 0, 1, 31, 32 and 63, plus 300 seeded random operand pairs per control. The Python shift oracle uses multiplication and division, separate from the HDL shift expressions.')
    listing('rtl/alu.v')
    page('2. Exercise 2 - Calculator')
    p('The 16-bit accumulator resets synchronously on btnu and updates on each rising edge with btnd high. Reset has priority. Its value and the switches are sign-extended to 32 bits before the ALU; only the low 16 result bits are stored. led continuously displays the accumulator.')
    p('calc_enc uses Verilog gate primitives to reproduce Figures 2-5. The ordered button truth table {btnl,btnc,btnr}=000..111 gives controls 0,1,2,6,4,9,A,5. Logical right shift remains available in the ALU and processor but has no calculator button encoding.')
    listing('rtl/calc.v');listing('rtl/calc_enc.v')
    page('Calculator testbench and waveform')
    p('All eight encoder inputs are checked. The exact PDF operation sequence is followed by tests for enable hold, synchronous update, reset priority, sign extension and modulo-32 shift amounts. The expected LED sequence is 354a, 2316, 3317, 3010, 2fb2, 9a54, a540, d2a0, 0001. All 59 checks pass.')
    story.append(Wave(ROOT/'results/calc_tb/calc.vcd','calc_tb.dut',
        ['clk','btnu','btnd','sw','alu_op','accumulator'],15,285))
    p('Figure 1. Actual XSim VCD, first nine calculator operations. Bus values are hexadecimal. State changes occur at rising clock edges when btnd is asserted. The complete VCD and WDB are in results/calc_tb/.','Small')
    listing('tb/calc_tb.v')
    page('3. Exercise 3 - Register file')
    p('The register file has 32 entries, two combinational read ports and one rising-edge write port. DATAWIDTH defaults to 32. An initial for loop zeros all entries. With default BYPASS=1, an enabled same-address writeData takes priority on either read port, even before the clock edge.')
    p('Two additional parameters support processor integration: ZERO_REGISTER=1 makes x0 read as zero and ignores writes to it; BYPASS=0 selects stored reads. Processor writeback depends on its source register values. Disabling combinational forwarding inside the processor avoids a loop for instructions such as addi x1,x1,1 while retaining the exercise 3 default behavior in the standalone module.')
    p('regfile_tb checks 17-bit and 32-bit instances, all initialized addresses, every writable address including 0 and 31, forwarding on both ports, disabled writes, 1,000 deterministic random transactions and all 1,024 read-address pairs. It also checks the processor configuration. Total: 18,720 comparisons.')
    listing('rtl/regfile.v')
    page('4. Exercise 4 - Datapath')
    p('The datapath extracts rs1=instr[19:15], rs2=instr[24:20] and rd=instr[11:7]. Separate wires form the signed I, S and B immediates. The store opcode selects the S immediate; other immediate ALU operations use the I immediate. The B immediate already includes its low zero bit and is added directly to the current PC.')
    p('ALUSrc selects a stored register operand or the immediate. ALUCtrl selects the operation. The ALU result drives dAddress and the second register read drives dWriteData. MemToReg selects RAM data or the ALU result for WriteBackData and the register write port. rst wins over loadPC; otherwise PC changes only with loadPC, to PC+4 or PC+B-immediate.')
    p('datapath_tb directly checks the externally driven controls, I/S sign extension, memory writeback, register selection, Zero, PC hold/increment, signed B-immediate endpoints (-4096 and +4094) and reset priority. Nineteen directed checks pass. The integrated tests exercise these paths for every supported instruction.')
    listing('rtl/datapath.v')
    page('5. Exercise 5 - Five-state controller')
    p('The FSM progresses unconditionally through five states. All instructions take five clocks, including stores, branches and unsupported encodings. Decoding uses opcode, funct3 and the complete funct7 for R operations and immediate shifts. Other I-type ALU instructions use all twelve immediate bits, including bit 30, as data.')
    story.append(FSM())
    p('Figure 2. Controller FSM. Vivado recognizes the FSM and recodes it to five one-hot state bits in the synthesized design. RTL simulation uses state values 0 through 4.','Small')
    table([['Signal','Condition'],['ALUSrc','ALU immediate, LW or SW; independent of stage'],['ALUCtrl','Decoded ALU function; ADD for LW/SW, SUB for BEQ'],['MemRead / MemWrite','LW / SW, only in MEM, and rst low'],['MemToReg','LW; independent of stage'],['RegWrite','Valid register/immediate ALU operation or LW, only in WB'],['loadPC','Every WB when rst is low'],['PCSrc','Valid BEQ and Zero; branch target uses current PC']], [112,WIDTH-112])
    p('Unsupported encodings have no register or memory write and advance PC by four at WB. This is a deterministic exercise-level policy; exception handling, the rest of RV32I and misalignment traps are outside the requested subset.')
    listing('rtl/top_proc.v')
    page('Processor testbench')
    p('top_proc_tb runs a clocked ROM and RAM and loads a checked golden trace. For each instruction and all five states, it verifies PC hold, state sequence, loadPC, RegWrite and memory-strobe timing. From ID onwards it checks instruction, source selection, decoded ALU control, address, store data and Zero; at WB it checks writeback. It compares all 32 stored registers before and after every clock and all 4,096 RAM words after MEM and WB. Golden file syntax and length are checked before use.')
    p('Directed programs cover destination/source aliases, x0/x31, negative immediates, overflow wrapping, signed comparison, high shift bits, store/load with both offset signs, a load whose base equals rd, taken/untaken BEQ, a backward loop and a +2052-byte branch across a ROM gap. Two reproducible random seeds broaden operand, dependency and memory coverage. The relocated instance verifies INITIAL_PC propagation with 0x00001000.')
    listing('tb/top_proc_tb.v')
    page('Measured processor waveforms')
    rows=list(csv.DictReader((ROOT/'results/directed/cycles.csv').open()))
    t0=int(rows[0]['time_ns'])-1
    story.append(Wave(ROOT/'results/directed/top_proc.vcd','top_proc_tb.dut',
        ['clk','state','PC','instr','RegWrite','loadPC','WriteBackData'],t0,t0+150))
    p('Figure 3. First three instructions, measured from the XSim VCD. PC changes only at the edge ending WB. Register write and loadPC are asserted for one state. The registered ROM updates the instruction after the following IF clock edge.','Small')
    tm=int(next(r['time_ns'] for r in rows if r['memwrite']=='1'))-31
    story.append(Wave(ROOT/'results/directed/top_proc.vcd','top_proc_tb.dut',
        ['state','PC','MemWrite','MemRead','RegWrite','dAddress','dReadData'],tm,tm+150))
    p('Figure 4. Store/load access. MemWrite and MemRead occupy MEM only. The RAM read value remains available during WB even after MemRead deasserts. Full-resolution wave data remain available as WDB and VCD.','Small')
    page('ROM program and decoded instructions')
    p('The replacement ROM contains 4,096 32-bit hexadecimal words addressed in bytes. The directed program has 577 explicitly generated words, followed by ADDI x0,x0,0 padding. Execution retires 66 instructions because of branches, a short loop and skipped gap words. The following listing includes every non-repeated generated word; the repeated gap and padding ranges are specified explicitly. Full word-by-word listings for every program are in vectors/*.lst.')
    listing_lines=(ROOT/'vectors/directed.lst').read_text().splitlines()
    filtered=[];i=0
    while i<len(listing_lines):
        asm=listing_lines[i].split('  ',2)[2]
        j=i+1
        while j<len(listing_lines) and listing_lines[j].split('  ',2)[2]==asm:j+=1
        if j-i>3:
            filtered.append(listing_lines[i]);filtered.append(f'  ... {j-i} identical words, inclusive range {listing_lines[i][:8]}..{listing_lines[j-1][:8]} ...')
        else:filtered.extend(listing_lines[i:j])
        i=j
    story.append(Preformatted('\n'.join(filtered),ST['DenseCode']))
    last=metadata['directed']['rom_words']
    p(f'Padding: addresses 0x{0x400000+4*last:08x} through 0x00403ffc contain 0x00000013 (addi x0,x0,0). The test ends after the final generated store, rather than running through padding.','Small')
    page('Verification results')
    result_rows=[['Configuration','Result / comparisons']]
    for r in positive: result_rows.append([r['name'],r['summary'].replace('PASS ','')])
    table(result_rows,[100,WIDTH-100])
    p('Total processor retirements: 66 + 707 + 721 + 66 = 1,560, corresponding to 7,800 execution cycles, plus reset setup. All 20 supported instruction types execute in each of the four processor configurations. Across them, BEQ is not taken 52 times and taken 75 times. Comparisons are repeated structural and architectural checks, not unique coverage points.')
    page('Instruction coverage')
    table([['Instruction','Directed','Seed 11000','Seed 2026']]+[
        [op,metadata['directed']['coverage'].get(op,0),metadata['random_11000']['coverage'].get(op,0),metadata['random_2026']['coverage'].get(op,0)]
        for op in ['ADD','SUB','AND','OR','XOR','SLT','SLL','SRL','SRA','ADDI','ANDI','ORI','XORI','SLTI','SLLI','SRLI','SRAI','LW','SW','BEQ']], [130,115,125,WIDTH-370])
    page('Checking the testbenches themselves')
    p('Eight isolated copies of the RTL were deliberately damaged. Every mutation had to terminate with a fatal mismatch and no PASS marker. Originals were never modified. This checks that the expected values and timing assertions can reject concrete faults; it complements review of the independent model and fixed encoding anchors.')
    descriptions={'mut_unsigned_slt':'Treat signed SLT as unsigned','mut_logical_sra':'Replace arithmetic right shift with logical shift',
        'mut_forwarding':'Disable default register-file forwarding','mut_calc_decode':'Change an encoder OR gate to AND',
        'mut_early_write':'Write registers in EX instead of WB','mut_branch':'Add an erroneous +4 to the branch target',
        'mut_store_phase':'Assert store strobe in EX instead of MEM','mut_reset_write':'Remove reset suppression from MemWrite'}
    table([['Injected fault','Detected by']]+[[descriptions[r['name']],r['summary']] for r in negative], [185,WIDTH-185])
    p('The model is independently implemented in Python and consumes the final binary words. Its encoder is checked against fixed ADDI, SUB, SW and backward BEQ machine words. The directed program also asserts known final values for x0, x23, x24, x25 and RAM word 1. HDL benches have malformed-input checks and watchdogs, preventing an incomplete run from being accepted.')
    h('Synthesis and practical limits')
    p('Vivado 2022.2 synthesized top_proc for xc7z030ffg676-2: 640 slice LUTs (592 logic, 48 distributed memory), 36 flip-flops, zero latches, 20 CARRY4 and one BUFG. The register array maps to distributed RAM. Synthesis reports zero errors, zero critical warnings and four warnings: one tool-library undeclared REGCCE net and three unused datapath funct3 bits, which are decoded in the parent controller.')
    p('With a 10 ns clock constraint, post-synthesis internal setup WNS is +4.264 ns and hold WHS is +0.010 ns. Vivado finds zero combinational loops. There are no board pin or I/O delay constraints; 65 inputs and 129 outputs therefore lack external timing delays. These are synthesis checks, not routed timing closure or validation on a physical board.')
    page('Appendix A - Additional self-checking benches')
    listing('tb/alu_tb.v');listing('tb/regfile_tb.v');listing('tb/datapath_tb.v');listing('tb/reset_tb.v')
    page('Appendix B - Replacement memory models')
    p('These models were written for this project after the user confirmed the course memories were unavailable. They are simulation assets and are kept out of the top_proc synthesis source set. RAM rejects out-of-range or unaligned enabled accesses. All memory addresses used by the programs are valid.')
    listing('sim/rom.v');listing('sim/ram.v')
    page('Appendix C - Reproduction and file map')
    p('Open practice.xpr in Vivado and select Run Behavioral Simulation. The default top_proc_tb runs the directed program. The project simulation itself was checked in batch, separately from the standalone XSim runner. For the complete suite, run the following from C:/VivadoProjects/practice using the installed bundled Python:')
    story.append(Preformatted('python -u scripts/run_verification.py --mutations\nvivado -mode batch -source scripts/setup_project.tcl\nvivado -mode batch -source scripts/check_project_sim.tcl\nvivado -mode batch -source scripts/synthesize.tcl',ST['Code']))
    p('The README gives absolute executable paths for this PC. run_verification.py uses only the Python standard library and Vivado. build_report.py additionally uses the installed ReportLab package. PDF rendering was verified with pypdfium2.')
    table([['Folder / file','Purpose'],['rtl/','Six synthesizable modules'],['tb/','ALU, calculator, regfile, datapath, processor and reset checks'],['sim/','Clocked replacement ROM/RAM'],['vectors/','ROM data, golden traces, decoded listings, instruction coverage'],['scripts/','Encoder/interpreter, simulation runner, Vivado Tcl, report generator'],['results/verification_summary.json','Machine-readable positive and negative test outcomes'],['results/<case>/','Compile/elaboration/simulation logs, WDB, VCD, CSV'],['results/synthesis_*.rpt','Utilization and internal timing evidence'],['results/top_proc_synth.dcp','Synthesized design checkpoint'],['README.md','Interface contract, setup, commands and limitations']], [175,WIDTH-175])
    h('References')
    p('1. Supplied assignment: Εκφώνηση Εργασίας (1).pdf, 17 PDF pages, exercises 1-5 and deliverables. The implementation follows its interfaces and ALU control mapping.','Small')
    p('2. RISC-V International, RV32I Base Integer Instruction Set, version 2.1. Encoding, signed-immediate, x0 and shift semantics consulted at:<br/><link href="https://docs.riscv.org/reference/isa/v20240411/unpriv/rv32.html" color="#087d87">docs.riscv.org/reference/isa/v20240411/unpriv/rv32.html</link>','Small')
    p('3. Local Vivado/XSim 2022.2 logs and waveform files produced by this implementation on 17 October 2026. The reported PASS results and synthesis figures are taken from the retained artifacts.','Small')
    output=OUT/'processor_report.pdf'
    doc=SimpleDocTemplate(str(output),pagesize=A4,rightMargin=46,leftMargin=46,
        topMargin=47,bottomMargin=55,title='Five-cycle RISC-V processor - Christos Arvanitidis 11000',author='Christos Arvanitidis')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    print(output)

if __name__=='__main__':main()
