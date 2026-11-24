set root [file normalize [file join [file dirname [info script]] ..]]
read_verilog [glob [file join $root rtl *.v]]
synth_design -top top_proc -part xc7z030ffg676-2
create_clock -name clk -period 10 [get_ports clk]
report_utilization -file [file join $root results synthesis_utilization.rpt]
report_timing_summary -file [file join $root results synthesis_timing.rpt]
write_checkpoint -force [file join $root results top_proc_synth.dcp]
