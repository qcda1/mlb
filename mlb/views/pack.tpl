% rebase('base.tpl', title=t('Pack') + f" {p['pack']}", refresh=30)
<div class="row">
<h1>{{t('Pack')}} {{p['pack']}}</h1>
<div class="seg" aria-label="{{t('Choose pack')}}">
% for q in packs:
<a href="/pack/{{q['pack']}}" class="{{'on' if q['pack'] == p['pack'] else ''}}" aria-current="{{'page' if q['pack'] == p['pack'] else 'false'}}">P{{q['pack']}}</a>
% end
</div>
<span class="sub right">{{t('Read')}} {{p['time']}}</span>
<button type="button" class="btn noprint" onclick="window.print()">{{t('Print / PDF')}}</button>
</div>
% if not p['online']:
<div class="banner bad" role="alert">{{t('This pack did not answer the last reading. Values below are from {t}.', t=p['time'])}}</div>
% end
% if p.get('values'):
<section class="grid g-kpi6" aria-label="{{t('Pack')}}">
<div class="card"><div class="k-label">{{t('SOC')}}</div><div class="num k-mid">{{p['soc']}} %</div></div>
<div class="card"><div class="k-label">{{t('Voltage')}}</div><div class="num k-mid">{{f"{p['volt']:.2f}"}} V</div></div>
<div class="card"><div class="k-label">{{t('Current')}}</div><div class="num k-mid">{{fs(p['current'])}} A</div></div>
<div class="card"><div class="k-label">{{t('Remaining / full')}}</div><div class="num k-mid">{{f"{p['remcap']:.2f}"}} / {{f"{p['totcap']:.0f}"}} Ah</div></div>
<div class="card"><div class="k-label">{{t('SOH')}}</div><div class="num k-mid">{{p['soh']}} %</div></div>
<div class="card"><div class="k-label">{{t('Cycles')}}</div><div class="num k-mid">{{p['cycles']}}</div></div>
</section>
<%
lo = min(p['cells']) - 20
hi = max(max(p['cells']) + 5, lo + 30)
bstart = par.get('BalancingStartVoltage')
bdiff = par.get('BalancingStartVoltageDifference')
a = p.get('alarms') or {}
%>
<div class="split">
<div class="main">
<section class="card" aria-label="{{t('Cell voltages')}}">
<div class="row" style="justify-content:space-between">
<h2>{{t('Cell voltages')}}</h2>
<span class="sub">{{t('max')}} <b class="num hi">{{p['cell_max']}}</b> ({{t('cell')}} {{p['cells'].index(p['cell_max']) + 1}}) · {{t('min')}} <b class="num lo">{{p['cell_min']}}</b> ({{t('cell')}} {{p['cells'].index(p['cell_min']) + 1}}) · {{t('spread')}} <b class="num">{{p['cell_diff']}} mV</b></span>
</div>
<div class="cells">
% for mv in p['cells']:
<div class="cell {{'max' if mv == p['cell_max'] else 'min' if mv == p['cell_min'] else ''}}"><span class="num">{{mv}}</span><div style="height:{{int((mv - lo) * 130 / (hi - lo)) + 4}}px"></div></div>
% end
</div>
<div class="cellno">
% for i in range(len(p['cells'])):
<span>{{i + 1}}</span>
% end
</div>
<p class="small" style="margin:10px 0 0">{{t('Scale {lo}–{hi} mV.', lo=lo, hi=hi)}}
% if bstart:
{{t('Balancing starts at {v} mV with a {d} mV spread.', v=bstart, d=bdiff)}}
% end
</p>
</section>
<section class="card" aria-label="{{t('Temperatures')}}">
<h2>{{t('Temperatures')}}</h2>
<div class="grid g-temps">
% for i, tv in enumerate(p['temps']):
<div class="temp"><div class="k-label" style="font-size:12px">{{t(temp_labels[i]) if i < len(temp_labels) else f"T{i + 1}"}}</div><div class="num">{{f"{tv:.1f}"}} °C</div></div>
% end
</div>
% if par:
<p class="small" style="margin:10px 0 0">{{t('Charging stops below {c} °C (cells). Heater on at {on} °C, off at {off} °C.', c=par.get('CellChargeUnderTemperatureProtection'), on=par.get('HeaterOnTemperature'), off=par.get('HeaterOffTemperature'))}}</p>
% end
</section>
</div>
<aside>
<section class="card" aria-label="{{t('Status')}}">
<h2>{{t('Status')}}</h2>
<ul class="states">
% for s in states:
<li class="{{'on' if s in p.get('status', []) else ''}}">{{tr(s)}}</li>
% end
</ul>
</section>
<section class="card" aria-label="{{t('Alarms, protections, faults')}}">
<h2>{{t('Alarms, protections, faults')}}</h2>
<dl class="kv" style="font-size:14px">
% for key in ('Alarms', 'Protections', 'Faults'):
<dt>{{t(key)}}</dt>
% if a.get(key):
<dd class="badtxt">{{', '.join(tr(x) for x in a[key])}}</dd>
% else:
<dd class="good">{{t('None')}}</dd>
% end
% end
<dt>{{t('Cells')}}</dt><dd>{{(t('abnormal') + ': ' + ', '.join(p.get('bad_cells'))) if p.get('bad_cells') else t('{n} normal', n=len(p['cells']))}}</dd>
<dt>{{t('Sensors')}}</dt><dd>{{(t('abnormal') + ': ' + ', '.join(p.get('bad_temps'))) if p.get('bad_temps') else t('{n} normal', n=len(p['temps']))}}</dd>
</dl>
% if events:
<h3 style="font-size:14px;margin:14px 0 6px">{{t('Recent events')}}</h3>
<ul class="events">
% for e in events:
<li><span class="num">{{local(e['dtm'])[5:16]}}</span> {{tr(e['text'])}} · {{t('started') if e['active'] else t('ended')}}</li>
% end
</ul>
% end
</section>
<section class="card" aria-label="{{t('Identification')}}">
<h2>{{t('Identification')}}</h2>
% if info:
<dl class="kv">
<dt>{{t('Pack serial')}}</dt><dd class="num">{{info.get('PackSerialNumber')}}</dd>
<dt>{{t('BMS serial')}}</dt><dd class="num">{{info.get('BmsSerialNumber')}}</dd>
<dt>{{t('BMS maker')}}</dt><dd class="num">{{info.get('BmsManufacturer')}}</dd>
<dt>{{t('Battery maker')}}</dt><dd class="num">{{info.get('BatteryManufacturer')}}</dd>
<dt>{{t('Made')}}</dt><dd class="num">{{info.get('ManufactureDate')}}</dd>
</dl>
<p class="small" style="margin:10px 0 0">{{t('Master pack: read from its BMS.')}}</p>
% elif label:
<dl class="kv">
% if label.get('serial'):
<dt>{{t('Pack serial')}}</dt><dd class="num">{{label['serial']}}</dd>
% end
% if label.get('label'):
<dt>{{t('Label')}}</dt><dd>{{label['label']}}</dd>
% end
</dl>
<p class="small" style="margin:10px 0 0">{{t('From packs.json: in a chain, only the master pack (address 0) can be identified over RS485.')}}</p>
% elif pack_n != 0:
<p class="small">{{t('In a chain, only the master pack (address 0) can be identified over RS485. Add this pack to packs.json to show its serial here.')}}</p>
% else:
<p class="small">{{t('Not read yet.')}}</p>
% end
</section>
</aside>
</div>
% end
