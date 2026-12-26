from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_seat_mounts import *
src,scene,meshes=stock_geometry("wagonr-taxi")
points=((.104,-.511),(.083,-.48),(.073,-.45),(-.158,-.511),(.104,-.189),
        (-.9,.493),(-1.134,.493),(.104,.511))
for x,y in points:
 kinds=("_01","_06","_07","_09","_10","_25","_27")
 print(x,y,end=" ")
 for start in (.72,.745,.755,.768,.79,.81,.85):
  t=mesh_tree(meshes,lambda n,c,vs: abs(c.x-x)<.38 and abs(c.y-y)<.35 and .72<c.z<.986)
  z=ray(t,x,y,start,1,.25)
  print(None if z is None else round(z,5),end=" ")
 print(flush=True)
