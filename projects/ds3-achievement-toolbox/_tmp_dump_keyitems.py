from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ds3_toolbox.guide.save import find_gesture_table_offset, find_save_files, load_save


def local_byte_bit(local):
    return (local // 32) * 4 + 3 - ((local % 32) // 8), 7 - (local % 8)


def read_n(plain, blob, origin, n):
    b, bit = local_byte_bit(n)
    off = blob + origin + b
    return (plain[off] >> bit) & 1


save = load_save(find_save_files()[0])
slot = next(s for s in save.slots if s.occupied and s.raw)
plain = slot.raw
gesture = find_gesture_table_offset(plain)
gesture_end = gesture + 41 * 4
table_2_size = struct.unpack_from("<I", plain, gesture_end)[0]
clear_count_off = gesture_end + 4 + table_2_size * 4 + 0x92
blob = clear_count_off + 0xBCC + 0x5D

print("50006 flags")
for n, name in [
    (160, "tower key irina"),
    (232, "banner"),
    (280, "eyes quest?"),
    (301, "avowal"),
    (520, "contraption"),
    (660, "old woman ashes"),
    (700, "archives key"),
    (623, "champ bones lapp"),
]:
    print(name, n, read_n(plain, blob, 0x15200, n))

print("try 50002 origins")
flags = {
    60: "kiln",
    100: "watchers cinder",
    110: "small doll",
    130: "aldrich cinder",
    170: "yhorm cinder",
    180: "coiled",
    40: "twin cinder",
    500: "coiled interact",
    360: "gael blood",
    310: "champ bones",
}
for origin in range(0x14F00, 0x15400, 4):
    vals = {name: read_n(plain, blob, origin, n) for n, name in flags.items()}
    if vals["kiln"] and vals["watchers cinder"] and vals["small doll"] and vals["aldrich cinder"] and vals["yhorm cinder"]:
        print(hex(origin), vals)

print("direct 0x15000", {name: read_n(plain, blob, 0x15000, n) for n, name in flags.items()})
print("direct 0x15100", {name: read_n(plain, blob, 0x15100, n) for n, name in flags.items()})
print("direct 0x14F80", {name: read_n(plain, blob, 0x14F80, n) for n, name in flags.items()})
