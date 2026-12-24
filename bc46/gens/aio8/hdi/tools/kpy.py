"""Run a KiCad-python script, then leave with os._exit so Py_FinalizeEx never runs.

KiCad 10's pcbnew segfaults in Py_FinalizeEx after a script has finished (16 Dec 2026: macOS crash dialogs from
pcb_build.py extract, dangling.py, ...). The work is already saved by then, but each crash pops a dialog and turns
the exit code into 139.    <KiCad python> tools/kpy.py <script.py | -> [args...]   ('-' reads the script from stdin)
"""
import os
import runpy
import sys
import traceback

script = sys.argv[1]
sys.argv = sys.argv[1:]
code = 0
try:
    if script == "-":
        sys.argv[0] = "-"
        exec(compile(sys.stdin.read(), "<stdin>", "exec"), {"__name__": "__main__"})
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
        runpy.run_path(script, run_name="__main__")
except SystemExit as e:
    if e.code is None:
        code = 0
    elif isinstance(e.code, int):
        code = e.code
    else:
        print(e.code, file=sys.stderr)
        code = 1
except BaseException:
    traceback.print_exc()
    code = 1
sys.stdout.flush()
sys.stderr.flush()
os._exit(code)
