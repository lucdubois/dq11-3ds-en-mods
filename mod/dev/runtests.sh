#!/bin/zsh
# Runs every check. Each line should end in n/n, except t3 (see NOTES.md).
cd ${0:A:h}; PY=venv/bin/python; [ -x $PY ] || PY=${PY_ALT:?make venv first, see setup.py}
t(){ print -n "$1 ${2:-}: "; ST=${2:-cs} $PY $1.py 2>&1 | tail -1; ST=${2:-cs} $PY $1.py 2>&1 | grep FAIL; }
t test; t t2; t skip; t t3 cs; t t4 bt; t t5 s1
for s in bt s1 cs; do t st1 $s; t st3 $s; t st4 $s; done; t st2 bt
for s in close bt s1 cs field; do t st5 $s; done; t st1 close; t st3 close; t st3 bang; t st1 bang; t st6 busy; t st6 close; t st7 busy; t st8 busy; t st8 field; t st9 busy; t st9 close; t st9 field; t st1 busy; t st3 busy; t st5 busy
for s in bt s1 cs field; do t zr $s; done; export IPS=data/stereo.ips; t zr bt
for s in bang ques field; do IPS= t gnd $s; done
export IPS=data/tog.ips; t tg bt
true
