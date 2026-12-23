@ which place in one mode goes with which in the other (made by mod/dev/spots/, read by switch.hpp)
    .section .rodata.spots, "a"
    .align 3
    .global kSpots
kSpots:
    .incbin "spots.dat"
    .align 3
