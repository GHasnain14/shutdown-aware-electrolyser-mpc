import numpy as np, time, pickle, sys, warnings
warnings.filterwarnings('ignore')
from plant import Plant, P
from profiles import make_profiles
from control import MPC, Rule

N = 24


def simulate(ctrl, days=365, start_day=0, delta_sd=100.0, fc_err=0.0, plant_par=None, seed=0,
             delta_sd_ctrl=None, battery=True, keep=False):
    prof = make_profiles()
    pp = dict(plant_par or {})
    if not battery:
        pp['P_b'] = 0.0
    plant = Plant(params=pp, delta_sd=delta_sd)
    dctrl = delta_sd if delta_sd_ctrl is None else delta_sd_ctrl
    cpar = {} if battery else {'P_b': 0.0}
    if ctrl in ('EMPC', 'DA', 'SA'):
        c = MPC(mode=ctrl, N=N, p=cpar, battery=battery, delta_sd=dctrl)
    else:
        c = Rule(standby=(ctrl == 'RB-SB'), battery=battery, p=cpar)
    rng = np.random.default_rng(seed)
    H0, H = start_day * 24, days * 24
    ren_all = prof['ren']
    rec = {k: np.zeros(H) for k in ['h2', 'non', 'nsb', 'soc', 'ren', 'curt', 'sd', 'cold', 'Est', 'Esb']}
    tot = dict(h2=0, sd=0, cold=0, hot=0, E_stack=0, E_sb=0, E_bop=0, curt=0, E_ch=0, E_dis=0, lost=0, forced=0)
    t0 = time.time(); fails = 0
    for i in range(H):
        k = H0 + i
        idx = np.arange(k, k + N) % len(ren_all)
        truth = ren_all[idx]
        fc = truth.copy()
        if fc_err > 0:
            lead = np.sqrt(np.arange(N) / N)          # zero error for the current hour
            fc = np.clip(truth * (1 + fc_err * lead * rng.standard_normal(N))
                         + fc_err * 2000 * lead * rng.standard_normal(), 0, None)
        n_on = sum(m == 'on' for m in plant.mode); n_sb = sum(m == 'sb' for m in plant.mode)
        if isinstance(c, MPC):
            a = c.act(fc, plant.soc, n_on, n_sb)
            if a is None:
                fails += 1
                a = Rule(standby=False, battery=battery, p=cpar).act(truth[0], plant.soc, n_on, n_sb)
        else:
            a = c.act(truth[0], plant.soc, n_on, n_sb)
        o = plant.step(truth[0], *a)
        tot['h2'] += o['h2']; tot['sd'] += o['sd']; tot['cold'] += o['cold']; tot['hot'] += o['hot']
        tot['E_stack'] += o['E_stack']; tot['E_sb'] += o['E_sb']; tot['E_bop'] += o['E_bop']
        tot['curt'] += o['curt']; tot['E_ch'] += o['E_ch']; tot['E_dis'] += o['E_dis']
        tot['lost'] += o['lost_start']; tot['forced'] += o['forced']
        rec['h2'][i] = o['h2']; rec['non'][i] = o['n_on']; rec['nsb'][i] = o['n_sb']; rec['soc'][i] = o['soc']
        rec['ren'][i] = truth[0]; rec['curt'][i] = o['curt']; rec['sd'][i] = o['sd']; rec['cold'][i] = o['cold']
        rec['Est'][i] = o['E_stack']; rec['Esb'][i] = o['E_sb']
    p = plant.p
    dV = plant.dV.copy()   # uV per cell, incl. shutdown damage
    r = dict(ctrl=ctrl, days=days, delta_sd=delta_sd, fails=fails, runtime=time.time() - t0, **tot)
    r['dV_mean'] = dV.mean(); r['dV_max'] = dV.max(); r['dV'] = dV
    r['sd_damage_uV'] = plant.n_sd.sum() * p['DELTA_SD']
    r['deg_cost'] = dV.sum() * p['c_uV']
    r['bat_cost'] = p['c_b'] * (tot['E_ch'] + tot['E_dis'])
    r['h2_value'] = tot['h2'] * p['h2_value']
    r['net_value'] = r['h2_value'] - r['deg_cost'] - r['bat_cost']
    r['kwh_per_kg'] = (tot['E_stack'] + tot['E_sb'] + tot['E_bop']) / max(tot['h2'], 1e-9)
    r['life_years_worst'] = p['dV_eol'] * 1e6 / (dV.max() * 365 / days)
    r['life_years_mean'] = p['dV_eol'] * 1e6 / (dV.mean() * 365 / days)
    r['run_hours'] = rec['non'].sum(); r['sb_hours'] = rec['nsb'].sum()
    if keep:
        r['rec'] = rec
    return r


if __name__ == '__main__':
    ctrl = sys.argv[1]; days = int(sys.argv[2])
    r = simulate(ctrl, days)
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k not in ('dV',)})
