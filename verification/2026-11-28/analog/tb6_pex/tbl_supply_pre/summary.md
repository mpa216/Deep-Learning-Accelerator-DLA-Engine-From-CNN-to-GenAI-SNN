# tbl_supply_pre

**Overall: PASS**

post-layout TB6 (pre): tb6_cm_supply with core = netlist/lvds_rx_core.spice, cases 1-2 at worst5

Runs: **10** (ok 10); 0 reused from cache.

## Worst case per metric

| metric | limit | worst run | value | margin | verdict |
|---|---|---|---|---|---|
| false_toggles | - .. 0 | `ff_m40c_3v60__case1` | **0** | 0 | PASS |
| added_jitter_ui (% UI) | - .. 10 | `ff_m40c_3v60__case2` | **1.174** | 8.826 | PASS |

## All runs

| run | corner | case | status | false_toggles | added_jitter_ui (% UI) | added_jitter_all_ui | delta_max_ps | n_in | n_out_d | n_out_r | rail_dev_v | unmatched | vrail_pp_v | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `tt_27c_3v30__case1` | tt_27c_3v30 | 1 | ok | 0 | 0.5827 | 0.005827 | 32.31 | 42 | 42 | 42 | 0.05379 | 0 | 0.1147 | PASS |
| `tt_27c_3v30__case2` | tt_27c_3v30 | 2 | ok | 0 | 0.7229 | 0.007229 | 67.93 | 42 | 42 | 42 | 0.09716 | 0 | 0.3574 | PASS |
| `ss_125c_3v00__case1` | ss_125c_3v00 | 1 | ok | 0 | 0.8604 | 0.008604 | 47.21 | 42 | 42 | 42 | 0.05234 | 0 | 0.1124 | PASS |
| `ss_125c_3v00__case2` | ss_125c_3v00 | 2 | ok | 0 | 0.4335 | 0.004335 | 46.48 | 42 | 42 | 42 | 0.08898 | 0 | 0.3266 | PASS |
| `ff_m40c_3v60__case1` | ff_m40c_3v60 | 1 | ok | **0** (worst) | 0.3873 | 0.003873 | 22.04 | 42 | 42 | 42 | 0.05388 | 0 | 0.1149 | PASS |
| `ff_m40c_3v60__case2` | ff_m40c_3v60 | 2 | ok | 0 | **1.174** (worst) | 0.01174 | 102.4 | 42 | 42 | 42 | 0.1079 | 0 | 0.3978 | PASS |
| `fs_27c_3v30__case1` | fs_27c_3v30 | 1 | ok | 0 | 0.5734 | 0.005734 | 33.22 | 42 | 42 | 42 | 0.05386 | 0 | 0.1149 | PASS |
| `fs_27c_3v30__case2` | fs_27c_3v30 | 2 | ok | 0 | 0.749 | 0.00749 | 70.07 | 42 | 42 | 42 | 0.09714 | 0 | 0.3574 | PASS |
| `sf_27c_3v30__case1` | sf_27c_3v30 | 1 | ok | 0 | 0.5518 | 0.005518 | 31.53 | 42 | 42 | 42 | 0.05373 | 0 | 0.1146 | PASS |
| `sf_27c_3v30__case2` | sf_27c_3v30 | 2 | ok | 0 | 0.7581 | 0.007581 | 72.16 | 42 | 42 | 42 | 0.09718 | 0 | 0.3574 | PASS |
