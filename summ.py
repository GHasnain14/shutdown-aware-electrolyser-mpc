import pickle, glob, numpy as np
from plant import P
rows = []
for tag in ['RB', 'RB-SB', 'EMPC', 'DA', 'SA', 'SA_noB', 'SA_d25', 'SA_d250', 'SA_d500']:
    try: r = pickle.load(open(f'out/{tag}.pkl', 'rb'))
    except Exception: continue
    sdshare = r['sd_damage_uV'] / r['dV'].sum()
    print(f"{tag:8s} H2={r['h2']/1e3:.1f}t sd={r['sd']} cold={r['cold']} hot={r['hot']} run_h={r['run_hours']:.0f} sb_h={r['sb_hours']:.0f} "
          f"dVmean={r['dV_mean']/1e3:.2f}mV dVmax={r['dV_max']/1e3:.2f}mV sdshare={sdshare*100:.0f}% life_worst={r['life_years_worst']:.1f}y "
          f"kWh/kg={r['kwh_per_kg']:.2f} curt={r['curt']/1e3:.0f}MWh Esb={r['E_sb']/1e3:.0f}MWh batt_thr={(r['E_ch']+r['E_dis'])/1e3:.0f}MWh "
          f"H2val={r['h2_value']/1e3:.0f}k deg={r['deg_cost']/1e3:.0f}k bat={r['bat_cost']/1e3:.1f}k net={r['net_value']/1e3:.0f}k fails={r['fails']} forced={r['forced']} lost={r['lost']/1e3:.0f}MWh t={r['runtime']:.0f}s")
