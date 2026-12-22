"""Plot measured occupancy grids in their common map frame."""
from compare import points, Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
a,b = points('lap1'),points('lap2')
fig,axes=plt.subplots(1,3,figsize=(11,4),constrained_layout=True)
for i,ax in enumerate(axes):
    ax.set_aspect('equal')
    ax.set(xlim=(-3,3),ylim=(-3,3),xlabel='x (m)')
    ax.set_title(['01  /  First lap','02  /  Second lap','03  /  Overlay'][i],loc='left',weight='bold')
    if i != 1: ax.scatter(*a.T,s=6,marker='s',color='#056778',linewidths=0)
    if i != 0: ax.scatter(*b.T,s=6 if i==1 else 2,marker='s',color='#c64318',linewidths=0)
    ax.set_axisbelow(True)
    ax.grid(color='#e4ecef')
    for edge in ax.spines.values(): edge.set_color('#c0d2d6')
axes[0].set_ylabel('y (m)')
fig.savefig(Path(__file__).with_name('overlap.png'),dpi=150)
