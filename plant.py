"""Off-grid wind/PV -> multi-stack alkaline electrolyser plant with battery.

Electrochemistry: Ulleberg (2003) U-I model (r1, r2, s, t1, t2, t3) with log10,
Faraday efficiency eta_F = j^2/(f1 + j^2) * f2 (f1 = 250 mA^2/cm^4, f2 = 0.98 at 80 C).
Degradation: steady 3.2 uV/h per cell while active (DOE 2022 status, 3.2 mV/kh),
plus an uncertain per-shutdown penalty DELTA_SD (uV per cell) for cold shutdowns
(reverse-current damage); protective-current standby avoids it.
"""
import numpy as np

F = 96485.0
MH2 = 2.016e-3  # kg/mol
U_TN = 1.48     # thermoneutral voltage, V

ULL = dict(r1=8.05e-5, r2=-2.5e-7, s=0.185, t1=-0.1002, t2=8.424, t3=247.3, f1=250.0, f2=0.98)

P = dict(
    n_stack=5, A_cell=2.6, n_cell=119, P_rated=2000.0,   # kW per stack
    min_load=0.20,                                          # fraction of rated power (gas purity)
    T_nom=80.0, T_amb=15.0, C_th=30e3, UA=5.0,              # kJ/K, kW/K per stack
    T_sb=70.0,                                              # standby temperature held by heater
    P_sb=40.0,                                              # kW per stack in protective-current standby (incl. heater, pumps)
    bop_frac=0.03, bop_fix=15.0,                            # BoP: 3 % of stack power + 15 kW per running stack
    deg_op=3.2, deg_sb=3.2,                                 # uV/h per cell while running / in standby
    DELTA_SD=100.0,                                         # uV per cell per cold shutdown (uncertain; swept)
    dV_eol=0.192,                                           # V per cell at end of life (3.2 uV/h x 60,000 h)
    stack_cost=250.0 * 2000.0,                              # $ per stack (250 $/kW, DOE 2022 status)
    # battery
    E_b=4000.0, P_b=2000.0, eta_b=0.95, soc_min=0.1, soc_max=0.9, c_b=0.02,  # kWh, kW, one-way, $/kWh throughput
    h2_value=4.0,                                           # $/kg
)
P['c_uV'] = P['stack_cost'] / (P['dV_eol'] * 1e6)          # $ per uV per cell of one stack


def cell_voltage(j, T, dV=0.0):
    """j in A/m2, T in C."""
    u = ULL
    ohm = (u['r1'] + u['r2'] * T) * j
    t = u['t1'] + u['t2'] / T + u['t3'] / T ** 2
    act = u['s'] * np.log10(np.maximum(t * j, 0) + 1.0)
    return 1.229 + ohm + act + dV


def faraday(j):
    jm = j / 10.0  # A/m2 -> mA/cm2
    return jm ** 2 / (ULL['f1'] + jm ** 2) * ULL['f2']


def stack_power(j, T, dV=0.0):
    return P['n_cell'] * cell_voltage(j, T, dV) * j * P['A_cell'] / 1000.0  # kW


def solve_j(Pkw, T, dV=0.0):
    lo, hi = 0.0, 8000.0
    for _ in range(50):
        m = 0.5 * (lo + hi)
        if stack_power(m, T, dV) > Pkw:
            hi = m
        else:
            lo = m
    return 0.5 * (lo + hi)


def h2_rate(Pkw, T, dV=0.0):
    """kg/h of hydrogen for stack DC power Pkw."""
    if Pkw <= 0:
        return 0.0, 0.0, 0.0
    j = solve_j(Pkw, T, dV)
    I = j * P['A_cell']
    U = cell_voltage(j, T, dV)
    mol_s = P['n_cell'] * faraday(j) * I / (2 * F)
    q = P['n_cell'] * I * max(U - U_TN, 0) / 1000.0  # kW heat
    return mol_s * MH2 * 3600.0, q, j


class Plant:
    def __init__(self, params=None, delta_sd=None, soc0=0.5):
        self.p = dict(P)
        if params:
            self.p.update(params)
        if delta_sd is not None:
            self.p['DELTA_SD'] = delta_sd
        n = self.p['n_stack']
        self.mode = ['off'] * n          # 'on' | 'sb' | 'off'
        self.T = [self.p['T_amb']] * n
        self.dV = np.zeros(n)            # uV per cell
        self.n_sd = np.zeros(n, int)
        self.n_cold = np.zeros(n, int)
        self.soc = soc0

    def assign(self, n_on, n_sb):
        """Map aggregate commands to physical stacks (minimise transitions, then wear-level)."""
        n = self.p['n_stack']
        idx = list(range(n))
        rank = lambda i: ({'on': 0, 'sb': 1, 'off': 2}[self.mode[i]], self.dV[i])
        order = sorted(idx, key=rank)
        on = set(order[:n_on])
        rest = [i for i in order if i not in on]
        rest = sorted(rest, key=lambda i: ({'sb': 0, 'on': 1, 'off': 2}[self.mode[i]], self.dV[i]))
        sb = set(rest[:n_sb])
        new = []
        events = dict(sd=0, cold=0, hot=0)
        for i in idx:
            m = 'on' if i in on else ('sb' if i in sb else 'off')
            if m == 'off' and self.mode[i] in ('on', 'sb'):
                events['sd'] += 1; self.n_sd[i] += 1
                self.dV[i] += self.p['DELTA_SD']
            if m == 'on' and self.mode[i] == 'off':
                events['cold'] += 1; self.n_cold[i] += 1
            if m == 'on' and self.mode[i] == 'sb':
                events['hot'] += 1
            new.append(m)
        prev = self.mode
        self.mode = new
        return events, prev

    def step(self, ren, n_on, n_sb, P_st, pc, pd, dt=1.0, nsub=4):
        """ren: available renewable kW (hour average); P_st: total stack DC power set-point (kW)."""
        p = self.p
        events, prev = self.assign(int(n_on), int(n_sb))
        on = [i for i in range(p['n_stack']) if self.mode[i] == 'on']
        h = dt / nsub
        out = dict(h2=0.0, E_stack=0.0, E_sb=0.0, E_bop=0.0, curt=0.0, E_ch=0.0, E_dis=0.0, lost_start=0.0,
                   forced=0, **events)
        for k in range(nsub):
            # stacks cold-started this hour cannot take power in the first sub-step (purge / pressurisation)
            avail = [i for i in on if not (k == 0 and prev[i] == 'off')]
            n_av = len(avail)
            n_sb_now = sum(1 for m in self.mode if m == 'sb')
            Pst = P_st * (n_av / max(len(on), 1)) if on else 0.0
            if on and n_av < len(on):
                out['lost_start'] += (P_st - Pst) * h
            Pst = min(Pst, n_av * p['P_rated'])
            if n_av:
                Pst = max(Pst, n_av * p['min_load'] * p['P_rated'])
            load = Pst + n_sb_now * p['P_sb'] + p['bop_frac'] * Pst + p['bop_fix'] * n_av
            # battery: follow set-points, then fix any balance error
            cap_dis = max(0.0, (self.soc - p['soc_min']) * p['E_b'] * p['eta_b'] / h)
            cap_ch = max(0.0, (p['soc_max'] - self.soc) * p['E_b'] / p['eta_b'] / h)
            pdk = min(pd, p['P_b'], cap_dis); pck = min(pc, p['P_b'], cap_ch)
            net = ren + pdk - pck - load
            if net < 0:   # deficit: more battery, then reduce stack power, then drop stacks
                extra = min(-net, p['P_b'] - pdk + pck, cap_dis + pck)
                take_ch = min(pck, extra); pck -= take_ch; extra -= take_ch
                pdk += extra; net = ren + pdk - pck - load
            if net < 0 and n_av:
                red = min(-net / (1 + p['bop_frac']), Pst - n_av * p['min_load'] * p['P_rated'])
                Pst -= red; load = Pst + n_sb_now * p['P_sb'] + p['bop_frac'] * Pst + p['bop_fix'] * n_av
                net = ren + pdk - pck - load
            while net < -1e-6 and (avail or n_sb_now):
                out['forced'] += 1
                if avail:   # drop one running stack to standby if energy allows, else off
                    i = avail.pop()
                    self.mode[i] = 'sb'; on.remove(i)
                else:
                    i = [j for j in range(p['n_stack']) if self.mode[j] == 'sb'][0]
                    self.mode[i] = 'off'; self.n_sd[i] += 1; self.dV[i] += p['DELTA_SD']; out['sd'] += 1
                n_av = len(avail); n_sb_now = sum(1 for m in self.mode if m == 'sb')
                Pst = min(Pst, n_av * p['P_rated']) if n_av else 0.0
                if n_av:
                    Pst = max(Pst, n_av * p['min_load'] * p['P_rated'])
                load = Pst + n_sb_now * p['P_sb'] + p['bop_frac'] * Pst + p['bop_fix'] * n_av
                net = ren + pdk - pck - load
                if net < 0 and n_av:
                    red = min(-net / (1 + p['bop_frac']), Pst - n_av * p['min_load'] * p['P_rated'])
                    Pst -= red; load = Pst + n_sb_now * p['P_sb'] + p['bop_frac'] * Pst + p['bop_fix'] * n_av
                    net = ren + pdk - pck - load
            if net > 0:   # surplus: charge battery further, else curtail
                add = min(net, p['P_b'] - pck, cap_ch - pck)
                add = max(add, 0.0); pck += add; net -= add
                out['curt'] += net * h
            self.soc += (pck * p['eta_b'] - pdk / p['eta_b']) * h / p['E_b']
            out['E_ch'] += pck * h; out['E_dis'] += pdk * h
            out['E_stack'] += Pst * h; out['E_sb'] += n_sb_now * p['P_sb'] * h
            out['E_bop'] += (p['bop_frac'] * Pst + p['bop_fix'] * n_av) * h
            # stacks
            for i in range(p['n_stack']):
                if self.mode[i] == 'on' and i in avail:
                    Pi = Pst / max(n_av, 1)
                    m, q, j = h2_rate(Pi, self.T[i], self.dV[i] * 1e-6)
                    out['h2'] += m * h
                    dT = (q - p['UA'] * (self.T[i] - p['T_amb'])) / p['C_th'] * 3600 * h
                    self.T[i] = min(self.T[i] + dT, p['T_nom'])   # cooling holds 80 C
                    self.dV[i] += p['deg_op'] * h
                elif self.mode[i] == 'on':   # cold start purge
                    dT = (-p['UA'] * (self.T[i] - p['T_amb'])) / p['C_th'] * 3600 * h
                    self.T[i] += dT
                    self.dV[i] += p['deg_op'] * h
                elif self.mode[i] == 'sb':
                    self.T[i] = max(self.T[i] - p['UA'] * (self.T[i] - p['T_amb']) / p['C_th'] * 3600 * h, p['T_sb'])
                    self.dV[i] += p['deg_sb'] * h
                else:
                    self.T[i] += -p['UA'] * (self.T[i] - p['T_amb']) / p['C_th'] * 3600 * h
        out['soc'] = self.soc
        out['n_on'] = sum(1 for m in self.mode if m == 'on')
        out['n_sb'] = sum(1 for m in self.mode if m == 'sb')
        return out
