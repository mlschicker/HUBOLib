# Kernelization scan — per-family summary

Mean variable reduction (%) per family, by cumulative kernelization config.

|                   family | none | +dom |  +RD | +coup | +sflip |
|                      --- |  --- |  --- |  --- |   --- |    --- |
|                01-p-spin |  0.0 |  0.0 |  0.0 |   0.0 |    1.3 |
|            02-labs-golay |  0.0 |  0.0 |  0.0 |   0.0 |   10.6 |
|           03-max-xor-sat |  0.0 |  0.0 |  0.0 |   0.0 |    2.5 |
|     04-mixed-spin-cauchy |  0.0 |  0.5 |  0.5 |   0.5 |    0.5 |
|         05-sourlas-codes |  0.0 |  0.0 |  0.0 |   0.0 |    1.2 |
|         06-costas-arrays |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
| 07-densest-subhypergraph |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|        08-cover-problems |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|           09-random-hubo |  0.0 | 15.6 | 24.8 |  24.8 |   24.8 |
|     10-random-spin-glass |  0.0 |  0.0 |  0.0 |   0.0 |    1.3 |

## Mean term reduction (%)

|                   family | none | +dom |  +RD | +coup | +sflip |
|                      --- |  --- |  --- |  --- |   --- |    --- |
|                01-p-spin |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|            02-labs-golay |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|           03-max-xor-sat |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|     04-mixed-spin-cauchy |  0.0 |  0.3 |  0.3 |   0.3 |    0.3 |
|         05-sourlas-codes |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|         06-costas-arrays |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
| 07-densest-subhypergraph |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|        08-cover-problems |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |
|           09-random-hubo |  0.0 | 13.1 | 23.5 |  23.5 |   23.5 |
|     10-random-spin-glass |  0.0 |  0.0 |  0.0 |   0.0 |    0.0 |

## Mean kernelization rounds

|                   family | none | +dom |  +RD | +coup | +sflip |
|                      --- |  --- |  --- |  --- |   --- |    --- |
|                01-p-spin | 0.00 | 0.00 | 0.00 |  0.00 |   0.50 |
|            02-labs-golay | 0.00 | 0.00 | 0.00 |  0.00 |   1.00 |
|           03-max-xor-sat | 0.00 | 0.00 | 0.00 |  0.00 |   0.81 |
|     04-mixed-spin-cauchy | 0.00 | 0.19 | 0.19 |  0.19 |   0.19 |
|         05-sourlas-codes | 0.00 | 0.00 | 0.00 |  0.00 |   0.50 |
|         06-costas-arrays | 0.00 | 0.00 | 0.00 |  0.00 |   0.00 |
| 07-densest-subhypergraph | 0.00 | 0.00 | 0.00 |  0.00 |   0.00 |
|        08-cover-problems | 0.00 | 0.00 | 0.00 |  0.00 |   0.00 |
|           09-random-hubo | 0.00 | 2.00 | 2.25 |  2.25 |   2.25 |
|     10-random-spin-glass | 0.00 | 0.00 | 0.00 |  0.00 |   0.56 |

## Mean wall-clock per kernelization call (ms)

|                   family |  none |  +dom |   +RD |  +coup | +sflip |
|                      --- |   --- |   --- |   --- |    --- |    --- |
|                01-p-spin | 0.001 | 0.005 | 0.006 |  3.854 |  8.243 |
|            02-labs-golay | 0.003 | 0.028 | 0.032 | 15.084 | 32.071 |
|           03-max-xor-sat | 0.001 | 0.005 | 0.008 |  5.335 | 11.328 |
|     04-mixed-spin-cauchy | 0.001 | 0.015 | 0.020 | 16.970 | 14.518 |
|         05-sourlas-codes | 0.001 | 0.005 | 0.005 |  4.524 |  9.107 |
|         06-costas-arrays | 0.049 | 0.287 | 0.255 |  0.373 |  0.344 |
| 07-densest-subhypergraph | 0.004 | 0.021 | 0.242 |  0.300 |  0.154 |
|        08-cover-problems | 0.003 | 0.042 | 0.043 |  0.087 |  0.039 |
|           09-random-hubo | 0.001 | 0.040 | 0.118 |  0.168 |  0.129 |
|     10-random-spin-glass | 0.001 | 0.006 | 0.006 |  5.030 | 12.107 |