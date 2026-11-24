set root [file normalize [file join [file dirname [info script]] ..]]
open_project [file join $root practice.xpr]
launch_simulation -mode behavioral
close_sim
close_project
