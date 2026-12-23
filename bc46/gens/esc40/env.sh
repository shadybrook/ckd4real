K="$HOME/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
kp() { nice $K tools/kpy.py "$@" 2>&1 | grep -v "assert\|Debug"; }
