from __future__ import annotations

import multiprocessing as mp
import os
import tempfile
from pathlib import Path
from typing import NamedTuple

import numpy as np


class _Term(NamedTuple):
    indices: tuple[int, ...]
    coeff: float


class HuboInstance(NamedTuple):
    var_type: str  # SPIN | BIN | HUBO
    n_vars: int
    offset: float
    terms: list[_Term]


def parse_hubo(path: str | Path) -> HuboInstance:
    """Parse a .hubo file and return a HuboInstance."""

    p = Path(path)
    var_type = "SPIN"
    n_vars = 0
    offset = 0.0
    terms: list[_Term] = []

    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("VAR_TYPE"):
            var_type = line.split(maxsplit=1)[1].strip().upper()
        elif line.startswith("N "):
            n_vars = int(line.split(maxsplit=1)[1])
        elif line.startswith("OFFSET "):
            offset = float(line.split(maxsplit=1)[1])
        elif line.startswith(("HUBO", "HUSO", "M ", "META ")):
            continue
        else:
            parts = line.split()
            if len(parts) < 2:
                continue
            coeff = float(parts[-1])
            indices = tuple(int(x) for x in parts[:-1])
            terms.append(_Term(indices, coeff))

    return HuboInstance(var_type=var_type, n_vars=n_vars, offset=offset, terms=terms)


def eval_objective(assignment: np.ndarray, inst: HuboInstance) -> float:
    """Evaluate HUBO/HUSO objective for a given assignment vector."""

    val = inst.offset
    for indices, coeff in inst.terms:
        prod = coeff
        for i in indices:
            prod *= assignment[i]
        val += prod
    return float(val)


def _all_assignments(n: int, spin: bool) -> np.ndarray:
    """All 2^n assignments as int8, shape (2^n, n). Row k encodes integer k's bits.

    Bit ordering: row k has bit i (i=0..n-1) equal to (k >> (n-1-i)) & 1, i.e.
    the same lexicographic order as itertools.product([0,1], repeat=n). This
    lets neighbor lookup use `k XOR (1 << (n-1-i))` to flip variable i.
    """
    idx = np.arange(1 << n, dtype=np.int64)
    return _indices_to_assignments(idx, n, spin)


def _indices_to_assignments(
    indices: np.ndarray, n: int, spin: bool
) -> np.ndarray:
    """Materialize a subset of rows from the lexicographic enumeration.

    Mirrors `_all_assignments`' bit ordering so that a row index and its
    assignment vector always agree under XOR neighbor lookup. Used to keep
    only a chosen subset of rows in memory when n is too large to store the
    full 2^n × n assignment matrix.
    """
    idx = np.asarray(indices, dtype=np.int64)
    shifts = (n - 1) - np.arange(n)
    bits = ((idx[:, None] >> shifts) & 1).astype(np.int8)
    if spin:
        bits = (bits * 2 - 1).astype(np.int8)
    return bits


def _eval_all(A: np.ndarray, inst: HuboInstance) -> np.ndarray:
    """Vectorized objective evaluation over a batch of assignments."""
    objs = np.full(len(A), float(inst.offset), dtype=np.float64)
    for indices, coeff in inst.terms:
        if not indices:
            objs += float(coeff)
            continue
        prod = A[:, indices[0]].astype(np.float64)
        for i in indices[1:]:
            prod = prod * A[:, i]
        objs += float(coeff) * prod
    return objs


def sample_solutions(
    inst: HuboInstance,
    max_enum: int = 20,
    n_sample: int = 4096,
    rng: np.random.Generator | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (assignments, objectives) arrays.

    Enumerates all 2^n if n <= max_enum, otherwise samples n_sample randomly.
    """

    rng = rng or np.random.default_rng(0)
    n = inst.n_vars
    spin = inst.var_type in ("SPIN", "HUSO")

    if n <= max_enum:
        A = _all_assignments(n, spin=spin)
    elif spin:
        A = rng.choice([-1, 1], size=(n_sample, n)).astype(np.int8)
    else:
        A = rng.integers(0, 2, size=(n_sample, n), dtype=np.int8)

    objs = _eval_all(A, inst)
    return A, objs


def _popcount_uint64(arr: np.ndarray) -> np.ndarray:
    """Per-element popcount for a uint64 array (numpy < 2.0 fallback).

    Returns an int8 array (max popcount is 64, fits). The classic SWAR
    sequence: pair-sum, nibble-sum, byte-sum, then a multiply that puts the
    byte sums in the high byte.
    """
    if hasattr(np, "bitwise_count"):
        return np.bitwise_count(arr).astype(np.int8)
    u = arr.astype(np.uint64, copy=True)
    m1 = np.uint64(0x5555555555555555)
    m2 = np.uint64(0x3333333333333333)
    m4 = np.uint64(0x0F0F0F0F0F0F0F0F)
    h01 = np.uint64(0x0101010101010101)
    u -= (u >> np.uint64(1)) & m1
    u = (u & m2) + ((u >> np.uint64(2)) & m2)
    u = (u + (u >> np.uint64(4))) & m4
    return ((u * h01) >> np.uint64(56)).astype(np.int8)


def _dir_has_space(path: str, required_bytes: int) -> bool:
    """Best-effort free-space probe for a tmpfs/disk path."""
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize >= required_bytes
    except OSError:
        return False


def _pack_terms(inst: HuboInstance) -> tuple[float, list[tuple[int, int, float]]]:
    """Compile inst.terms into (offset, [(mask, degree, coeff), ...]).

    The bit ordering matches `_all_assignments`: variable i is bit (n-1-i),
    so an integer row index can be AND'd against `mask` to read off the
    state of every variable in a term in a single uint64 op.
    """
    n = inst.n_vars
    const_offset = float(inst.offset)
    packed: list[tuple[int, int, float]] = []
    for indices, coeff in inst.terms:
        if not indices:
            const_offset += float(coeff)
            continue
        mask = 0
        for v in indices:
            mask |= 1 << (n - 1 - v)
        packed.append((mask, len(indices), float(coeff)))
    return const_offset, packed


def _compute_obj_range(
    out: np.ndarray,
    start: int,
    stop: int,
    spin: bool,
    packed_terms: list[tuple[int, int, float]],
    const_offset: float,
) -> None:
    """Fill `out[start:stop]` with the objectives of lex rows [start, stop)."""
    idx_chunk = np.arange(start, stop, dtype=np.uint64)
    obj_chunk = np.full(stop - start, const_offset, dtype=np.float64)
    for mask, deg, coeff in packed_terms:
        mask_u = np.uint64(mask)
        anded = idx_chunk & mask_u
        if spin:
            # Variable i contributes +1 when bit (n-1-i) is set, -1
            # otherwise. The term's product is (-1)^(|T| - popcount).
            pop = _popcount_uint64(anded)
            parity = (deg - pop) & np.int8(1)
            obj_chunk += coeff * (1.0 - 2.0 * parity.astype(np.float64))
        else:
            obj_chunk += coeff * (anded == mask_u)
    out[start:stop] = obj_chunk


# multiprocessing worker state — module-level so worker processes can attach
# to the shared memmap without re-parsing the instance file. Populated by
# `_enum_worker_init` once per worker.
_ENUM_WORKER: dict = {}


def _enum_worker_init(
    tmp_path: str,
    total: int,
    spin: bool,
    packed_terms: list[tuple[int, int, float]],
    const_offset: float,
) -> None:
    _ENUM_WORKER["mm"] = np.memmap(
        tmp_path, dtype=np.float64, mode="r+", shape=(total,)
    )
    _ENUM_WORKER["spin"] = spin
    _ENUM_WORKER["packed"] = packed_terms
    _ENUM_WORKER["offset"] = const_offset


def _enum_worker_chunk(args: tuple[int, int]) -> int:
    start, stop = args
    _compute_obj_range(
        _ENUM_WORKER["mm"],
        start,
        stop,
        _ENUM_WORKER["spin"],
        _ENUM_WORKER["packed"],
        _ENUM_WORKER["offset"],
    )
    return start


def enumerate_objectives_chunked(
    inst: HuboInstance,
    chunk_log2: int = 22,
    n_workers: int | None = None,
) -> np.ndarray:
    """Full 2^n objective array, computed in chunks so the n×2^n assignment
    matrix never lives in memory at once.

    For n=30 the dense `_all_assignments` matrix is ~32 GB (int8) which
    doesn't fit, and the per-term float multiplication loop in `_eval_all`
    spends most of its time casting int8 columns to float64. This routine
    instead represents each row by its index as a uint64 (bit ordering
    matches `_all_assignments`) and evaluates each term via a single
    AND/popcount/EQ pass — for n=30 this is ~50× faster than the dense
    float path.

    When `n_workers > 1` (default = `HUBOLIB_UMAP_WORKERS` env var or
    `os.cpu_count()`), chunks are distributed across processes via a
    temp-file memmap, giving near-linear scaling up to memory bandwidth.

    Peak working set: the (2^n,) float64 objective vector (~8 GB at n=30)
    plus one chunk's worth of uint64 / float64 scratch (~32 MB at the
    default chunk size).
    """
    n = inst.n_vars
    if n > 64:
        raise ValueError(f"bit-packed enumeration requires n <= 64 (got n={n})")
    spin = inst.var_type in ("SPIN", "HUSO")
    total = 1 << n
    chunk = min(1 << chunk_log2, total)
    const_offset, packed_terms = _pack_terms(inst)

    if n_workers is None:
        env = os.environ.get("HUBOLIB_UMAP_WORKERS")
        n_workers = int(env) if env else (os.cpu_count() or 1)

    ranges = [(s, min(s + chunk, total)) for s in range(0, total, chunk)]

    # Serial path: avoid the memmap + Pool startup cost when we'd only
    # process a handful of chunks anyway.
    if n_workers <= 1 or len(ranges) <= 1:
        objs = np.empty(total, dtype=np.float64)
        for start, stop in ranges:
            _compute_obj_range(objs, start, stop, spin, packed_terms, const_offset)
        return objs

    # Parallel path: back the objs array with a temp-file memmap so worker
    # processes can write to disjoint slices without IPC. The file is
    # unlinked immediately after creation — on Linux the mmap keeps it
    # alive until the returned array is freed.
    #
    # Prefer /dev/shm (RAM-backed tmpfs) over /tmp when it has room, so the
    # 8 GB-at-n=30 buffer never hits disk. Respects $TMPDIR / $HUBOLIB_TMPDIR
    # so slurm jobs can point us at the node's fast scratch if /dev/shm is
    # too small or absent.
    tmp_dir = (
        os.environ.get("HUBOLIB_TMPDIR")
        or (
            "/dev/shm" if (
                os.path.isdir("/dev/shm")
                and _dir_has_space("/dev/shm", total * 8 + (1 << 30))
            ) else None
        )
        or os.environ.get("TMPDIR")
        or tempfile.gettempdir()
    )
    fd, tmp_path = tempfile.mkstemp(
        prefix="hubolib_enum_", suffix=".f64", dir=tmp_dir,
    )
    os.close(fd)
    try:
        # Size the file and zero-init (np.memmap mode='w+' does this).
        objs_mm = np.memmap(
            tmp_path, dtype=np.float64, mode="w+", shape=(total,),
        )
        objs_mm.flush()
        del objs_mm  # workers will reopen via _enum_worker_init

        ctx = mp.get_context("fork")
        with ctx.Pool(
            processes=min(n_workers, len(ranges)),
            initializer=_enum_worker_init,
            initargs=(tmp_path, total, spin, packed_terms, const_offset),
        ) as pool:
            # Consume eagerly so any worker exception surfaces here.
            for _ in pool.imap_unordered(_enum_worker_chunk, ranges, chunksize=1):
                pass

        # Return a regular array so downstream code (UMAP, LM check) doesn't
        # have to special-case memmap views. Read once into RAM, then drop
        # the temp file.
        objs_mm = np.memmap(
            tmp_path, dtype=np.float64, mode="r", shape=(total,),
        )
        objs = np.array(objs_mm, dtype=np.float64)
        del objs_mm
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass
    return objs


def find_local_minima(
    assignments: np.ndarray | None,
    objectives: np.ndarray,
    inst: HuboInstance,
    *,
    enumerated: bool = False,
) -> np.ndarray:
    """Boolean mask of local minima (no single-variable flip decreases obj).

    When `enumerated=True`, `assignments` is ignored and the check is run
    purely on `objectives`, which must hold the full 2^n lexicographic
    enumeration. We use a stride-based pairing (each bit's neighbor partners
    live as adjacent halves under the right reshape) so that no n × 2^n index
    temporary is materialised — necessary at n=30 where the XOR approach
    would need ~16 GB of scratch.

    Otherwise we fall back to per-point flip evaluation (slow, only suitable
    for samples).
    """

    n = inst.n_vars

    if enumerated:
        assert len(objectives) == (1 << n), "enumerated=True requires |objs|=2^n"
        return _local_minima_strided(objectives, n)

    assert assignments is not None, "non-enumerated path needs assignments"
    m = len(assignments)
    is_local_min = np.ones(m, dtype=bool)
    spin = inst.var_type in ("SPIN", "HUSO")
    for k in range(m):
        x = assignments[k].copy()
        obj = objectives[k]
        for i in range(n):
            x_flip = x.copy()
            x_flip[i] = -x_flip[i] if spin else 1 - x_flip[i]
            if eval_objective(x_flip, inst) < obj - 1e-10:
                is_local_min[k] = False
                break
    return is_local_min


def _local_minima_strided(
    objs: np.ndarray, n: int, tol: float = 1e-10
) -> np.ndarray:
    """LM mask for a full 2^n enumeration without n × 2^n scratch arrays.

    For bit position p (mask = 1<<p), an index k and its single-flip neighbor
    k^mask differ only in bit p. Under the `_all_assignments` lex ordering,
    those pairs are exactly adjacent halves of every length-(2^(p+1)) block,
    so a reshape to (-1, 2, 2^p) lets us compare ``v[:, 0, :]`` against
    ``v[:, 1, :]`` in a single vectorised step per bit.

    Peak working set: ~|objs| (float64) for the +tol broadcast plus the bool
    comparison result (~|objs|/8); at n=30 that's roughly 12 GB on top of the
    8 GB `objs` buffer, versus ~32 GB for the XOR-with-index approach.
    """
    total = len(objs)
    assert total == (1 << n)
    is_lm = np.ones(total, dtype=bool)
    for i in range(n):
        p = n - 1 - i
        half = 1 << p
        v = objs.reshape(-1, 2, half)
        lv = is_lm.reshape(-1, 2, half)
        zeros = v[:, 0, :]
        ones = v[:, 1, :]
        lv[:, 0, :] &= zeros <= ones + tol
        lv[:, 1, :] &= ones <= zeros + tol
    return is_lm
