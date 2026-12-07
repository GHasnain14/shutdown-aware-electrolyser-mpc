import pickle, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from plant import P
plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans'})
L = lambda k: pickle.load(open(f'out/{k}.pkl', 'rb'))
deltas = [0, 25, 100, 250, 500]
def evaluate(r, d_true):
    steady = r['dV'].sum() - r['sd'] * r['delta_sd']          # total over 5 stacks, uV
    tot = steady + r['sd'] * d_true
    deg = tot * P['c_uV'] + r['bat_cost']
    net = r['h2_value'] - deg
    life = P['dV_eol'] * 1e6 / (tot / 5)
    return dict(net=net, life=life, deg=deg, h2=r['h2'], sd=r['sd'])
base = {k: L(k) for k in ['RB', 'RB-SB', 'EMPC', 'DA', 'SA']}
matched = {0: L('DA'), 25: L('SA_d25'), 100: L('SA'), 250: L('SA_d250'), 500: L('SA_d500')}
rows = []
for d in deltas:
    row = dict(d=d)
    for k in ['RB', 'RB-SB', 'EMPC']:
        row[k] = evaluate(base[k], d)
    row['SA_matched'] = evaluate(matched[d], d)
    row['SA_100'] = evaluate(base['SA'], d)
    rows.append(row)
print('| delta | EMPC net | RB-SB net | SA matched net | SA@100 net | EMPC life | RB-SB life | SA matched life | SA@100 life | SA matched sd |')
for r in rows:
    print(f"| {r['d']} | {r['EMPC']['net']/1e3:.0f} | {r['RB-SB']['net']/1e3:.0f} | {r['SA_matched']['net']/1e3:.0f} | {r['SA_100']['net']/1e3:.0f} | {r['EMPC']['life']:.1f} | {r['RB-SB']['life']:.1f} | {r['SA_matched']['life']:.1f} | {r['SA_100']['life']:.1f} | {r['SA_matched']['sd']} |")
pickle.dump(rows, open('out/sens.pkl', 'wb'))
fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.8))
x = np.array(deltas)
for key, lab, c, ls, m in [('EMPC', 'EMPC', '#969696', '-', 'o'), ('RB-SB', 'RB-SB', '#fdae6b', '-', 's'),
                           ('SA_100', 'SA-MPC tuned for 100 µV', '#6baed6', '--', 'D'), ('SA_matched', 'SA-MPC tuned for true value', '#08519c', '-', '^')]:
    ax[0].plot(x, [(r[key]['net'] - r['EMPC']['net']) / 1e3 for r in rows], ls=ls, marker=m, color=c, lw=2, label=lab)
    ax[1].plot(x, [r[key]['life'] for r in rows], ls=ls, marker=m, color=c, lw=2, label=lab)
ax[0].axhline(0, color='k', lw=0.6)
ax[0].set_xlabel('True shutdown damage δ_sd (µV per cell per shutdown)'); ax[0].set_ylabel('Net value vs EMPC (k$ per year)')
ax[0].set_title('(a) SA-MPC gains more as shutdowns hurt more', loc='left', fontsize=9.5)
ax[1].set_xlabel('True shutdown damage δ_sd (µV per cell per shutdown)'); ax[1].set_ylabel('Projected stack life, mean stack (years)')
ax[1].set_title('(b) SA-MPC keeps stacks near 7 years for δ_sd ≥ 100 µV', loc='left', fontsize=9.5)
for a in ax: a.grid(alpha=0.3); a.legend(frameon=False, fontsize=8)
ax[1].set_yscale('log'); ax[1].set_yticks([1, 2, 5, 10]); ax[1].set_yticklabels(['1', '2', '5', '10'])
fig.tight_layout(); fig.savefig('fig/fig4_sensitivity.png', dpi=200, bbox_inches='tight')
