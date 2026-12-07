"""Controllers for the multi-stack alkaline electrolyser plant.

MPC modes (hourly, 24 h horizon, MILP solved with HiGHS):
  EMPC : maximise hydrogen minus battery wear (no stack degradation)
  DA   : + steady operating degradation (cost per running/standby stack-hour)
  SA   : + shutdown (reverse-current) damage per cold shutdown -> proposed
Rule-based:
  RB    : equal load sharing, cold shutdown when power is short, battery bridges one stack at minimum load
  RB-SB : as RB, but stacks go to protective-current standby instead of shutting down whenever possible;
          the battery is reserved for standby power (no production bridging)
"""
import numpy as np
import cvxpy as cp
from plant import P, h2_rate

_Ps = np.linspace(P['min_load'] * P['P_rated'], P['P_rated'], 33)
_H = np.array([h2_rate(x, P['T_nom'])[0] for x in _Ps])
A_H2, B_H2 = np.polyfit(_Ps, _H, 1)   # kg/h per kW, kg/h per running stack


class MPC:
    def __init__(self, mode='SA', N=24, p=None, battery=True, delta_sd=None):
        self.p = dict(P); self.p.update(p or {})
        if delta_sd is not None:
            self.p['DELTA_SD'] = delta_sd
        p = self.p
        self.mode, self.N = mode, N
        n, S = N, p['n_stack']
        self.ren = cp.Parameter(n, nonneg=True)
        self.soc0 = cp.Parameter(); self.on0 = cp.Parameter(); self.sb0 = cp.Parameter()
        non = cp.Variable(n, integer=True); nsb = cp.Variable(n, integer=True)
        sd = cp.Variable(n, nonneg=True)
        Pst = cp.Variable(n, nonneg=True)
        pc = cp.Variable(n, nonneg=True); pd = cp.Variable(n, nonneg=True)
        soc = cp.Variable(n + 1)
        Pb = p['P_b'] if battery else 0.0
        off = S - non - nsb
        off_prev = cp.hstack([S - self.on0 - self.sb0, off[:-1]])
        cons = [non >= 0, nsb >= 0, non + nsb <= S,
                Pst >= p['min_load'] * p['P_rated'] * non, Pst <= p['P_rated'] * non,
                pc <= Pb, pd <= Pb, soc[0] == self.soc0,
                soc[1:] == soc[:-1] + (p['eta_b'] * pc - pd / p['eta_b']) / p['E_b'],
                soc[1:] >= p['soc_min'], soc[1:] <= p['soc_max'],
                sd >= off - off_prev,
                self.ren + pd - pc - Pst * (1 + p['bop_frac']) - p['bop_fix'] * non - p['P_sb'] * nsb >= 0]
        h2 = A_H2 * Pst + B_H2 * non
        val = (p['h2_value'] * cp.sum(h2) - p['c_b'] * cp.sum(pc + pd)
               + p['h2_value'] * A_H2 * p['eta_b'] * p['E_b'] * soc[n] * 0.9)
        c_hr = p['deg_op'] * p['c_uV']
        if mode in ('DA', 'SA'):
            val -= c_hr * cp.sum(non) + p['deg_sb'] * p['c_uV'] * cp.sum(nsb)
        if mode == 'SA':
            val -= p['DELTA_SD'] * p['c_uV'] * cp.sum(sd)
        if mode == 'EMPC':
            cons += [nsb == 0]     # standby has no value without a degradation model
        self.prob = cp.Problem(cp.Maximize(val), cons)
        self.v = dict(non=non, nsb=nsb, Pst=Pst, pc=pc, pd=pd, soc=soc, sd=sd)

    def act(self, ren_fc, soc, n_on, n_sb):
        self.ren.value = np.maximum(ren_fc, 0)
        self.soc0.value = soc; self.on0.value = n_on; self.sb0.value = n_sb
        self.prob.solve(solver=cp.HIGHS, time_limit=20)
        v = self.v
        if v['non'].value is None:
            return None
        return (int(round(v['non'].value[0])), int(round(v['nsb'].value[0])), float(v['Pst'].value[0]),
                float(v['pc'].value[0]), float(v['pd'].value[0]))


class Rule:
    def __init__(self, standby=False, battery=True, p=None):
        self.p = dict(P); self.p.update(p or {})
        self.standby, self.battery = standby, battery

    def act(self, ren, soc, n_on, n_sb):
        p = self.p; S = p['n_stack']
        Pmin, Pr = p['min_load'] * p['P_rated'], p['P_rated']
        bat_dis = (min(p['P_b'], (soc - p['soc_min']) * p['E_b'] * p['eta_b']) if self.battery else 0.0)
        bat_dis = max(bat_dis, 0.0)
        Ps = ren / (1 + p['bop_frac'])
        k = int(min(S, np.floor((Ps - p['bop_fix'] * S) / Pmin))) if Ps > Pmin else 0
        k = max(k, 0)
        while k > 0 and k * (Pmin * (1 + p['bop_frac']) + p['bop_fix']) > ren:
            k -= 1
        pc = pd = 0.0
        if k == 0 and not self.standby:
            need = Pmin * (1 + p['bop_frac']) + p['bop_fix']
            if ren + bat_dis >= need:          # battery bridges one stack at minimum load
                k = 1; pd = need - ren
        Pst = min(k * Pr, max(k * Pmin, (ren + pd - p['bop_fix'] * k) / (1 + p['bop_frac'])))
        used = Pst * (1 + p['bop_frac']) + p['bop_fix'] * k
        sb = 0
        if self.standby:
            spare = ren + pd - used
            want = S - k
            # power standby from surplus first, then battery
            sb_free = int(min(want, max(spare, 0) // p['P_sb']))
            sb = sb_free
            room = bat_dis - pd
            while sb < want and room >= p['P_sb']:
                sb += 1; pd += p['P_sb']; room -= p['P_sb']
            used += sb * p['P_sb']
        surplus = ren + pd - used
        if surplus > 0 and self.battery:
            pc = min(surplus, p['P_b'])
        return k, sb, Pst, pc, pd
