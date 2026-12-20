from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ds3_toolbox.guide.save import find_save_files, load_save
save = load_save(find_save_files()[0])
for s in save.slots:
    print(s.index, s.occupied, s.name, s.level, s.ng_cycle)
