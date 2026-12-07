import pickle, numpy as np
from multiprocessing import Pool
from run import simulate
from plant import P
START, DAYS, NS = 60, 28, 6

def job(a):
    grp, err, ctrl, i = a
    kw = dict(ctrl=ctrl, days=DAYS, start_day=START, fc_err=err, seed=100 + i)
    if grp == 'mismatch':
        rng = np.random.default_rng(500 + i)
        kw['plant_par'] = dict(P_sb=P['P_sb'] * rng.uniform(0.5, 2.0), C_th=P['C_th'] * rng.uniform(0.7, 1.3),
                               UA=P['UA'] * rng.uniform(0.7, 1.3), deg_op=P['deg_op'] * rng.uniform(0.7, 1.3),
                               min_load=rng.uniform(0.17, 0.25))
    r = simulate(**kw)
    r.update(group=grp, err=err, sample=i)
    return r

if __name__ == '__main__':
    jobs = [('nominal', 0.0, c, 0) for c in ['EMPC', 'SA', 'RB-SB']]
    for e in [0.1, 0.2, 0.3]:
        for i in range(NS):
            for c in ['EMPC', 'SA']:
                jobs.append((f'fc{e}', e, c, i))
    for i in range(NS):
        for c in ['EMPC', 'SA']:
            jobs.append(('mismatch', 0.2, c, i))
    import os
    res = pickle.load(open('out/mc.pkl', 'rb')) if os.path.exists('out/mc.pkl') else []
    done = {(r['group'], r['ctrl'], r['sample']) for r in res}
    jobs = [j for j in jobs if (j[0], j[2], j[3]) not in done]
    print('remaining', len(jobs), flush=True)
    with Pool(2) as p:
        for k, r in enumerate(p.imap_unordered(job, jobs)):
            res.append(r); print(k, len(jobs), flush=True)
            pickle.dump(res, open('out/mc.pkl', 'wb'))
    print('done')
