import warnings; warnings.simplefilter("ignore")
import lib, numpy as np
T,H=lib.load()
print(len(T), T.mgr.nunique()); st,su,mv=lib.pairs(T); print(len(st),len(su),len(mv))
print(T[lib.VALUED+['total']].std().round(2).to_dict())
print(T[lib.RATES].std().round(3).to_dict())
print(T[lib.VALUED+lib.RATES].isna().sum().sum(), T[T.season>=1999][lib.VALUED].isna().sum().sum())
