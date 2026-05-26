# PACE 2025 Instance Conversion Setup

## Overview

Hitting Set and Dominating Set instances have been configured to convert from PACE 2025 formats to HUBO format using Rust builders from the Hues solver project.

## Architecture

### Converters

| Problem | Input Format | Output Format | Rust Source |
|---------|------------|---------------|------------|
| **Hitting Set** | PACE `.hgr` (hypergraph) | HUBO `.hubo` | `hs.rs` |
| **Dominating Set** | PACE `.gr` (graph) | HUBO `.hubo` | `ds.rs` |

Both converters are implemented in Rust and compiled from the Hues project.

### Built Binaries

```
${HUES_ROOT}/target/release/examples/hs
${HUES_ROOT}/target/release/examples/ds
```

### Source Files

```
HUBOLib/instances/06-hitting-set/models/hs.rs
HUBOLib/instances/07-dominating-set/models/ds.rs
```

## Quick Start

### Convert Hitting Set Instances

```bash
# Single instance
${HUES_ROOT}/target/release/examples/hs input.hgr output.hubo

# Batch conversion
bash instances/06-hitting-set/models/convert_all_hs.sh

# Via generate.sh
./instances/06-hitting-set/scripts/generate.sh
```

### Convert Dominating Set Instances

```bash
# Single instance
${HUES_ROOT}/target/release/examples/ds input.gr output.hubo

# Batch conversion
bash instances/07-dominating-set/models/convert_all_ds.sh

# Via generate.sh
./instances/07-dominating-set/scripts/generate.sh
```

## Conversion Process

### Hitting Set (`hs.rs`)

**Input:** PACE 2025 `.hgr` format
```
c Comments
p hs <n_vertices> <n_sets>
1 2 3
2 4 5
3 6
...
```

**Penalty Encoding:**
```
min Σ x_v + P * Σ_sets ∏_vertices (1 - x_v)
```

**Output:** HUBO format (binary variables)

### Dominating Set (`ds.rs`)

**Input:** PACE 2025 `.gr` format  
```
c Comments
p ds <n_vertices> <n_edges>
1 2
1 3
2 3
...
```

**Penalty Encoding:**
```
min Σ x_v + P * Σ_vertices ∏_{neighbors∪{v}} (1 - x_v)
```

**Output:** HUBO format (binary variables)

## Data Sources

### Hitting Set Instances (PACE 2025)
- Upstream: https://github.com/MarioGrobler/PACE2025-instances (`hs/test/`)
- Local path: `${PACE_HS_DIR}` (see [Environment Variables](#environment-variables))
- Total size: ~1.5 GB
- Instance count: 500+ `.hgr` files

### Dominating Set Instances (PACE 2025)
- Upstream: https://github.com/MarioGrobler/PACE2025-instances (`ds/test/`)
- Local path: `${PACE_DS_DIR}` (see [Environment Variables](#environment-variables))
- Total size: ~1.1 GB
- Instance count: 500+ `.gr` files

## Configuration

### Environment Variables

```bash
# Hues project location (sibling of HUBOLib by convention)
export HUES_ROOT=/path/to/hues

# PACE 2025 instance directories
export PACE_HS_DIR=/path/to/PACE2025-instances/hs/test
export PACE_DS_DIR=/path/to/PACE2025-instances/ds/test

# Custom penalty coefficient (optional)
export PENALTY=150
```

### Output Locations

Converted instances are placed in:
```
HUBOLib/instances/06-hitting-set/instances/
HUBOLib/instances/07-dominating-set/instances/
```

## Script Components

### Batch Conversion Scripts

- **`convert_all_hs.sh`** - Batch convert all PACE HS instances
- **`convert_all_ds.sh`** - Batch convert all PACE DS instances

Features:
- Automatically builds Rust converters if needed
- Progress indication for large files (>10MB)
- Parallel-ready design
- Supports custom penalty via `PENALTY` env var

### Generation Wrappers

- **`06-hitting-set/scripts/generate.sh`** - Entry point for HS conversion
- **`07-dominating-set/scripts/generate.sh`** - Entry point for DS conversion

These are called by the benchmark library's orchestration scripts.

## Building Converters from Source

### Build individually

```bash
cd "$HUES_ROOT"
cargo build --example hs --release
cargo build --example ds --release
```

### Build both

```bash
cd "$HUES_ROOT"
cargo build --examples --release
```

Binaries appear in `target/release/examples/`

## Usage Examples

### Single Instance Conversion

```bash
# Default penalty (n+1)
"$HUES_ROOT/target/release/examples/hs" \
  "$PACE_HS_DIR/simple.hgr" \
  output.hubo

# Custom penalty value
"$HUES_ROOT/target/release/examples/hs" \
  input.hgr output.hubo 250
```

### Batch Conversion

```bash
# Convert all HS instances (may take hours for full set)
export PACE_HS_DIR=/path/to/PACE2025-instances/hs/test
bash instances/06-hitting-set/models/convert_all_hs.sh

# Convert all DS instances
export PACE_DS_DIR=/path/to/PACE2025-instances/ds/test
bash instances/07-dominating-set/models/convert_all_ds.sh
```

### Parallel Conversion (with GNU parallel)

```bash
# Hitting Set
find "$PACE_HS_DIR" -name "*.hgr" -print0 | \
  xargs -0 -P 4 -I {} \
  "$HUES_ROOT/target/release/examples/hs" {} \
  instances/06-hitting-set/instances/{/.}.hubo

# Dominating Set
find "$PACE_DS_DIR" -name "*.gr" -print0 | \
  xargs -0 -P 4 -I {} \
  "$HUES_ROOT/target/release/examples/ds" {} \
  instances/07-dominating-set/instances/{/.}.hubo
```

## Documentation

Detailed conversion guides available in:
- `instances/06-hitting-set/models/CONVERSION_GUIDE.md`
- `instances/06-hitting-set/README.md`
- `instances/07-dominating-set/README.md`

## Penalty Method Details

### Hitting Set

Each uncovered hyperedge contributes a penalty term proportional to P.
With P = n+1, any solution that fails to cover all sets incurs
penalty > cost of any feasible solution.

### Dominating Set

Each uncovered vertex (neither chosen nor has neighbor chosen) 
contributes penalty term. With P = n+1, any infeasible solution
is more expensive than any valid dominating set.

## Performance Notes

- Conversion time scales with instance complexity
- Large instances (>10MB) may take seconds to convert
- Full batch conversion of ~1000 instances: may require hours
- Sequential conversion bottleneck: consider parallelization for large batches

## Troubleshooting

### Converter binary not found

```bash
cd "$HUES_ROOT"
cargo build --example hs --release  # or ds
```

### PACE directory not found

Verify paths:
```bash
ls "$PACE_HS_DIR"/*.hgr | head
ls "$PACE_DS_DIR"/*.gr | head
```

### Permission denied on scripts

```bash
chmod +x instances/06-hitting-set/scripts/*.sh
chmod +x instances/07-dominating-set/scripts/*.sh
chmod +x instances/06-hitting-set/models/convert_*.sh
chmod +x instances/07-dominating-set/models/convert_*.sh
```

## Next Steps

1. **Generate instances**: Run conversion scripts to populate HUBO instances
2. **Collect metrics**: Use `scripts/collect_metrics.py` to analyze converted instances
3. **Benchmark**: Run solvers via `scripts/run_benchmarks.sh`
4. **Compare**: Analyze results alongside other problem families (01-05)
