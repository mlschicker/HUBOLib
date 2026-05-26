PROBLEM_REPOS = {
    "01-labs": {
        "native_spin": {
            "labs": [
                "labs_10.hubo",
                "labs_15.hubo",
                "labs_20.hubo",
                "labs_25.hubo",
                "labs_30.hubo",
                "labs_35.hubo",
                "labs_40.hubo",
                "labs_45.hubo",
                "labs_50.hubo",
            ]
        }
    },
    "02-maxcut": {
        "native_spin": {
            "maxcut": [
                "maxcut_n10_sparse.hubo",
                "maxcut_n10_dense.hubo",
                "maxcut_n30_sparse.hubo",
                "maxcut_n30_dense.hubo",
                "maxcut_n50.hubo",
                "maxcut_n100_sparse.hubo",
            ]
        }
    },
    "03-maxsat": {
        "native_spin": {
            "partition": [
                "partition_n10_w20.hubo",
                "partition_n10_w1000.hubo",
                "partition_n30.hubo",
                "partition_n50.hubo",
                "partition_n100.hubo",
            ],
            "random_spin": [
                "random_spin_n10_d3.hubo",
                "random_spin_n30_d5.hubo",
            ],
        },
        "native_bin": {
            "random_bin": [
                "random_bin_n10_d2.hubo",
                "random_bin_n30_d4.hubo",
                "random_bin_n50_d2.hubo",
                "random_bin_n50_d6.hubo",
                "random_bin_n100_d3.hubo",
            ]
        },
    },
}

NATIVE_BIN_PROBLEMS = PROBLEM_REPOS["03-maxsat"]["native_bin"]
NATIVE_SPIN_PROBLEMS = {
    **PROBLEM_REPOS["01-labs"]["native_spin"],
    **PROBLEM_REPOS["02-maxcut"]["native_spin"],
    **PROBLEM_REPOS["03-maxsat"]["native_spin"],
}
