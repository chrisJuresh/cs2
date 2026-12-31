"""One contact sheet per map (two three-quarter views and the plan) and one of all maps."""
import sys, os
import cv2, numpy as np
from common import *
fit = lambda im, w, h: cv2.copyMakeBorder(r := cv2.resize(im, None, fx=(s := min(w / im.shape[1], h / im.shape[0])), fy=s, interpolation=cv2.INTER_AREA), (h - r.shape[0]) // 2, h - r.shape[0] - (h - r.shape[0]) // 2, (w - r.shape[1]) // 2, w - r.shape[1] - (w - r.shape[1]) // 2, cv2.BORDER_REPLICATE)
A = []
for m in MAPS:
    if not os.path.exists(f"{REVIEW}/{m}_sw.png"): continue
    I = [cv2.imread(f"{REVIEW}/{m}_{v}.png") for v in ("sw", "se", "top")]; row = np.hstack([fit(I[0], 1200, 825), fit(I[1], 1200, 825), fit(I[2], 825, 825)]); cv2.putText(row, m, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (40, 40, 40), 3, cv2.LINE_AA); cv2.imwrite(f"{REVIEW}/sheet_{m}.png", row); A.append(cv2.resize(row, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA))
cv2.imwrite(f"{REVIEW}/sheet_all.png", np.vstack(A))
