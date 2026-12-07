import pickle, sys, os
from multiprocessing import Pool
from run import simulate

def job(a):
    tag, kw = a
    f = f'out/{tag}.pkl'
    if os.path.exists(f):
        return tag, 'cached'
    r = simulate(keep=True, **kw)
    pickle.dump(r, open(f, 'wb'))
    return tag, round(r['runtime'])

if __name__ == '__main__':
    jobs = [('SA', dict(ctrl='SA')), ('EMPC', dict(ctrl='EMPC')), ('DA', dict(ctrl='DA')),
            ('SA_noB', dict(ctrl='SA', battery=False)), ('RB', dict(ctrl='RB')), ('RB-SB', dict(ctrl='RB-SB')),
            ('SA_d25', dict(ctrl='SA', delta_sd=25.0)), ('SA_d250', dict(ctrl='SA', delta_sd=250.0)),
            ('SA_d500', dict(ctrl='SA', delta_sd=500.0))]
    with Pool(2) as p:
        for o in p.imap_unordered(job, jobs):
            print(o, flush=True)
