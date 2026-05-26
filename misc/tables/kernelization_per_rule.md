# Kernelization rule contribution (cumulative, all rules on)

Total variables fixed per rule across the family. Each variable is counted under the rule that *first* fixed it (because cumulative passes only ever observe fresh fixes from newly-enabled rules).

|                   family | n_instances | vars_init | vars_fixed | var_pct_fixed | by_dominance | by_roof_duality | by_coupling | by_sflip |
|                      --- |         --- |       --- |        --- |           --- |          --- |             --- |         --- |      --- |
|                01-p-spin |          32 |      1360 |         16 |           1.2 |            0 |               0 |           0 |       16 |
|            02-labs-golay |          26 |       650 |         62 |           9.5 |            0 |               0 |           0 |       62 |
|           03-max-xor-sat |          42 |      1890 |         44 |           2.3 |            0 |               0 |           0 |       44 |
|     04-mixed-spin-cauchy |          16 |       720 |          4 |           0.6 |            4 |               0 |           0 |        0 |
|         05-sourlas-codes |          32 |      1440 |         16 |           1.1 |            0 |               0 |           0 |       16 |
|         06-costas-arrays |           6 |       355 |          0 |           0.0 |            0 |               0 |           0 |        0 |
| 07-densest-subhypergraph |          16 |       720 |          0 |           0.0 |            0 |               0 |           0 |        0 |
|        08-cover-problems |          16 |      8000 |          0 |           0.0 |            0 |               0 |           0 |        0 |
|           09-random-hubo |          16 |       720 |        181 |          25.1 |          113 |              68 |           0 |        0 |
|     10-random-spin-glass |          16 |       720 |          9 |           1.2 |            0 |               0 |           0 |        9 |