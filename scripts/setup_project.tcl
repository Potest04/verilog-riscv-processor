set root [file normalize [file join [file dirname [info script]] ..]]
open_project [file join $root practice.xpr]
add_files -norecurse [glob [file join $root rtl *.v]]
add_files -fileset sim_1 -norecurse [concat [glob [file join $root tb *.v]] [glob [file join $root sim *.v]]]
add_files -fileset sim_1 -norecurse [file join $root vectors directed.data]
add_files -fileset sim_1 -norecurse [file join $root vectors directed.golden]
set_property top top_proc [get_filesets sources_1]
set_property top top_proc_tb [get_filesets sim_1]
set_property xsim.simulate.runtime all [get_filesets sim_1]
update_compile_order -fileset sources_1
update_compile_order -fileset sim_1
close_project
