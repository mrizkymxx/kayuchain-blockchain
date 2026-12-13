"""Pembangkit rantai sintetis (banyak siklus rantai pasok) untuk eksperimen kinerja dan keamanan."""
from __future__ import annotations

from . import tx as T
from .chain import Blockchain
from .crypto import KeyPair, sha256_hex
from .network import Network
from .tx import make_tx

DAY = 86400


def build_synthetic(n_blocks: int, cycles_per_block: int, consensus: str = "poa", pow_bits: int = 12, n_nodes: int = 1,
                    n_validators: int = 3) -> tuple[Network, dict[str, KeyPair]]:
    """Bangun jaringan dengan `n_blocks` blok data. Satu siklus = 6 transaksi
    (daftar lot -> verifikasi -> transfer -> produksi -> verifikasi produk -> jual). Total tx ~ n_blocks*cycles*6."""
    net = Network(n_nodes=max(n_nodes, n_validators if consensus == "poa" else n_nodes), n_validators=n_validators if consensus == "poa" else 1,
                  consensus=consensus, pow_bits=pow_bits)
    keys = {k: KeyPair.from_seed(f"synthetic-{k}") for k in ("kth", "ikm", "lvlk", "buyer")}
    roles = {"kth": "SUPPLIER", "ikm": "MANUFACTURER", "lvlk": "AUDITOR", "buyer": "BUYER"}
    nonce = {k: 0 for k in keys}
    reg_nonce = 0
    for k, kp in keys.items():
        net.submit(make_tx(net.regulator, T.REGISTER_PARTICIPANT, reg_nonce, {"pub": kp.public_hex, "role": roles[k], "name": f"Peserta {k}"}, net.clock))
        reg_nonce += 1
    net.produce_block()
    origin = {"desa": "Sukamaju", "kecamatan": "Batealit", "kabupaten": "Jepara"}

    def send(who: str, kind: str, payload: dict, at: int) -> str:
        t = make_tx(keys[who], kind, nonce[who], payload, at)
        nonce[who] += 1
        net.submit(t)
        return t.tx_id

    for b in range(n_blocks):
        at = net.clock
        for c in range(cycles_per_block):
            serial = b * cycles_per_block + c
            tid = send("kth", T.CREATE_LOT, {"species": "Jati", "volume_m3": f"{10 + serial % 5}.000", "origin": origin,
                                              "doc_type": "SDoC", "doc_hash": sha256_hex(f"sdoc-{serial}".encode())}, at)
            lot = "LOT-" + tid[:8].upper()
            send("lvlk", T.VERIFY_LOT, {"lot_id": lot, "doc_type": "S-LK", "valid_until": at + 365 * DAY,
                                         "doc_hash": sha256_hex(f"slk-{serial}".encode())}, at)
            send("kth", T.TRANSFER, {"lot_id": lot, "to": keys["ikm"].public_hex}, at)
            tp = send("ikm", T.TRANSFORM, {"inputs": [lot], "product": {"name": "Kursi", "units": 20,
                                                                         "wood_volume_m3": f"{6 + serial % 3}.000"}}, at)
            prod = "PRD-" + tp[:8].upper()
            send("lvlk", T.VERIFY_LOT, {"lot_id": prod, "doc_type": "V-Legal", "valid_until": at + 300 * DAY,
                                         "doc_hash": sha256_hex(f"vl-{serial}".encode())}, at)
            send("ikm", T.TRANSFER, {"lot_id": prod, "to": keys["buyer"].public_hex}, at)
        net.produce_block()
    return net, keys
