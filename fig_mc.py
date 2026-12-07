import pickle, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from plant import P
plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans'})
res = pickle.load(open('out/mc.pkl', 'rb'))
groups = ['fc0.1', 'fc0.2', 'fc0.3', 'mismatch']; gl = {'fc0.1': 'Forecast\nerror 10%', 'fc0.2': 'Forecast\nerror 20%', 'fc0.3': 'Forecast\nerror 30%', 'mismatch': 'Error 20% +\nmodel mismatch'}
def get(g, c, f):
    rs = sorted([r for r in res if r['group'] == g and r['ctrl'] == c], key=lambda r: r['sample'])
    return np.array([f(r) for r in rs])
nom = {c: [r for r in res if r['group'] == 'nominal' and r['ctrl'] == c][0] for c in ['EMPC', 'SA', 'RB-SB']}
fig, ax = plt.subplots(1, 3, figsize=(11, 3.7))
mets = [('Shutdowns in 28 days', lambda r: r['sd']), ('Hydrogen in 28 days (t)', lambda r: r['h2'] / 1e3),
        ('SA-MPC net value gain vs EMPC (k$)', None)]
cols = {'EMPC': '#969696', 'SA': '#08519c'}
print('| Case | EMPC shutdowns | SA shutdowns | EMPC H2 t | SA H2 t | SA gain k$ mean [min-max] | SA forced |')
for gi, g in enumerate(groups):
    for ci, c in enumerate(['EMPC', 'SA']):
        for m in range(2):
            v = get(g, c, mets[m][1])
            b = ax[m].boxplot(v, positions=[gi * 3 + ci], widths=0.7, patch_artist=True)
            for bb in b['boxes']: bb.set_facecolor(cols[c])
            for md in b['medians']: md.set_color('k')
    gain = (get(g, 'SA', lambda r: r['net_value']) - get(g, 'EMPC', lambda r: r['net_value'])) / 1e3
    b = ax[2].boxplot(gain, positions=[gi], widths=0.6, patch_artist=True)
    for bb in b['boxes']: bb.set_facecolor('#6baed6')
    for md in b['medians']: md.set_color('k')
    print(f"| {g} | {get(g,'EMPC',lambda r:r['sd']).mean():.0f} | {get(g,'SA',lambda r:r['sd']).mean():.1f} [{get(g,'SA',lambda r:r['sd']).min()}-{get(g,'SA',lambda r:r['sd']).max()}] | {get(g,'EMPC',lambda r:r['h2']).mean()/1e3:.1f} | {get(g,'SA',lambda r:r['h2']).mean()/1e3:.1f} | {gain.mean():.1f} [{gain.min():.1f}-{gain.max():.1f}] | {get(g,'SA',lambda r:r['forced']).mean():.1f} |")
for m in range(2):
    for c in ['EMPC', 'SA']:
        ax[m].axhline(mets[m][1](nom[c]), color=cols[c], ls=':', lw=1)
    ax[m].set_xticks([0.5, 3.5, 6.5, 9.5]); ax[m].set_xticklabels([gl[g] for g in groups], fontsize=7.5)
    ax[m].set_title(mets[m][0], loc='left', fontsize=9.5); ax[m].grid(axis='y', alpha=0.3)
ax[2].axhline((nom['SA']['net_value'] - nom['EMPC']['net_value']) / 1e3, color='#08519c', ls=':', lw=1)
ax[2].axhline(0, color='k', lw=0.6)
ax[2].set_xticks(range(4)); ax[2].set_xticklabels([gl[g] for g in groups], fontsize=7.5)
ax[2].set_title(mets[2][0], loc='left', fontsize=9.5); ax[2].grid(axis='y', alpha=0.3)
h = [plt.Rectangle((0, 0), 1, 1, fc=cols[c]) for c in cols]
fig.legend(h, ['EMPC', 'SA-MPC'], loc='upper center', ncol=2, frameon=False, bbox_to_anchor=(0.35, 1.06))
fig.text(0.01, -0.03, '28 days from day 60, 6 samples per case, same samples for both controllers, δ_sd = 100 µV. Dotted lines: perfect forecasts.', fontsize=7.5, color='gray')
fig.tight_layout(); fig.savefig('fig/fig5_mc.png', dpi=200, bbox_inches='tight')
print('nominal', {c: (nom[c]['sd'], round(nom[c]['h2']/1e3,1), round(nom[c]['net_value']/1e3,1)) for c in nom})
