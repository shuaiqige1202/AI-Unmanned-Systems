import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
out=Path(__file__).resolve().parent; groups=[]
with (out/'汇总.csv').open('w') as stream:
    writer=csv.writer(stream);writer.writerow(['group','max_vel_x','goals','reached','rate','mean_s','p95_s'])
    for group,speed in [('A',.18),('B',.27)]:
        rows=[row for path in sorted(out.glob(group+'?.csv')) for row in csv.DictReader(path.open())]
        times=[float(r['time_s']) for r in rows if r['reached']=='True'];groups.append(times)
        writer.writerow([group,speed,len(rows),len(times),len(times)/len(rows),round(np.mean(times),2),round(np.percentile(times,95),2)])
fig,ax=plt.subplots();ax.boxplot(groups,labels=['A: 0.18 m/s','B: 0.27 m/s'])
for i,group in enumerate(groups,1):ax.scatter(np.linspace(i-.08,i+.08,len(group)),group,s=15)
ax.set_ylabel('Goal duration (simulation seconds)');fig.tight_layout();fig.savefig(out/'导航对比.png',dpi=160)
