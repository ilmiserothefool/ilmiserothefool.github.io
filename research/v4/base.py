"""Research frame: residual of the at-the-money level for every snapshot pair, with features known at t0."""
import sys, json, numpy as np, pandas as pd
B='/home/claude/data/bars_all'; LIB='/home/claude/data/work4'; sys.argv=['x',B,LIB]; sys.path.insert(0,LIB)
import wf3, q3, clock3, m3
D=wf3.D; P=wf3.P.copy().reset_index(drop=True); HS=wf3.HS; tdays=wf3.tdays; S=wf3.S.reset_index(drop=True)
if __name__=='__main__':
    print(P.shape); print(P.columns.tolist()); print(P.head(3).to_string()); print(S.columns.tolist()); print(len(S)); print(len(tdays), q3.fmt(tdays[0]*1440), q3.fmt(tdays[-1]*1440)); print(S.head(2).to_string())
