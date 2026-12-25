"""BB84 quantum key distribution, SIMULATED with Qiskit Aer."""
import secrets
from dataclasses import dataclass
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

QBER_LIMIT = 0.11  # abort above this error rate
sim = AerSimulator()

@dataclass
class QKDResult:
    secure: bool
    qber: float
    compared: int
    sample: list
    alice_key: bytes | None = None
    bob_key: bytes | None = None

def rand_bits(n):
    return [secrets.randbits(1) for _ in range(n)]

def circuit(bit, a_basis, b_basis, eve_basis=None):
    qc = QuantumCircuit(1, 2)
    if bit: qc.x(0)
    if a_basis: qc.h(0)          # 0 = rectilinear, 1 = diagonal
    if eve_basis is not None:    # intercept and resend
        if eve_basis: qc.h(0)
        qc.measure(0, 0)
        if eve_basis: qc.h(0)
    if b_basis: qc.h(0)
    qc.measure(0, 1)
    return qc

def derive(bits):
    """Privacy amplification (simplified): hash the raw bits to 256 bits."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                info=b"quantumpay-bb84").derive(bytes(bits))

def run_bb84(n=2048, eavesdrop=False):
    bits, a, b = rand_bits(n), rand_bits(n), rand_bits(n)
    eve = rand_bits(n) if eavesdrop else [None] * n
    circuits = [circuit(*x) for x in zip(bits, a, b, eve)]
    memory = sim.run(circuits, shots=1, memory=True).result()
    bob = [int(memory.get_memory(i)[0][0]) for i in range(n)]

    sifted = [i for i in range(n) if a[i] == b[i]]
    secrets.SystemRandom().shuffle(sifted)
    half = len(sifted) // 2
    test, keep = sifted[:half], sorted(sifted[half:])  # test bits are discarded
    qber = sum(bits[i] != bob[i] for i in test) / max(len(test), 1)
    sample = [{"basis": a[i], "sent": bits[i], "got": bob[i]} for i in test[:32]]

    result = QKDResult(False, qber, len(test), sample)
    if len(keep) < 256 or qber > QBER_LIMIT:
        return result
    ka, kb = derive([bits[i] for i in keep]), derive([bob[i] for i in keep])
    if ka != kb:                 # key confirmation (no error correction here)
        return result
    result.secure, result.alice_key, result.bob_key = True, ka, kb
    return result
