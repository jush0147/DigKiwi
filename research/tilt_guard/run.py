"""Second, independently frozen confirmation. Same #452 engine and protocol."""
from pathlib import Path
import sys
from importlib.util import module_from_spec, spec_from_file_location
# A much earlier draw checker imports a different module named panel.
spec = spec_from_file_location('menu_panel', Path(__file__).resolve().parent.parent/'tilt_menus/panel.py')
panel = module_from_spec(spec)
spec.loader.exec_module(panel)
panel.here = Path(__file__).resolve().parent
panel.src = panel.here/'blind'
panel.reg = 'research/tilt_guard/blind/draw.json'
if __name__ == '__main__':
    mode, b = sys.argv[1], Path(sys.argv[2]).resolve()
    if mode == 'draw':
        panel.draw(b)
    else:
        panel.play(mode, b)
