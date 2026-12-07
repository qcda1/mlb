% rebase('base.tpl', title=t('Bank overview'), refresh=30)
<div class="row">
<h1>{{t('Battery bank')}} · {{len(packs)}} {{t('packs')}}</h1>
<span class="sub">Maple Leaf Beaver 51.2 V 100 Ah · {{t('page refreshes every 30 s')}}</span>
<button type="button" class="btn right noprint" onclick="window.print()">{{t('Print / PDF')}}</button>
</div>
% if bank:
<section class="grid g-kpi" aria-label="{{t('Bank overview')}}">
<div class="card"><div class="k-label">{{t('State of charge')}}</div><div class="k-val num">{{f"{bank['soc']:.0f}"}} %</div><div class="meter"><div style="width:{{bank['soc']}}%"></div></div></div>
<div class="card"><div class="k-label">{{t('Remaining')}}</div><div class="k-val num">{{f"{bank['remcap']:.1f}"}} Ah</div><div class="small">{{t('of')}} {{f"{bank['totcap']:.0f}"}} Ah · {{f"{bank['kwh']:.1f}"}} kWh</div></div>
<div class="card"><div class="k-label">{{t('Bank voltage')}}</div><div class="k-val num">{{f"{bank['volt']:.2f}"}} V</div><div class="small">{{t('spread {v} V between packs', v=f"{bank['spread']:.2f}")}}</div></div>
<div class="card"><div class="k-label">{{t('Current · power')}}</div><div class="k-val num">{{fs(bank['current'])}} A</div><div class="small">{{t('charging') if bank['current'] > 0.2 else t('discharging') if bank['current'] < -0.2 else t('idle')}} · {{fs(bank['power'], 0)}} W</div></div>
<div class="card"><div class="k-label">{{t('Alarms')}}</div>
% if not alerts:
<div class="k-big good">{{t('All clear')}}</div><div class="small">{{t('no alarm, protection or fault')}}</div>
% else:
<div class="k-big badtxt">{{t('{n} active', n=len(alerts))}}</div><div class="small">{{t('see the banner above')}}</div>
% end
</div>
</section>
% end
<section class="grid g-packs" aria-label="{{t('packs')}}">
% for p in packs:
% has_alert = any(a[0] == p['pack'] for a in alerts)
<a class="card pack {{'alert' if has_alert else ''}}" href="/pack/{{p['pack']}}">
<div class="row" style="justify-content:space-between">
<span style="font-weight:600;font-size:16px">{{t('Pack')}} {{p['pack']}}</span>
% if not p['online']:
<span class="chip bad">{{t('Not answering')}}</span>
% elif p.get('problems'):
<span class="chip bad">{{tr(p['problems'][0])}}</span>
% elif 'Charging' in p.get('status', []):
<span class="chip ok">{{t('Charging')}}</span>
% elif 'Discharging' in p.get('status', []):
<span class="chip ok">{{t('Discharging')}}</span>
% else:
<span class="chip info">{{t('Idle')}}</span>
% end
</div>
% if p.get('values'):
<div class="soc"><span class="num">{{f"{p['soc']:.0f}"}}</span><span class="sub">% SOC</span></div>
<div class="meter"><div style="width:{{p['soc']}}%"></div></div>
<dl>
<div><dt>{{t('Voltage')}}</dt><dd class="num">{{f"{p['volt']:.2f}"}} V</dd></div>
<div><dt>{{t('Current')}}</dt><dd class="num">{{fs(p['current'])}} A</dd></div>
<div><dt>{{t('Remaining')}}</dt><dd class="num">{{f"{p['remcap']:.2f}"}} Ah</dd></div>
<div><dt>{{t('Cycles · SOH')}}</dt><dd class="num">{{p['cycles']}} · {{p['soh']}} %</dd></div>
<div><dt>{{t('Cell spread')}}</dt><dd class="num">{{p['cell_diff']}} mV</dd></div>
<div><dt>{{t('Temperature')}}</dt><dd class="num">{{f"{p['temp_min']:.1f}"}}–{{f"{p['temp_max']:.1f}"}} °C</dd></div>
</dl>
<div class="tags">
% for s, tag in (('Charge MOSFET on', 'CHG MOS'), ('Discharge MOSFET on', 'DSG MOS'), ('Heater on', 'HEATER')):
% if s in p.get('status', []):
<span class="tag">{{tag}}</span>
% end
% end
</div>
% end
</a>
% end
</section>
<p class="small" style="margin:0">{{t('Last reading')}} {{local(st.get('last_live'))}}. {{t('Sources: Pylontech 42H and 44H, read every {s} s by the collector.', s=st.get('interval', 30))}}</p>
