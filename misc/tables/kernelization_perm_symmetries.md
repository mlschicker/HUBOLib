# Permutation symmetry generators per family

Detected by nauty on the colored incidence graph. Costas n>=7 was excluded 
(nauty too slow). Each generator yields one symmetry-breaking cut downstream.

|                   family | n_scanned | n_with_symmetry | share_with_symmetry | max_generators | median_generators | total_generators | mean_detect_ms |
|                      --- |       --- |             --- |                 --- |            --- |               --- |              --- |            --- |
|                01-p-spin |        32 |               0 |                 0.0 |              0 |               0.0 |                0 |            0.3 |
|            02-labs-golay |        26 |              26 |               100.0 |              7 |               1.0 |               86 |           51.8 |
|           03-max-xor-sat |        42 |               1 |                 2.0 |              1 |               0.0 |                1 |            0.4 |
|     04-mixed-spin-cauchy |        16 |               0 |                 0.0 |              0 |               0.0 |                0 |            0.4 |
|         05-sourlas-codes |        32 |               0 |                 0.0 |              0 |               0.0 |                0 |            0.4 |
|         06-costas-arrays |         2 |               2 |               100.0 |              7 |               7.0 |               14 |           27.4 |
| 07-densest-subhypergraph |        16 |               1 |                 6.0 |              1 |               0.0 |                1 |           14.7 |
|        08-cover-problems |        16 |               0 |                 0.0 |              0 |               0.0 |                0 |           46.2 |
|           09-random-hubo |        16 |               0 |                 0.0 |              0 |               0.0 |                0 |            0.5 |
|     10-random-spin-glass |        16 |               0 |                 0.0 |              0 |               0.0 |                0 |            0.7 |

## Top instances by generator count

|           family |  instance_short | n_vars_init | n_terms_init | n_perm_generators | perm_detect_ms |
|              --- |             --- |         --- |          --- |               --- |            --- |
|    02-labs-golay | golay_L007.hubo |          14 |          135 |                 7 |           0.67 |
|    02-labs-golay | golay_L006.hubo |          12 |           81 |                 7 |           0.32 |
|    02-labs-golay | golay_L010.hubo |          20 |          425 |                 7 |           6.86 |
|    02-labs-golay | golay_L011.hubo |          22 |          575 |                 7 |           9.36 |
|    02-labs-golay | golay_L009.hubo |          18 |          304 |                 7 |           2.35 |
|    02-labs-golay | golay_L008.hubo |          16 |          208 |                 7 |           1.26 |
|    02-labs-golay | golay_L012.hubo |          24 |          756 |                 7 |          13.36 |
|    02-labs-golay | golay_L013.hubo |          26 |          972 |                 7 |          35.74 |
|    02-labs-golay | golay_L014.hubo |          28 |         1225 |                 7 |          64.56 |
|    02-labs-golay | golay_L015.hubo |          30 |         1519 |                 7 |          86.32 |
| 06-costas-arrays | costas_n05.hubo |          25 |          741 |                 7 |           4.69 |
| 06-costas-arrays | costas_n06.hubo |          36 |         2252 |                 7 |          50.17 |
|    02-labs-golay |  labs_L020.hubo |          20 |          615 |                 1 |           3.70 |
|    02-labs-golay |  labs_L021.hubo |          21 |          715 |                 1 |           7.36 |
|    02-labs-golay |  labs_L024.hubo |          24 |         1078 |                 1 |          42.59 |