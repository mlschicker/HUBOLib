# Consolidated solutions: 03-max-xor-sat

Best-known solution per instance, aggregated across gurobi, scip, hues, qbpp. `.opt.sol` files have at least one solver claiming proven optimality at this energy (cross-checked against any other optimal claims); `.bst.sol` files are the best known so far.

| Instance | n | Energy | Status | Source(s) |
|---|---:|---:|---|---|
| max_xor_n030_m030_k04_s01 | 30 | -28 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n030_m030_k05_s15 | 30 | -30 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n030_m030_k06_s29 | 30 | -30 | optimal | gurobi, hues, qbpp |
| max_xor_n030_m120_k04_s02 | 30 | -62 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n030_m120_k05_s16 | 30 | -66 | optimal | gurobi, hues, qbpp |
| max_xor_n030_m120_k06_s30 | 30 | -62 | optimal | gurobi, hues, qbpp |
| max_xor_n035_m035_k04_s03 | 35 | -33 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n035_m035_k05_s17 | 35 | -35 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n035_m035_k06_s31 | 35 | -35 | optimal | gurobi, hues, qbpp |
| max_xor_n035_m140_k04_s04 | 35 | -74 | optimal | gurobi, hues, qbpp |
| max_xor_n035_m140_k05_s18 | 35 | -74 | optimal | gurobi, hues, qbpp |
| max_xor_n035_m140_k06_s32 | 35 | -76 | optimal | hues, qbpp |
| max_xor_n040_m040_k04_s05 | 40 | -40 | optimal | gurobi, scip, hues, qbpp |
| max_xor_n040_m040_k05_s19 | 40 | -40 | optimal | gurobi, hues, qbpp |
| max_xor_n040_m040_k06_s33 | 40 | -38 | optimal | gurobi, hues, qbpp |
| max_xor_n040_m160_k04_s06 | 40 | -84 | optimal | gurobi, hues, qbpp |
| max_xor_n040_m160_k05_s20 | 40 | -84 | optimal | hues, qbpp |
| max_xor_n040_m160_k06_s34 | 40 | -86 | optimal | hues |
| max_xor_n045_m045_k04_s07 | 45 | -45 | optimal | gurobi, scip, hues |
| max_xor_n045_m045_k05_s21 | 45 | -43 | optimal | gurobi, hues |
| max_xor_n045_m045_k06_s35 | 45 | -43 | optimal | gurobi, hues |
| max_xor_n045_m180_k04_s08 | 45 | -100 | best-known | hues |
| max_xor_n045_m180_k05_s22 | 45 | -96 | best-known | hues |
| max_xor_n045_m180_k06_s36 | 45 | -96 | best-known | hues |
| max_xor_n050_m050_k04_s09 | 50 | -48 | optimal | gurobi, scip, hues |
| max_xor_n050_m050_k05_s23 | 50 | -50 | optimal | gurobi, hues |
| max_xor_n050_m050_k06_s37 | 50 | -48 | optimal | gurobi, hues |
| max_xor_n050_m200_k04_s10 | 50 | -106 | best-known | gurobi, hues |
| max_xor_n050_m200_k05_s24 | 50 | -108 | best-known | hues |
| max_xor_n050_m200_k06_s38 | 50 | -106 | best-known | hues |
| max_xor_n055_m055_k04_s11 | 55 | -55 | optimal | gurobi, scip, hues |
| max_xor_n055_m055_k05_s25 | 55 | -55 | optimal | gurobi, hues |
| max_xor_n055_m055_k06_s39 | 55 | -55 | optimal | gurobi, hues |
| max_xor_n055_m220_k04_s12 | 55 | -124 | best-known | gurobi, hues |
| max_xor_n055_m220_k05_s26 | 55 | -118 | best-known | hues |
| max_xor_n055_m220_k06_s40 | 55 | -118 | best-known | hues |
| max_xor_n060_m060_k04_s13 | 60 | -60 | optimal | gurobi, scip, hues |
| max_xor_n060_m060_k05_s27 | 60 | -58 | optimal | gurobi, hues |
| max_xor_n060_m060_k06_s41 | 60 | -58 | optimal | gurobi, hues |
| max_xor_n060_m240_k04_s14 | 60 | -132 | best-known | hues |
| max_xor_n060_m240_k05_s28 | 60 | -128 | best-known | hues |
| max_xor_n060_m240_k06_s42 | 60 | -126 | best-known | hues |
