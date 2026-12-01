#!/usr/bin/env python3
"""Does OpenDB treat the ESD-to-receiver nets as connected by abutment (GRT then never routes them)?
   openroad-librelane -no_init -exit -python abutment_check.py <design.odb>"""
import sys

import odb

db = odb.dbDatabase.create()
odb.read_db(db, sys.argv[1])
blk = db.getChip().getBlock()
for n in ("LVDS_G_SCLK_P", "LVDS_G_SCLK_N", "LVDS_G_MOSI_P", "LVDS_G_MOSI_N", "LVDS_G_CSN_P", "LVDS_G_CSN_N",
          "LVDS_SCLK_P", "LVDS_RX0_O"):
    net = blk.findNet(n)
    if net is None:
        print(n, "missing")
        continue
    print(f"{n:16s} isConnectedByAbutment={net.isConnectedByAbutment()} iterms={net.getITermCount()} "
          f"bterms={net.getBTermCount()} wire={'yes' if net.getWire() is not None else 'no'}")
