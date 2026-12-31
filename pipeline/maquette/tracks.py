"""Count living players' feet positions per 8 x 8 x 4 unit cell, per map. Writes work/tracks_<map>.npz."""
import glob, sys
import numpy as np, polars as pl
from common import MAPS, WORK
FR = "F:/cs2-data/data/frames/*.parquet"
parts = []
for f in sorted(glob.glob(FR)):
    d = (pl.scan_parquet(f).filter(pl.col("hp") > 0)
         .select(pl.col("key").cast(pl.String).str.extract(r"de_([a-z0-9]+)").alias("m"),
                 (pl.col("X") / 8).floor().cast(pl.Int16).alias("i"), (pl.col("Y") / 8).floor().cast(pl.Int16).alias("j"),
                 (pl.col("Z") / 4).round().cast(pl.Int16).alias("k"))
         .group_by("m", "i", "j", "k").agg(pl.len().alias("n")).collect(engine="streaming"))
    parts.append(d); print(f[-30:], d.height, flush=True)
a = pl.concat(parts).group_by("m", "i", "j", "k").agg(pl.col("n").sum())
for m in MAPS:
    s = a.filter(pl.col("m") == m)
    np.savez_compressed(f"{WORK}/tracks_{m}.npz", ijk=s.select("i", "j", "k").to_numpy().astype(np.int16), n=s["n"].to_numpy().astype(np.int32))
    print(m, s.height, s["n"].sum(), flush=True)
