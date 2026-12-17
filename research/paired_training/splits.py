import hashlib
def seed(split,i):
    return int.from_bytes(hashlib.sha256(f"digkiwi/finish-pairs/v1/{split}/{i}".encode()).digest()[:8],"big")
