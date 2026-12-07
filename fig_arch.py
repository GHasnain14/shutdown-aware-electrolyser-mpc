import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({'font.family': 'DejaVu Sans'})
fig, ax = plt.subplots(figsize=(7.2, 4.0)); ax.set_xlim(0, 100); ax.set_ylim(0, 56); ax.axis('off')
def box(x, y, w, h, title, lines, fc='white', ec='#555', lw=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.3,rounding_size=1.2', fc=fc, ec=ec, lw=lw))
    ax.text(x + 1.2, y + h - 2.6, title, fontsize=8, fontweight='bold', va='top')
    for i, l in enumerate(lines):
        ax.text(x + 1.2, y + h - 6.2 - 3.0 * i, l, fontsize=7.2, va='top', color='#333')
def arrow(x1, y1, x2, y2, label=None, lx=None, ly=None):
    ax.annotate('', xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle='->', color='#555', lw=1.1))
    if label: ax.text(lx, ly, label, fontsize=7, color='#444', ha='center')
box(1, 38, 22, 14, 'Forecast, 24 h', ['wind + PV power'])
box(30, 36, 34, 18, 'SA-MPC (hourly MILP)', ['decides: no. of stacks running /', 'in standby, stack power, battery', 'price: H2 value, steady wear,', 'shutdown damage, battery wear'], fc='#deebf7', ec='#2171b5', lw=1.8)
box(71, 38, 28, 14, 'Dispatcher', ['maps counts to stacks:', 'fewest changes, hot restart', 'first, least-worn stack first'])
arrow(23.6, 45, 29.4, 45)
arrow(64.6, 45, 70.4, 45, 'set-', 67.5, 40.5)
ax.text(67.5, 37.6, 'points', fontsize=7, color='#444', ha='center')
ax.add_patch(FancyBboxPatch((1, 1), 98, 27, boxstyle='round,pad=0.3,rounding_size=1.2', fc='#f4f4f4', ec='#777', lw=1.0))
ax.text(2.2, 26.0, 'Plant (15-min sub-steps): off-grid wind 15 MW + PV 10 MWp', fontsize=8.5, fontweight='bold', va='top')
box(3, 3, 29, 18, '5 × 2 MW alkaline stacks', ['Ulleberg U-I model, thermal', 'model, cold-start purge', 'modes: run / standby / off'])
box(36, 3, 28, 18, 'Degradation', ['3.2 µV/h in run or standby', '+ δ_sd per cold shutdown', '(reverse-current damage)'])
box(68, 3, 29, 18, 'Battery 4 MWh / 2 MW', ['95 % one-way efficiency', 'SOC 10-90 %', 'wear $0.02/kWh'])
arrow(85, 37.4, 85, 28.8)
arrow(40, 28.8, 40, 35.4, 'measured: modes,', 30.5, 31.6)
ax.text(30.5, 29.6, 'SOC', fontsize=7, color='#444', ha='center')
fig.savefig('fig/fig1_arch.png', dpi=220, bbox_inches='tight')
