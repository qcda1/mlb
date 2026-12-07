% rebase('base.tpl', title=t('History'))
<%
KIND = {'prot': ('Protection', 'bad'), 'alarm': ('Alarm', 'warn'), 'rec': ('Recovery', 'ok'), 'info': ('Info', 'info')}
EKIND = {'alarm': ('Alarm', 'warn'), 'protection': ('Protection', 'bad'), 'fault': ('Fault', 'bad'), 'cell': ('Cell', 'warn'), 'temp': ('Temp', 'warn'), 'link': ('Link', 'info')}
%>
<div class="row">
<h1>{{t('History')}}</h1>
<div class="seg" aria-label="{{t('Choose history')}}">
<a href="/history?tab=bms" class="{{'on' if tab == 'bms' else ''}}">{{t('BMS history · pack 0')}}</a>
<a href="/history?tab=events" class="{{'on' if tab == 'events' else ''}}">{{t('Bank events · all packs')}}</a>
</div>
<div class="right row noprint">
<button type="button" class="btn" onclick="window.print()">{{t('Print / PDF')}}</button>
<a class="btn primary" href="{{'/export/history.csv' if tab == 'bms' else '/export/events.csv'}}">{{t('Export CSV')}}</a>
</div>
</div>
% if tab == 'bms':
<div class="printonly"><h2>{{t('BMS history · pack 0')}}</h2></div>
<div class="banner warn"><span>{{t("Only pack 0 answers history requests on this bus. These events are pack 0's own (one pack's voltage and current), not the whole bank's. {n} records, read {t}.", n=counts['all'], t=local(st.get('last_history')))}}</span></div>
<div class="seg" aria-label="{{t('Filter events')}}">
% for k, label in (('all', 'All'), ('prot', 'Protections'), ('alarm', 'Alarms'), ('rec', 'Recoveries'), ('info', 'Info')):
<a href="/history?tab=bms&kind={{k}}" class="{{'on' if kind == k else ''}}">{{t(label)}} · {{counts[k]}}</a>
% end
</div>
<section class="card scroll flush" aria-label="{{t('BMS history · pack 0')}}">
<table>
<thead><tr><th class="l" scope="col">{{t('Time')}}</th><th class="l" scope="col">{{t('Event')}}</th><th scope="col">{{t('Pack V')}}</th><th scope="col">{{t('Current A')}}</th><th scope="col">{{t('Remaining Ah')}}</th><th scope="col">{{t('SOC %')}}</th><th scope="col">{{t('Cell max')}}</th><th scope="col">{{t('Cell min')}}</th><th scope="col">{{t('Spread mV')}}</th></tr></thead>
<tbody>
% for r in recs:
% k = KIND[r['kind']]
<tr>
<td class="l num">{{r['Time'] or '—'}}</td>
<td class="l"><span class="ev {{k[1]}}">{{t(k[0])}}</span>{{tr(r['Event'])}}</td>
<td class="num">{{f"{r['PackVolt']:.2f}"}}</td><td class="num">{{fs(r['Current'])}}</td><td class="num">{{f"{r['RemCap']:.2f}"}}</td>
<td class="num">{{r['SOC']}}</td><td class="num">{{r['VCellMax']}}</td><td class="num">{{r['VCellMin']}}</td>
<td class="num {{'hi' if r['VCellDiff'] > 100 else ''}}">{{r['VCellDiff']}}</td>
</tr>
% end
</tbody>
</table>
</section>
<p class="small" style="margin:0">{{t('Newest first. Records without a valid date in the BMS have no time. Source: Topband commands 04H, 01H, 03H.')}}</p>
% else:
<div class="printonly"><h2>{{t('Bank events · all packs')}}</h2></div>
<div class="banner ok"><span>{{t('Alarms, protections, faults and lost communication seen by the collector on every pack, since it started. Times are local.')}}</span></div>
<section class="card scroll flush" aria-label="{{t('Bank events · all packs')}}">
<table>
<thead><tr><th class="l" scope="col">{{t('Time')}}</th><th scope="col">{{t('Pack')}}</th><th class="l" scope="col">{{t('Event')}}</th><th class="l" scope="col">{{t('State')}}</th></tr></thead>
<tbody>
% for e in events:
% k = EKIND.get(e['kind'], ('Info', 'info'))
<tr>
<td class="l num">{{local(e['dtm'])}}</td><td class="num">{{e['pack']}}</td>
<td class="l"><span class="ev {{k[1]}}">{{t(k[0])}}</span>{{tr(e['text'])}}</td>
<td class="l">{{t('started') if e['active'] else t('ended')}}</td>
</tr>
% end
% if not events:
<tr><td class="l" colspan="4">{{t('No event yet.')}}</td></tr>
% end
</tbody>
</table>
</section>
% end
