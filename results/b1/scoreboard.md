# B1 scoreboard (harness output; the live page is unchanged)

Headline: information gain per earthquake over ETAS (nats). Positive = better than ETAS.

| Row | Period | Targets | IG/eq vs ETAS (nats) | t-test p | IG/eq vs Poisson | N | Hits | Misses | False alarms | tau | nu | Gain | Molchan p | Version |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1 unchanged model, prospective windows, G=0.848 | D (Jason's dataset) | M>=Mc (all) | -0.01497 | 0.1133 | -0.008024 | 75 | 29 | 46 | 95 | 0.3192 | 0.6133 | 1.211 | 0.1299 | 7cbacb8 |
| B1 unchanged model, prospective windows, G=0.848 | D (Jason's dataset) | M>=Mc declustered (GK74) | n/a | 0.2085 | -0.02224 | 23 | 9 | 14 | 107 | 0.319 | 0.6087 | 1.227 | 0.2948 | 7cbacb8 |
| B1 unchanged model, prospective windows, G=0.848 | D (Jason's dataset) | M>=5.0 | -0.03249 | 0.2246 | -0.03316 | 11 | 4 | 7 | 112 | 0.3159 | 0.6364 | 1.151 | 0.477 | 7cbacb8 |
| B1 unchanged model, prospective windows, G=0.848 | L (live ledger) | M>=Mc (all) | -0.02078 | 0.111 | -0.02138 | 29 | 6 | 23 | 16 | 0.08773 | 0.7931 | 2.358 | 0.03728 | 7cbacb8 |
| B1 unchanged model, prospective windows, G=0.848 | L (live ledger) | M>=Mc declustered (GK74) | n/a | 0.2963 | -0.02217 | 11 | 2 | 9 | 18 | 0.07236 | 0.8182 | 2.513 | 0.1867 | 7cbacb8 |
| B1 unchanged model, prospective windows, G=0.848 | L (live ledger) | M>=5.0 | 0.02095 | n/a | 0.0261 | 1 | 0 | 1 | 20 | 0.06669 | 1 | 0 | 1 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | D (Jason's dataset) | M>=Mc (all) | -0.01566 | 0.09968 | -0.008419 | 75 | 30 | 45 | 94 | 0.329 | 0.6 | 1.216 | 0.1188 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | D (Jason's dataset) | M>=Mc declustered (GK74) | n/a | 0.2369 | -0.02087 | 23 | 9 | 14 | 107 | 0.3293 | 0.6087 | 1.188 | 0.3332 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | D (Jason's dataset) | M>=5.0 | -0.04663 | 0.1029 | -0.04729 | 11 | 5 | 6 | 111 | 0.3257 | 0.5455 | 1.395 | 0.2702 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | L (live ledger) | M>=Mc (all) | -0.01852 | 0.1537 | -0.0193 | 29 | 6 | 23 | 16 | 0.1026 | 0.7931 | 2.017 | 0.0705 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | L (live ledger) | M>=Mc declustered (GK74) | n/a | 0.3234 | -0.0209 | 11 | 2 | 9 | 18 | 0.08414 | 0.8182 | 2.161 | 0.2354 | 7cbacb8 |
| B1 unchanged model, retrodictive windows, G=0.848 | L (live ledger) | M>=5.0 | 0.0242 | n/a | 0.03034 | 1 | 0 | 1 | 20 | 0.07704 | 1 | 0 | 1 | 7cbacb8 |

**B1 unchanged model, prospective windows, G=0.848 (D (Jason's dataset), M>=Mc (all))**
- Hits (29): us6000udx2, us6000ucky, us6000ucn8, us6000udeq, us6000ue0a, us6000ude3, us6000udjx, us6000udjz, us6000ue1a, us6000ucqt, tx2026xkgoex, tx2026xnbtiv, tx2026xncqsq, tx2026xpqmav, tx2026xpqqbu, tx2026xptflz, nc75469717, nc75471412, nc75471482, nc75469351, nn00927525, nc75470301, nc75470411, nc75472231, nn00927725, nn00927724, nc75472571, nc75473151, nc75473166
- Misses (46): us6000uci2, us6000ucuk, us6000ucxy, us6000udht, us6000udtu, us6000ue7w, us6000ue96, us6000uecw, us6000udry, us6000udib, us6000ue4w, us6000ue52, us6000ue82, us6000ue8s, us6000ued3, us6000ufau, us6000uh02, tx2026wzuvop, tx2026xafpjg, tx2026xbjoyj, tx2026xbwyei, tx2026xfdirs, tx2026xgpmsr, tx2026xhqmyr, tx2026xkdqop, tx2026xoiibo, tx2026xqaubj, tx2026xseyav, tx2026xujnxf, tx2026xumabh, tx2026xuranv, nc75469982, nc75470722, nc75470822, nc75471082, nc75469326, nc75469411, us6000udsy, nc75470036, nc75470091, nc75470926, nc75470976, nc75471581, nn00927657, nc75473186, nc75473291

**B1 unchanged model, prospective windows, G=0.848 (D (Jason's dataset), M>=Mc declustered (GK74))**
- Hits (9): us6000udeq, us6000ue0a, us6000ucqt, tx2026xkgoex, tx2026xpqmav, nc75469351, nn00927525, nc75470411, nc75472571
- Misses (14): us6000ucxy, us6000ue7w, us6000ue96, us6000udry, us6000ue4w, us6000ue82, us6000ued3, tx2026xbjoyj, tx2026xhqmyr, tx2026xkdqop, tx2026xumabh, us6000udsy, nc75470926, nc75473186

**B1 unchanged model, prospective windows, G=0.848 (D (Jason's dataset), M>=5.0)**
- Hits (4): us6000ucky, us6000ude3, us6000udjx, us6000udjz
- Misses (7): us6000udtu, us6000ue96, us6000uecw, us6000udry, us6000ue4w, us6000ue52, us6000ue8s

**B1 unchanged model, prospective windows, G=0.848 (L (live ledger), M>=Mc (all))**
- Hits (6): us6000ug7p, tx2026yabuvf, tx2026yaclpu, tx2026yagxhs, nn00927872, nn00927886
- Misses (23): us6000uflx, us6000ug33, us6000ug9d, us6000ugxm, us6000ufzp, tx2026xyhlmf, tx2026xziqck, tx2026xzsnjm, tx2026xztxre, tx2026xzuivf, tx2026xzunyo, tx2026xzvfqd, tx2026yaeudb, us6000ugwl, tx2026ydiwen, nc75473631, nc75473696, nc75474346, nc75475031, nn00927916, nn00927962, nc75475571, nc75475666

**B1 unchanged model, prospective windows, G=0.848 (L (live ledger), M>=Mc declustered (GK74))**
- Hits (2): tx2026yabuvf, nn00927872
- Misses (9): us6000ugxm, us6000ufzp, tx2026xyhlmf, us6000ugwl, nc75473631, nc75473696, nc75474346, nn00927916, nc75475571

**B1 unchanged model, prospective windows, G=0.848 (L (live ledger), M>=5.0)**
- Hits (0): none
- Misses (1): us6000uflx

**B1 unchanged model, retrodictive windows, G=0.848 (D (Jason's dataset), M>=Mc (all))**
- Hits (30): us6000udx2, us6000udtu, us6000ucky, us6000ucn8, us6000udeq, us6000ue0a, us6000ude3, us6000udjx, us6000udjz, us6000ue1a, us6000ucqt, tx2026xkgoex, tx2026xnbtiv, tx2026xncqsq, tx2026xpqmav, tx2026xpqqbu, tx2026xptflz, nc75469717, nc75471412, nc75471482, nc75469351, nn00927525, nc75470301, nc75470411, nc75472231, nn00927725, nn00927724, nc75472571, nc75473151, nc75473166
- Misses (45): us6000uci2, us6000ucuk, us6000ucxy, us6000udht, us6000ue7w, us6000ue96, us6000uecw, us6000udry, us6000udib, us6000ue4w, us6000ue52, us6000ue82, us6000ue8s, us6000ued3, us6000ufau, us6000uh02, tx2026wzuvop, tx2026xafpjg, tx2026xbjoyj, tx2026xbwyei, tx2026xfdirs, tx2026xgpmsr, tx2026xhqmyr, tx2026xkdqop, tx2026xoiibo, tx2026xqaubj, tx2026xseyav, tx2026xujnxf, tx2026xumabh, tx2026xuranv, nc75469982, nc75470722, nc75470822, nc75471082, nc75469326, nc75469411, us6000udsy, nc75470036, nc75470091, nc75470926, nc75470976, nc75471581, nn00927657, nc75473186, nc75473291

**B1 unchanged model, retrodictive windows, G=0.848 (D (Jason's dataset), M>=Mc declustered (GK74))**
- Hits (9): us6000udeq, us6000ue0a, us6000ucqt, tx2026xkgoex, tx2026xpqmav, nc75469351, nn00927525, nc75470411, nc75472571
- Misses (14): us6000ucxy, us6000ue7w, us6000ue96, us6000udry, us6000ue4w, us6000ue82, us6000ued3, tx2026xbjoyj, tx2026xhqmyr, tx2026xkdqop, tx2026xumabh, us6000udsy, nc75470926, nc75473186

**B1 unchanged model, retrodictive windows, G=0.848 (D (Jason's dataset), M>=5.0)**
- Hits (5): us6000udtu, us6000ucky, us6000ude3, us6000udjx, us6000udjz
- Misses (6): us6000ue96, us6000uecw, us6000udry, us6000ue4w, us6000ue52, us6000ue8s

**B1 unchanged model, retrodictive windows, G=0.848 (L (live ledger), M>=Mc (all))**
- Hits (6): us6000ug7p, tx2026yabuvf, tx2026yaclpu, tx2026yagxhs, nn00927872, nn00927886
- Misses (23): us6000uflx, us6000ug33, us6000ug9d, us6000ugxm, us6000ufzp, tx2026xyhlmf, tx2026xziqck, tx2026xzsnjm, tx2026xztxre, tx2026xzuivf, tx2026xzunyo, tx2026xzvfqd, tx2026yaeudb, us6000ugwl, tx2026ydiwen, nc75473631, nc75473696, nc75474346, nc75475031, nn00927916, nn00927962, nc75475571, nc75475666

**B1 unchanged model, retrodictive windows, G=0.848 (L (live ledger), M>=Mc declustered (GK74))**
- Hits (2): tx2026yabuvf, nn00927872
- Misses (9): us6000ugxm, us6000ufzp, tx2026xyhlmf, us6000ugwl, nc75473631, nc75473696, nc75474346, nn00927916, nc75475571

**B1 unchanged model, retrodictive windows, G=0.848 (L (live ledger), M>=5.0)**
- Hits (0): none
- Misses (1): us6000uflx

## Old-rule counts (regression only, not a skill measure)

- Old rule (Dec 3), dataset: 2 hits of 10 (logged M5+ quakes)
- Old rule, live ledger: 1 hits of 446 (any magnitude)
