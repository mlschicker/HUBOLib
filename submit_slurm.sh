# Pre-baked sbatch invocations for every problem family × solver.
#
# Each line submits one slurm array job: $HUBO_DIR/*.hubo → $OUT_DIR.
# Array size is family_count - 1 (one task per .hubo).
#
# Encodings: 01–05 produce spin .hubo (models/spin/instances/),
#            06–09 produce binary .hubo (models/hubo/instances/).
#
# Generate everything first via ./misc/scripts/generate_all.sh.

# QBPP
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/qbpp/                sbatch --array=0-31 --job-name=01-qbpp ./run_qbpp.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/qbpp/            sbatch --array=0-25 --job-name=02-qbpp ./run_qbpp.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/qbpp/           sbatch --array=0-41 --job-name=03-qbpp ./run_qbpp.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/qbpp/     sbatch --array=0-15 --job-name=04-qbpp ./run_qbpp.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/qbpp/         sbatch --array=0-31 --job-name=05-qbpp ./run_qbpp.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/qbpp/         sbatch --array=0-5  --job-name=06-qbpp ./run_qbpp.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/qbpp/ sbatch --array=0-15 --job-name=07-qbpp ./run_qbpp.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/qbpp/        sbatch --array=0-15 --job-name=08-qbpp ./run_qbpp.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/qbpp/           sbatch --array=0-15 --job-name=09-qbpp ./run_qbpp.sh

# SCIP
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/scip/                sbatch --array=0-31 --job-name=01-scip ./run_scip.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/scip/            sbatch --array=0-25 --job-name=02-scip ./run_scip.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/scip/           sbatch --array=0-41 --job-name=03-scip ./run_scip.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/scip/     sbatch --array=0-15 --job-name=04-scip ./run_scip.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/scip/         sbatch --array=0-31 --job-name=05-scip ./run_scip.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/scip/         sbatch --array=0-5  --job-name=06-scip ./run_scip.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/scip/ sbatch --array=0-15 --job-name=07-scip ./run_scip.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/scip/        sbatch --array=0-15 --job-name=08-scip ./run_scip.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/scip/           sbatch --array=0-15 --job-name=09-scip ./run_scip.sh

# SCIP spin
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/scip_spin/                sbatch --array=0-31 --job-name=01-scip_spin ./run_scip_spin.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/scip_spin/            sbatch --array=0-25 --job-name=02-scip_spin ./run_scip_spin.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/scip_spin/           sbatch --array=0-41 --job-name=03-scip_spin ./run_scip_spin.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/scip_spin/     sbatch --array=0-15 --job-name=04-scip_spin ./run_scip_spin.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/scip_spin/         sbatch --array=0-31 --job-name=05-scip_spin ./run_scip_spin.sh

# Gurobi
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/gurobi/                sbatch --array=0-31 --job-name=01-gurobi ./run_gurobi.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/gurobi/            sbatch --array=0-25 --job-name=02-gurobi ./run_gurobi.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/gurobi/           sbatch --array=0-41 --job-name=03-gurobi ./run_gurobi.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/gurobi/     sbatch --array=0-15 --job-name=04-gurobi ./run_gurobi.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/gurobi/         sbatch --array=0-31 --job-name=05-gurobi ./run_gurobi.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/gurobi/         sbatch --array=0-5  --job-name=06-gurobi ./run_gurobi.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/gurobi/ sbatch --array=0-15 --job-name=07-gurobi ./run_gurobi.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/gurobi/        sbatch --array=0-15 --job-name=08-gurobi ./run_gurobi.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/gurobi/           sbatch --array=0-15 --job-name=09-gurobi ./run_gurobi.sh

# Gurobi spin
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/gurobi_spin/                sbatch --array=0-31 --job-name=01-gurobi_spin ./run_gurobi_spin.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/gurobi_spin/            sbatch --array=0-25 --job-name=02-gurobi_spin ./run_gurobi_spin.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/gurobi_spin/           sbatch --array=0-41 --job-name=03-gurobi_spin ./run_gurobi_spin.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/gurobi_spin/     sbatch --array=0-15 --job-name=04-gurobi_spin ./run_gurobi_spin.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/gurobi_spin/         sbatch --array=0-31 --job-name=05-gurobi_spin ./run_gurobi_spin.sh

# HUES
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/hues/                sbatch --array=0-31 --job-name=01-hues ./run_hues.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/hues/            sbatch --array=0-25 --job-name=02-hues ./run_hues.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/hues/           sbatch --array=0-41 --job-name=03-hues ./run_hues.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/hues/     sbatch --array=0-15 --job-name=04-hues ./run_hues.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/hues/         sbatch --array=0-31 --job-name=05-hues ./run_hues.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/hues/         sbatch --array=0-5  --job-name=06-hues ./run_hues.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/hues/ sbatch --array=0-15 --job-name=07-hues ./run_hues.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/hues/        sbatch --array=0-15 --job-name=08-hues ./run_hues.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/hues/           sbatch --array=0-15 --job-name=09-hues ./run_hues.sh

# HUES sg
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/hues_sg/                sbatch --array=0-31 --job-name=01-hues_sg ./run_hues_sg.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/hues_sg/            sbatch --array=0-25 --job-name=02-hues_sg ./run_hues_sg.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/hues_sg/           sbatch --array=0-41 --job-name=03-hues_sg ./run_hues_sg.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/hues_sg      sbatch --array=0-15 --job-name=04-hues_sg ./run_hues_sg.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/hues_sg/         sbatch --array=0-31 --job-name=05-hues_sg ./run_hues_sg.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/hues_sg/         sbatch --array=0-5  --job-name=06-hues_sg ./run_hues_sg.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/hues_sg/ sbatch --array=0-15 --job-name=07-hues_sg ./run_hues_sg.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/hues_sg/        sbatch --array=0-15 --job-name=08-hues_sg ./run_hues_sg.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/hues_sg/           sbatch --array=0-15 --job-name=09-hues_sg ./run_hues_sg.sh

# XPRESS
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/xpress/                sbatch --array=0-31 --job-name=01-xpress ./run_xpress.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/xpress/            sbatch --array=0-25 --job-name=02-xpress ./run_xpress.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/xpress/           sbatch --array=0-41 --job-name=03-xpress ./run_xpress.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/xpress/     sbatch --array=0-15 --job-name=04-xpress ./run_xpress.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/xpress/         sbatch --array=0-31 --job-name=05-xpress ./run_xpress.sh
HUBO_DIR=./06-costas-arrays/models/hubo/instances/         OUT_DIR=./06-costas-arrays/results/xpress/         sbatch --array=0-5  --job-name=06-xpress ./run_xpress.sh
HUBO_DIR=./07-densest-subhypergraph/models/hubo/instances/ OUT_DIR=./07-densest-subhypergraph/results/xpress/ sbatch --array=0-15 --job-name=07-xpress ./run_xpress.sh
HUBO_DIR=./08-cover-problems/models/hubo/instances/        OUT_DIR=./08-cover-problems/results/xpress/        sbatch --array=0-15 --job-name=08-xpress ./run_xpress.sh
HUBO_DIR=./09-random-hubo/models/hubo/instances/           OUT_DIR=./09-random-hubo/results/xpress/           sbatch --array=0-15 --job-name=09-xpress ./run_xpress.sh

# XPRESS spin
HUBO_DIR=./01-p-spin/models/spin/instances/                OUT_DIR=./01-p-spin/results/xpress_spin/                sbatch --array=0-31 --job-name=01-xpress_spin ./run_xpress_spin.sh
HUBO_DIR=./02-labs-golay/models/spin/instances/            OUT_DIR=./02-labs-golay/results/xpress_spin/            sbatch --array=0-25 --job-name=02-xpress_spin ./run_xpress_spin.sh
HUBO_DIR=./03-max-xor-sat/models/spin/instances/           OUT_DIR=./03-max-xor-sat/results/xpress_spin/           sbatch --array=0-41 --job-name=03-xpress_spin ./run_xpress_spin.sh
HUBO_DIR=./04-mixed-spin-cauchy/models/spin/instances/     OUT_DIR=./04-mixed-spin-cauchy/results/xpress_spin/     sbatch --array=0-15 --job-name=04-xpress_spin ./run_xpress_spin.sh
HUBO_DIR=./05-sourlas-codes/models/spin/instances/         OUT_DIR=./05-sourlas-codes/results/xpress_spin/         sbatch --array=0-31 --job-name=05-xpress_spin ./run_xpress_spin.sh
