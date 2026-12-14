"""Reuse A1 timer hooks without selection or early cutoff."""
from pathlib import Path
import sys
d=Path(__file__).resolve().parent.parent
src=(d/'inject.py').read_text()
src=src[:src.index("edit('    for turn")]+src[src.index("edit('            prof::begin"):]
src=src[:src.index("edit('        if st.is_top_out")]+src[src.index("edit('SETUP_HOOK"):]
exec(compile(src,'inject.py','exec'),{'__file__':str(d/'inject.py')})
