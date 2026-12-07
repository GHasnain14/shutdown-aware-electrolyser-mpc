import pickle, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from plant import P
plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans'})
names = {'RB': 'RB', 'RB-SB': 'RB-SB', 'EMPC': 'EMPC', 'DA': 'DA-MPC', 'SA': 'SA-MPC', 'SA_noB': 'SA-MPC\nno battery'}
R = {k: pickle.load(open(f'out/{k}.pkl', 'rb')) for k in names}
# --- Fig 3: voltage increase split, and life
fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.9))
ks = list(names); x = np.arange(len(ks))
steady = np.array([(R[k]['dV'].sum() - R[k]['sd_damage_uV']) / 5 / 1e3 for k in ks])
sdd = np.array([R[k]['sd_damage_uV'] / 5 / 1e3 for k in ks])
ax[0].bar(x, steady, 0.6, color='#9e9e9e', label='Steady (run + standby hours)')
ax[0].bar(x, sdd, 0.6, bottom=steady, color='#d6604d', label='Shutdown damage')
for xi, s, d in zip(x, steady, sdd):
    ax[0].text(xi, s + d + 0.8, f'{s+d:.1f}', ha='center', fontsize=8)
ax[0].set_xticks(x); ax[0].set_xticklabels([names[k] for k in ks], fontsize=8.5)
ax[0].set_ylabel('Mean cell voltage increase in 1 year (mV)')
ax[0].set_title('(a) Shutdowns cause most of the ageing under baseline control', loc='left', fontsize=9.5)
ax[0].set_ylim(0, 68); ax[0].legend(frameon=False, fontsize=8, loc='upper right'); ax[0].grid(axis='y', alpha=0.3)
life = [R[k]['life_years_worst'] for k in ks]
cols = ['#08519c' if k == 'SA' else '#bdbdbd' for k in ks]
ax[1].bar(x, life, 0.6, color=cols)
for xi, l in zip(x, life):
    ax[1].text(xi, l + 0.12, f'{l:.1f}', ha='center', fontsize=8)
ax[1].axhline(60000 / 8760, color='k', ls=':', lw=1); ax[1].text(-0.4, 60000 / 8760 + 0.15, '60,000 h of continuous operation = 6.8 y', fontsize=7.5)
ax[1].set_xticks(x); ax[1].set_xticklabels([names[k] for k in ks], fontsize=8.5)
ax[1].set_ylabel('Projected stack life, worst stack (years)')
ax[1].set_title('(b) SA-MPC doubles stack life versus EMPC', loc='left', fontsize=9.5)
ax[1].grid(axis='y', alpha=0.3)
fig.text(0.01, -0.03, 'Base case: shutdown damage 100 µV per cell per shutdown; steady rate 3.2 µV/h; end of life at 192 mV. One simulated year, perfect forecasts.', fontsize=7.5, color='gray')
fig.tight_layout(); fig.savefig('fig/fig3_ageing.png', dpi=200, bbox_inches='tight')
# --- Fig 2: trace
d0 = 16 * 24; L = 96; hr = np.arange(L)
fig, ax = plt.subplots(4, 1, figsize=(10, 8), sharex=True)
ren = R['SA']['rec']['ren'][d0:d0 + L] / 1000
for a in ax[:1]:
    a.fill_between(hr, ren, step='mid', color='#9ecae1', alpha=0.8, label='Wind + PV available')
    a.axhline(0.427, color='k', ls=':', lw=1); a.text(1, 0.6, 'one stack at minimum load', fontsize=7.5)
ax[0].set_ylabel('Power (MW)'); ax[0].legend(frameon=False, fontsize=8, loc='upper right')
for a, k in zip(ax[1:3], ['EMPC', 'SA']):
    rec = R[k]['rec']; on = rec['non'][d0:d0 + L]; sb = rec['nsb'][d0:d0 + L]; off = 5 - on - sb
    a.bar(hr, on, 1.0, color='#2171b5', label='Running')
    a.bar(hr, sb, 1.0, bottom=on, color='#fdae6b', label='Protective standby')
    a.bar(hr, off, 1.0, bottom=on + sb, color='#f0f0f0', label='Off')
    sdh = np.where(rec['sd'][d0:d0 + L] > 0)[0]
    a.plot(sdh, np.full(len(sdh), 5.35), 'v', color='#d6604d', ms=5, label='Shutdown event')
    a.set_ylim(0, 5.7); a.set_ylabel(f'{names[k]}\nstacks')
    nsd = int(rec['sd'][d0:d0+L].sum())
    a.set_title(f"{names[k]}: {nsd} shutdown{'s' if nsd != 1 else ''} in these 4 days", loc='left', fontsize=9)
    if k == 'EMPC':
        a.legend(frameon=False, fontsize=7.5, ncol=4, loc='lower right', bbox_to_anchor=(1.0, 1.0))
for k, c in [('EMPC', '#969696'), ('SA', '#08519c')]:
    ax[3].plot(hr, R[k]['rec']['soc'][d0:d0 + L] * 100, color=c, lw=2, label=names[k])
ax[3].set_ylabel('Battery SOC (%)'); ax[3].legend(frameon=False, fontsize=8); ax[3].set_xlabel('Hour (4 days in mid-January, a busy period)')
for a in ax: a.grid(alpha=0.25)
fig.tight_layout(); fig.savefig('fig/fig2_trace.png', dpi=200, bbox_inches='tight')
for k in ks:
    print(k, 'shutdowns in window', R[k]['rec']['sd'][d0:d0+L].sum())
