# Five-cycle RISC-V processor

Author: Christos Arvanitidis, AEM 11000. Implemented for the final exercise of
the supplied 2024/25 assignment, with its prerequisite modules and calculator.

## Open and run

Open `practice.xpr` in Vivado 2022.2. Design top: `top_proc`. Simulation top:
`top_proc_tb`. Run Behavioral Simulation uses the directed program and its
independent golden trace. Every testbench stops with `$fatal` on a mismatch and
prints an explicit PASS only after completing all checks.

From PowerShell, reproduce the complete verification and fault injection suite:

```powershell
python -u scripts/run_verification.py --mutations
```

The runner uses the installed `C:/Xilinx/Vivado/2022.2/bin` tools. To use another
installation, edit `BIN` in the runner. No Python third-party package is needed
for simulation or vector generation. PDF regeneration uses ReportLab and Windows system fonts.

```powershell
& 'C:/Xilinx/Vivado/2022.2/bin/vivado.bat' -mode batch -source scripts/setup_project.tcl
& 'C:/Xilinx/Vivado/2022.2/bin/vivado.bat' -mode batch -source scripts/check_project_sim.tcl
& 'C:/Xilinx/Vivado/2022.2/bin/vivado.bat' -mode batch -source scripts/synthesize.tcl
```

## Files

The repository includes the source, test vectors, report, and selected verification evidence. The commands above regenerate the full logs, waveforms, and synthesis checkpoint.

- `rtl/`: synthesizable `alu`, `regfile`, `datapath`, `top_proc`, `calc`, `calc_enc`.
- `tb/`: self-checking unit, datapath, processor and reset testbenches.
- `sim/`: replacement clocked instruction ROM and data RAM.
- `vectors/`: deterministic programs, disassembly listings, golden traces and coverage.
- `scripts/generate_vectors.py`: encoder plus independent architectural interpreter.
- `scripts/run_verification.py`: XSim orchestration and negative fault-injection tests.
- `results/verification_summary.json`: final machine-readable test outcomes.
- `results/<case>/`: compile/elaboration/simulation logs, WDB, VCD and sampled CSV.
- `results/synthesis_*.rpt`: synthesis utilization and timing; DCP checkpoint alongside.
- `output/pdf/processor_report.pdf`: illustrated report with required source listings.
- `output/riscv_processor_11000.zip`: project, sources, report and verification evidence.

After verification, rebuild the report with `python scripts/build_report.py` and
the portable archive with `python scripts/package_project.py`. The verification
runner records SHA-256 hashes of the tested HDL and vectors; report generation
rejects changes to those files after verification.

The original assignment PDF and existing projects elsewhere on the PC were read
without modification. The empty `practice.xpr` project was populated here.

## Interface and timing

Supported instructions (20): ADD, SUB, AND, OR, XOR, SLT, SLL, SRL, SRA; ADDI,
ANDI, ORI, XORI, SLTI, SLLI, SRLI, SRAI; LW, SW; BEQ. Exactly five states per
instruction: IF, ID, EX, MEM, WB. PC is held through IF/ID/EX/MEM and changes on
the rising edge ending WB. Memory strobes occur only in MEM. Register writes
occur only on the rising edge ending WB. `INITIAL_PC` defaults to `0x00400000`.

The ROM accepts a byte address and produces a registered 32-bit word. RAM has
word-aligned byte addresses, clocked writes and clocked enabled reads. Its read
output must remain valid through WB, after MemRead deasserts. PC stays fixed so
the ROM instruction remains stable from ID through WB; no instruction register
is required with this interface. The memory models contain 4096 32-bit words.

`rst` synchronously resets PC and FSM and suppresses write/read enables while
asserted. Register contents are initialized to zero at FPGA configuration / RTL
simulation startup, as exercise 3 requests; a later processor reset preserves
the register file and RAM. Processor x0 is hardwired to zero. Unsupported opcode
or function combinations perform no memory/register write and advance PC by 4
at WB; exceptions and misaligned-access traps are outside this exercise.

The standalone `regfile` defaults to 32 writable entries and write-through
forwarding, matching exercise 3. Extra parameters `BYPASS` and `ZERO_REGISTER`
let the processor select stored reads and architectural x0. Stored reads avoid
feedback when an instruction reads its own destination register. All required
port names, widths and default assignment parameters are retained.

The calculator uses synchronous button levels as specified; holding btnd high
updates on each clock. Physical button debouncing is outside this assignment.

## Supplied-memory limitation

The course's processor `rom.v`, `ram.v` and instruction `.data` were not supplied
with the PDF and were not found in the assignment directory or Vivado projects.
The located `rom.v`/`rom_bytes.data` belong to a different neural-network task.
The user confirmed they do not have those files and authorized new memories.
Consequently, `sim/rom.v`, `sim/ram.v` and all `vectors/` programs are explicitly
new verification assets. No claim is made about execution of an unavailable
course program. Replace/adapt those memory models and regenerate a suitable
golden trace if the course files become available.

## Verification confidence and limits

Golden traces come from a separate Python instruction interpreter that decodes
binary words. It has known-encoding anchors and directed end-state assertions.
The processor bench checks all registers before and after each edge, every RAM
word after MEM and WB, control timing, addresses, data and branch targets.
Directed, two seeded randomized programs and a relocated-PC program cover all
20 instructions. Unit tests cover signed ALU boundaries, 17/32-bit regfiles,
all read-address pairs, forwarding, calculator truth table and the exact PDF
sequence. Additional benches exercise raw datapath controls and reset in every
state for ALU/LW/SW. Deliberate RTL mutations must fail, validating the checkers.

Passing these tests is evidence for the specified subset under the documented
memory timing contract, not an exhaustive mathematical proof. Synthesis is
checked for the project part; physical FPGA programming is not performed because
no board pinout or external-memory timing constraints were provided. The 10 ns
post-synthesis internal timing result is not a routed board timing guarantee.

RISC-V encoding reference: https://docs.riscv.org/reference/isa/v20240411/unpriv/rv32.html
