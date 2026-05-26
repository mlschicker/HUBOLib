from __future__ import annotations

import itertools
import re
import warnings
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MaxNLocator

from .common import OUT_DIR, REPO_ROOT, ensure_out_dir
from .hubo import (
    _indices_to_assignments,
    enumerate_objectives_chunked,
    find_local_minima,
    parse_hubo,
    sample_solutions,
)

_CLASS_DIR_RE = re.compile(r"^\d{2}-")

# Shared colormap for both heatmaps — same `viridis` as the UMAP scatter /
# objective colorbar, so the whole figure reads in a single colour language.
_HEATMAP_CMAP = "viridis"

# Repos to exclude from per-class UMAP plots (kept on disk for reference only).
_EXCLUDED_REPO_SUFFIXES: tuple[str, ...] = ("random-spin-glass",)


def _is_excluded_repo(name: str) -> bool:
    return any(name.endswith(suf) for suf in _EXCLUDED_REPO_SUFFIXES)


def _sample_extra_indices(
    n_total: int,
    budget: int,
    keep_idx: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Random indices in [0, n_total) disjoint from `keep_idx`, without ever
    allocating an `arange(n_total)`.

    At n=30, n_total = 2^30 and arange/setdiff1d would burn ~16 GB of
    scratch. For our use the budget is at most `umap_max_points` ≈ 8192, so
    rejection sampling lands in essentially one batch.
    """
    keep_set = set(int(i) for i in keep_idx)
    extras: set[int] = set()
    while len(extras) < budget:
        batch = rng.integers(
            0, n_total, size=budget * 2 + 64, dtype=np.int64,
        )
        for c in batch.tolist():
            if c not in keep_set and c not in extras:
                extras.add(c)
                if len(extras) >= budget:
                    break
    return np.fromiter(extras, dtype=np.int64, count=budget)


def _pair_coupling(inst) -> np.ndarray:
    """Symmetric n x n matrix J[i,j] = sum of |c_T| over terms T containing both i and j.

    Generalizes the Ising J matrix to HUBO: a degree-k term contributes |c_T|
    to each of its C(k,2) pairs. Diagonal is left at zero.
    """
    n = inst.n_vars
    J = np.zeros((n, n), dtype=np.float64)
    for indices, coeff in inst.terms:
        if len(indices) < 2:
            continue
        c = abs(float(coeff))
        for i, j in itertools.combinations(indices, 2):
            J[i, j] += c
            J[j, i] += c
    return J


def _landscape_cache_path(instance_path: Path) -> Path:
    """Cache lives alongside the output PDF so it's discoverable and shares
    lifecycle with the figure (delete the PDF → cache is obviously stale)."""
    return OUT_DIR / "instance_overview" / f"03_umap_{instance_path.stem}.cache.npz"


def _compute_landscape_arrays(
    instance_path: Path,
    max_enum: int,
    n_sample: int,
    umap_max_points: int,
    max_minima_per_kind: int,
    force_sample: bool,
) -> dict:
    """Heavy lifting: enumerate/sample → find minima → UMAP-embed.

    Returns a dict of plot-ready arrays + scalar stats that fits comfortably
    in memory (no full ``objs`` array — only its histogram + min/max), so it
    can be persisted via ``np.savez_compressed`` and replayed cheaply.
    """
    import umap as umap_module  # noqa: PLC0415

    inst = parse_hubo(instance_path)
    n = inst.n_vars
    spin = inst.var_type in ("SPIN", "HUSO")
    enumerated = (n <= max_enum) and not force_sample
    print(
        f"UMAP landscape: {instance_path.name}  "
        f"(n={n}, type={inst.var_type}, terms={len(inst.terms)}, "
        f"{'full enumeration' if enumerated else f'random sample ({n_sample})'})"
    )

    rng = np.random.default_rng(42)

    if enumerated:
        # Chunked path: never materialise the (2^n × n) assignment matrix.
        # The UMAP subset (at most `umap_max_points` rows) is reconstructed on
        # demand from selected lex indices, keeping peak memory at ~|objs|.
        objs = enumerate_objectives_chunked(inst)
        is_local_min = find_local_minima(None, objs, inst, enumerated=True)
        n_total = objs.size
        A_sample = None
    else:
        A_sample, objs = sample_solutions(
            inst, max_enum=-1, n_sample=n_sample, rng=rng
        )
        # `enumerated=False` flip-eval is O(n_sample · n); fine for a few
        # thousand samples but not for 100k. We skip the LM annotation in the
        # sampled case (no rigorous notion of LM without neighbor coverage).
        is_local_min = np.zeros(len(A_sample), dtype=bool)
        n_total = len(A_sample)

    global_min_val = float(objs.min())
    global_min_mask = np.isclose(objs, global_min_val, atol=1e-9, rtol=0.0)
    n_global_full = int(global_min_mask.sum())
    # ``is_local_min`` includes every global minimum (a GM is, trivially, a
    # LM). Report the *non-global* LM count so the legend totals line up.
    n_lm_full = int((is_local_min & ~global_min_mask).sum())

    # Cap the input to UMAP itself: hamming UMAP on millions of points is
    # infeasible, and degenerate instances (Golay, symmetric Ising, …) can
    # easily produce 10⁴–10⁵ LMs that bog UMAP/the PDF renderer down. We
    # therefore cap each minima kind at `max_minima_per_kind` via random
    # subsampling, then fill the remaining quota with random non-minimum
    # samples. The print line below reports exactly how many of each were
    # drawn so the figure caption can quote it.
    gm_idx_full = np.where(global_min_mask)[0]
    lm_only_idx_full = np.where(is_local_min & ~global_min_mask)[0]

    if gm_idx_full.size > max_minima_per_kind:
        gm_keep = rng.choice(
            gm_idx_full, size=max_minima_per_kind, replace=False,
        )
    else:
        gm_keep = gm_idx_full

    if lm_only_idx_full.size > max_minima_per_kind:
        lm_keep = rng.choice(
            lm_only_idx_full, size=max_minima_per_kind, replace=False,
        )
    else:
        lm_keep = lm_only_idx_full

    minima_idx = np.unique(np.concatenate([gm_keep, lm_keep]))
    # Exclude *all* minima (not just the sampled ones) from the random-fill
    # pool so the cap is exact — otherwise a random point happening to land
    # on an uncapped LM would inflate the count past `max_minima_per_kind`.
    exclude_from_fill = np.unique(
        np.concatenate([gm_idx_full, lm_only_idx_full])
    )

    if n_total > umap_max_points or minima_idx.size > umap_max_points:
        budget = umap_max_points - minima_idx.size
        if budget > 0:
            extra = _sample_extra_indices(
                n_total, budget, exclude_from_fill, rng,
            )
            sel = np.sort(np.concatenate([minima_idx, extra]))
        else:
            sel = np.sort(minima_idx)
        objs_umap = objs[sel]
        is_local_min_umap = is_local_min[sel]
        global_min_mask_umap = global_min_mask[sel]
        n_lm_only_sel = int((is_local_min_umap & ~global_min_mask_umap).sum())
        n_gm_sel = int(global_min_mask_umap.sum())
        print(f"  UMAP on {len(sel):,} of {n_total:,} points "
              f"(local minima: {n_lm_only_sel}/{n_lm_full} sampled, "
              f"global minima: {n_gm_sel}/{n_global_full} sampled)")
        if enumerated:
            A_umap = _indices_to_assignments(sel, n, spin)
        else:
            A_umap = A_sample[sel]
    else:
        objs_umap = objs
        is_local_min_umap = is_local_min
        global_min_mask_umap = global_min_mask
        if enumerated:
            A_umap = _indices_to_assignments(np.arange(n_total), n, spin)
        else:
            A_umap = A_sample

    n_neighbors = min(15, max(2, len(A_umap) // 20))
    reducer = umap_module.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=0.1,
        metric="hamming",
        random_state=42,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        emb = reducer.fit_transform(A_umap.astype(float))

    # Histogram of the full objective set — precomputed here so the render
    # path never touches the (8 GB at n=30) `objs` array.
    hist_counts, hist_bin_edges = np.histogram(objs, bins=60)

    return {
        "emb": np.asarray(emb, dtype=np.float32),
        "objs_umap": np.asarray(objs_umap, dtype=np.float64),
        "is_local_min_umap": np.asarray(is_local_min_umap, dtype=bool),
        "global_min_mask_umap": np.asarray(global_min_mask_umap, dtype=bool),
        "J": _pair_coupling(inst),
        "hist_counts": hist_counts.astype(np.int64),
        "hist_bin_edges": hist_bin_edges.astype(np.float64),
        "obj_min": float(objs.min()),
        "obj_max": float(objs.max()),
        "global_min_val": global_min_val,
        "n_objs": int(objs.size),
        "n_total": int(n_total),
        "n_lm_full": n_lm_full,
        "n_global_full": n_global_full,
    }


def _render_landscape_figure(data: dict, instance_path: Path) -> plt.Figure:
    """Build the (rasterized-scatter + vector-text) figure from precomputed
    arrays. Cheap — no enumeration, no UMAP fit."""
    emb = np.asarray(data["emb"])
    objs_umap = np.asarray(data["objs_umap"])
    is_local_min_umap = np.asarray(data["is_local_min_umap"])
    global_min_mask_umap = np.asarray(data["global_min_mask_umap"])
    J = np.asarray(data["J"])
    hist_counts = np.asarray(data["hist_counts"])
    hist_bin_edges = np.asarray(data["hist_bin_edges"])
    obj_min = float(data["obj_min"])
    obj_max = float(data["obj_max"])
    global_min_val = float(data["global_min_val"])
    n_objs = int(data["n_objs"])
    n_lm_full = int(data["n_lm_full"])
    n_global_full = int(data["n_global_full"])

    fig = plt.figure(figsize=(15.8, 5.0))
    gs = fig.add_gridspec(
        1, 6,
        width_ratios=[3.4, 0.14, 0.8, 1.3, 0.5, 2.8],
        wspace=0.08,
    )
    ax_umap = fig.add_subplot(gs[0])
    ax_cb = fig.add_subplot(gs[1])
    # gs[2] empty: room for the histogram's y-axis tick labels.
    ax_hist = fig.add_subplot(gs[3])
    # gs[4] empty: spacer between histogram and coupling matrix.
    ax_heat = fig.add_subplot(gs[5])

    cmap = mpl.colormaps["viridis"]
    norm = mpl.colors.Normalize(vmin=obj_min, vmax=obj_max)

    # All three scatter layers (background dots, LM triangles, GM stars) are
    # composited into a single rasterized image via `set_rasterization_zorder`
    # below. Per-artist `rasterized=True` would emit one bitmap per artist,
    # each sized to the full pane (~270 KB compressed) — tripling file size.
    # Legend is bumped to zorder=20 so it stays vector and crisp.
    sc = ax_umap.scatter(
        emb[:, 0], emb[:, 1],
        c=objs_umap, cmap=cmap, norm=norm,
        s=6, alpha=0.55, linewidths=0,
        zorder=1,
    )

    lm_idx_emb = np.where(is_local_min_umap & ~global_min_mask_umap)[0]
    if lm_idx_emb.size:
        n_lm_plot = lm_idx_emb.size
        lm_label = (rf"local optima ({n_lm_plot} of {n_lm_full})"
                    if n_lm_plot < n_lm_full
                    else rf"local optima ({n_lm_full})")
        # White triangle with black edge stands out against any viridis color
        # (green-yellow mid range is the worst offender for filled green dots).
        ax_umap.scatter(
            emb[lm_idx_emb, 0], emb[lm_idx_emb, 1],
            c="white", s=22, marker="^",
            edgecolors="black", linewidths=0.5,
            label=lm_label,
            zorder=4,
        )

    gm_idx_emb = np.where(global_min_mask_umap)[0]
    if gm_idx_emb.size:
        n_gm_plot = gm_idx_emb.size
        gm_label = (rf"global optima ({n_gm_plot} of {n_global_full})"
                    if n_gm_plot < n_global_full
                    else rf"global optima ({n_global_full})")
        ax_umap.scatter(
            emb[gm_idx_emb, 0], emb[gm_idx_emb, 1],
            c="gold", s=90, marker="*",
            edgecolors="black", linewidths=0.4,
            label=gm_label,
            zorder=5,
        )

    # Anything below zorder=10 in this axes is flattened into a single bitmap
    # at savefig dpi — turns up-to-4k vector markers into ~zero overhead on
    # top of the existing scatter bitmap.
    ax_umap.set_rasterization_zorder(10)

    ax_umap.set_xticks([])
    ax_umap.set_yticks([])
    ax_umap.set_xlabel(r"UMAP$_1$")
    ax_umap.set_ylabel(r"UMAP$_2$")
    for sp in ax_umap.spines.values():
        sp.set_color("0.7")
    leg = ax_umap.legend(loc="upper right", fontsize=9, frameon=True,
                         facecolor="white", edgecolor="0.85")
    leg.set_zorder(20)

    cb = fig.colorbar(sc, cax=ax_cb)
    cb.set_ticks([])  # values are shown on the histogram y-axis instead
    cb.outline.set_visible(False)
    # Label sits in the spacer column to the right of the colorbar; the
    # histogram y-axis carries the numeric scale.
    cb.set_label(r"Objective value")

    # Horizontal histogram: binned counts in percent of all solutions.
    bin_centers = 0.5 * (hist_bin_edges[:-1] + hist_bin_edges[1:])
    bin_widths = np.diff(hist_bin_edges)
    ax_hist.barh(
        bin_centers, hist_counts * (100.0 / n_objs), height=bin_widths,
        color="#4878d0", alpha=0.85, edgecolor="none",
        align="center",
    )
    ax_hist.axhline(
        global_min_val, color="gold", lw=1.6, alpha=0.95, zorder=3,
    )

    ax_hist.set_ylim(obj_min, obj_max)
    ax_hist.set_xlabel(r"Frequency [\%]" if mpl.rcParams["text.usetex"]
                       else r"Frequency [%]")
    ax_hist.tick_params(axis="y", left=True, labelleft=True, color="0.7")
    for sp in ax_hist.spines.values():
        sp.set_color("0.7")

    # Pairwise variable coupling matrix.
    jmax = float(J.max()) if J.size and J.max() > 0 else 1.0
    im = ax_heat.imshow(
        J, aspect="equal", cmap=_HEATMAP_CMAP, vmin=0, vmax=jmax,
        interpolation="nearest",
        rasterized=True,
    )
    ax_heat.set_xlabel(r"Variable index $j$")
    ax_heat.set_ylabel(r"Variable index $i$")
    ax_heat.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax_heat.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax_heat.tick_params(axis="both", which="both", length=0)
    ax_heat.grid(False, which="both")
    for sp in ax_heat.spines.values():
        sp.set_visible(False)
    cb_heat = fig.colorbar(im, ax=ax_heat, pad=0.04, shrink=0.85)
    cb_heat.set_label(r"Pair-coupling strength $\sum_{T\ni i,j}\,|c_T|$")
    cb_heat.outline.set_visible(False)

    return fig


def plot_umap_landscape(
    instance_path: str | Path | None = None,
    max_enum: int = 30,
    n_sample: int = 2048,
    umap_max_points: int = 8192,
    max_minima_per_kind: int = 2000,
    force_sample: bool = False,
    save: bool = True,
    use_cache: bool = True,
    force_recompute: bool = False,
) -> plt.Figure:
    """UMAP 2-D embedding of solution space for one instance + hist/heat strip.

    Exports to PDF by default. When 2^n exceeds `umap_max_points`, the UMAP
    projection uses a random subsample (with local minima and the global min
    always preserved); the histogram and frequency strip still reflect the full
    enumerated/sampled set.

    ``force_sample=True`` skips full enumeration even when n <= max_enum — used
    for problem families (e.g. cover problems) where instances are too large to
    enumerate and we want a uniform sampling treatment.

    ``use_cache`` (default True): persist the plot-ready arrays (embedding,
    histogram, coupling matrix, minima masks) to ``*.cache.npz`` next to the
    output PDF. A subsequent call hits the cache and skips the enumeration +
    UMAP fit, so iterating on plot styling is seconds rather than minutes/hours.
    ``force_recompute=True`` ignores any existing cache and re-runs from scratch
    (still writes the new cache when ``use_cache`` is True).
    """

    try:
        import umap  # noqa: PLC0415,F401
    except ImportError:
        print("umap-learn not installed — skipping UMAP plot.  pip install umap-learn")
        return None  # type: ignore[return-value]

    if instance_path is None:
        candidates = sorted(REPO_ROOT.rglob("*.hubo"))
        spin = [p for p in candidates if "spin" in p.name.lower() or "pspin" in p.name.lower()]
        instance_path = spin[0] if spin else candidates[0]

    instance_path = Path(instance_path)
    cache_path = _landscape_cache_path(instance_path)

    data: dict | None = None
    if use_cache and not force_recompute and cache_path.exists():
        try:
            with np.load(cache_path, allow_pickle=False) as npz:
                data = {k: npz[k] for k in npz.files}
            print(f"UMAP landscape: {instance_path.name}  (cache hit → {cache_path.name})")
        except Exception as exc:
            print(f"  cache read failed ({exc}); recomputing")
            data = None

    if data is None:
        data = _compute_landscape_arrays(
            instance_path=instance_path,
            max_enum=max_enum,
            n_sample=n_sample,
            umap_max_points=umap_max_points,
            max_minima_per_kind=max_minima_per_kind,
            force_sample=force_sample,
        )
        if use_cache:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(cache_path, **data)
            print(f"  cached → {cache_path}")

    fig = _render_landscape_figure(data, instance_path)

    if save:
        out_dir = OUT_DIR / "instance_overview"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_name = f"03_umap_{instance_path.stem}.pdf"
        # 200 dpi on the rasterized layers (scatter+markers, heatmap) keeps
        # the file ~2-3× smaller than 300 dpi without visible loss in any
        # screen viewer — vector text/axes are unaffected.
        fig.savefig(out_dir / out_name, dpi=200)
        print(f"Saved → {out_dir}/{out_name}")

    return fig


def _smallest_instances(
    class_dir: Path, k: int = 2, max_n_vars: int | None = None,
) -> list[Path]:
    """Return up to `k` .hubo files in `class_dir` with the smallest n_vars.

    Some families ship the same .hubo under both `instances/` and
    `models/<encoding>/instances/`; we dedupe by filename stem so we don't
    enumerate the same problem twice. Ties on n_vars are broken
    alphabetically by path for determinism.

    If `max_n_vars` is given, instances above that cap are excluded entirely
    — used when the caller plans to enumerate and wants to avoid picking up
    an instance whose `2^n` blows out of memory.
    """
    catalog: list[tuple[int, Path]] = []
    seen_stems: set[str] = set()
    for hubo in sorted(class_dir.rglob("*.hubo"), key=lambda p: str(p)):
        if hubo.stem in seen_stems:
            continue
        try:
            n = parse_hubo(hubo).n_vars
        except Exception:
            continue
        seen_stems.add(hubo.stem)
        if max_n_vars is not None and n > max_n_vars:
            continue
        catalog.append((n, hubo))
    catalog.sort(key=lambda t: (t[0], str(t[1])))
    return [p for _, p in catalog[:k]]


# Family substrings that should be sampled rather than enumerated regardless
# of n_vars. Cover problems are the only one today (n=500), but more can be
# added without touching `plot_umap_landscape`.
_SAMPLE_ONLY_FAMILIES: tuple[str, ...] = ("cover-problems",)


def _family_is_sample_only(family_name: str) -> bool:
    return any(token in family_name for token in _SAMPLE_ONLY_FAMILIES)


def list_selected_instances(
    instances_per_class: int = 2,
    max_enum: int = 30,
) -> list[tuple[Path, bool]]:
    """Return the (instance_path, force_sample) pairs that `plot_umap_per_class`
    would process — used by the slurm driver to enumerate work units before
    submission.

    Families flagged as sample-only get their `instances_per_class` smallest
    instances regardless of size. Other families are capped at `max_enum`
    variables so the enumeration actually fits in memory.
    """
    class_dirs = sorted(
        d for d in REPO_ROOT.iterdir()
        if d.is_dir() and _CLASS_DIR_RE.match(d.name) and not _is_excluded_repo(d.name)
    )
    pairs: list[tuple[Path, bool]] = []
    for class_dir in class_dirs:
        force_sample = _family_is_sample_only(class_dir.name)
        cap = None if force_sample else max_enum
        inst_paths = _smallest_instances(
            class_dir, k=instances_per_class, max_n_vars=cap,
        )
        if not inst_paths:
            continue
        for inst_path in inst_paths:
            pairs.append((inst_path, force_sample))
    return pairs


def plot_umap_per_class(
    max_enum: int = 30,
    n_sample: int = 2048,
    sample_only_n_sample: int = 100_000,
    instances_per_class: int = 2,
    save: bool = True,
) -> list[plt.Figure]:
    """Run plot_umap_landscape on the smallest `instances_per_class` instances
    of each NN-* class.

    Classes are the top-level repo directories matching `^\\d{2}-`. For each
    class we pick the `instances_per_class` smallest `.hubo` files by n_vars.
    Instances with n <= `max_enum` get a full enumeration (chunked so the
    n × 2^n assignment matrix never lives in memory at once). Families flagged
    as sample-only (e.g. cover problems with n=500) instead draw
    `sample_only_n_sample` random assignments — used both because their
    instances are too large to enumerate and because the resulting cloud is
    still informative for the UMAP/histogram view.
    """

    class_dirs = sorted(
        d for d in REPO_ROOT.iterdir()
        if d.is_dir() and _CLASS_DIR_RE.match(d.name) and not _is_excluded_repo(d.name)
    )
    if not class_dirs:
        print(f"No NN-* class directories found under {REPO_ROOT}")
        return []

    figs: list[plt.Figure] = []
    for class_dir in class_dirs:
        force_sample = _family_is_sample_only(class_dir.name)
        cap = None if force_sample else max_enum
        inst_paths = _smallest_instances(
            class_dir, k=instances_per_class, max_n_vars=cap,
        )
        if not inst_paths:
            print(f"[{class_dir.name}] no .hubo files found — skipping")
            continue
        effective_n_sample = sample_only_n_sample if force_sample else n_sample
        for inst_path in inst_paths:
            print(f"[{class_dir.name}] using {inst_path.relative_to(REPO_ROOT)}"
                  f"{' (sample-only)' if force_sample else ''}")
            fig = plot_umap_landscape(
                instance_path=inst_path,
                max_enum=max_enum,
                n_sample=effective_n_sample,
                force_sample=force_sample,
                save=save,
            )
            if fig is not None:
                figs.append(fig)
                if save:
                    # Free per-instance figure + interim arrays before the
                    # next — n=30 enumerations peak around ~12 GB each.
                    plt.close(fig)
    return figs
