from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

time = np.arange(0, 12, .05)
truth = .2 * np.sin(time)
raw = truth + np.random.default_rng(42).normal(0, .06, time.size)
variance = .06 ** 2
estimate = raw[0]
smooth = []
for measurement in raw:
    variance += .012 ** 2
    gain = variance / (variance + .06 ** 2)
    estimate += gain * (measurement - estimate)
    variance *= 1 - gain
    smooth.append(estimate)
plt.plot(time,raw,alpha=.45,label='Simulated noisy signal')
plt.plot(time,truth,'k--',label='Reference')
plt.plot(time,smooth,label='1-D Kalman estimate')
plt.xlabel('Time (s)')
plt.ylabel('Velocity (m/s)')
plt.legend()
plt.tight_layout()
plt.savefig(Path(__file__).with_name('滤波对比.png'),dpi=160)
