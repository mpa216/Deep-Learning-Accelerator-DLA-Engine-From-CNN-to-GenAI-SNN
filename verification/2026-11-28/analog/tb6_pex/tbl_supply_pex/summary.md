# tbl_supply_pex

**Overall: PASS**

post-layout TB6 (pex): tb6_cm_supply with core = sim/tbl/core_pexrc.spice, cases 1-2 at worst5

Runs: **10** (ok 10); 0 reused from cache.

## Worst case per metric

| metric | limit | worst run | value | margin | verdict |
|---|---|---|---|---|---|
| false_toggles | - .. 0 | `ff_m40c_3v60__case1` | **0** | 0 | PASS |
| added_jitter_ui (% UI) | - .. 10 | `ff_m40c_3v60__case2` | **1.006** | 8.994 | PASS |

## All runs

| run | corner | case | status | false_toggles | added_jitter_ui (% UI) | added_jitter_all_ui | delta_max_ps | n_in | n_out_d | n_out_r | rail_dev_v | unmatched | vrail_pp_v | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `tt_27c_3v30__case1` | tt_27c_3v30 | 1 | ok | 0 | 0.5871 | 0.005871 | 32.08 | 42 | 42 | 42 | 0.05385 | 0 | 0.116 | PASS |
| `tt_27c_3v30__case2` | tt_27c_3v30 | 2 | ok | 0 | 0.7291 | 0.007291 | 70.65 | 42 | 42 | 42 | 0.09605 | 0 | 0.3544 | PASS |
| `ss_125c_3v00__case1` | ss_125c_3v00 | 1 | ok | 0 | 0.8735 | 0.008735 | 47.75 | 42 | 42 | 42 | 0.05231 | 0 | 0.1127 | PASS |
| `ss_125c_3v00__case2` | ss_125c_3v00 | 2 | ok | 0 | 0.4138 | 0.004138 | 44.23 | 42 | 42 | 42 | 0.08776 | 0 | 0.3223 | PASS |
| `ff_m40c_3v60__case1` | ff_m40c_3v60 | 1 | ok | **0** (worst) | 0.3964 | 0.003964 | 22.97 | 42 | 42 | 42 | 0.05363 | 0 | 0.1154 | PASS |
| `ff_m40c_3v60__case2` | ff_m40c_3v60 | 2 | ok | 0 | **1.006** (worst) | 0.01006 | 90.58 | 42 | 42 | 42 | 0.1066 | 0 | 0.3939 | PASS |
| `fs_27c_3v30__case1` | fs_27c_3v30 | 1 | ok | 0 | 0.5925 | 0.005925 | 34.26 | 42 | 42 | 42 | 0.05392 | 0 | 0.1162 | PASS |
| `fs_27c_3v30__case2` | fs_27c_3v30 | 2 | ok | 0 | 0.6279 | 0.006279 | 59.95 | 42 | 42 | 42 | 0.09627 | 0 | 0.3544 | PASS |
| `sf_27c_3v30__case1` | sf_27c_3v30 | 1 | ok | 0 | 0.5671 | 0.005671 | 32.63 | 42 | 42 | 42 | 0.05379 | 0 | 0.1161 | PASS |
| `sf_27c_3v30__case2` | sf_27c_3v30 | 2 | ok | 0 | 0.6315 | 0.006315 | 61.29 | 42 | 42 | 42 | 0.09597 | 0 | 0.3545 | PASS |
