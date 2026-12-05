% rebase('base.tpl', title=t('Parameters'))
<div class="row">
<h1>{{t('BMS parameters')}}</h1>
<span class="chip info">{{t('Read-only')}}</span>
<div class="right row noprint">
<button type="button" class="btn" onclick="window.print()">{{t('Print / PDF')}}</button>
<a class="btn primary" href="/export/parameters.csv">{{t('Export CSV')}}</a>
</div>
</div>
% if not sets:
<div class="banner warn">{{t('Parameters not read yet: the collector reads them at start, then every 6 hours.')}}</div>
% elif not diff:
<div class="banner ok" role="status"><span>{{t('All {n} packs have identical settings ({k} values compared). Read {t}.', n=len(sets), k=len(ref) - 2, t=read)}}</span></div>
% else:
<div class="banner warn" role="status"><span>{{t('{n} setting(s) differ between packs: highlighted below (values of pack 0 shown, hover for the others). Read {t}.', n=len(diff), t=read)}}</span></div>
% end
% if sets:
<div class="grid g-params">
% for title, rows in groups:
<section class="card scroll">
<h2 style="margin-bottom:8px">{{t('Voltage ') if title == 'Voltage' else t(title)}}</h2>
<table>
<thead><tr><th class="l" scope="col"></th><th scope="col">{{t('Alarm')}}</th><th scope="col">{{t('Recovery')}}</th><th scope="col">{{t('Protect')}}</th><th scope="col">{{t('Recovery')}}</th><th scope="col">{{t('Delay')}}</th></tr></thead>
<tbody>
% for row in rows:
% keys = [k for k in row[1:] if k]
<tr class="{{'diff' if diff & set(keys) else ''}}" title="{{per_pack(keys) if diff & set(keys) else ''}}">
<th class="l rowh" scope="row">{{t(row[0])}} <span class="small">{{unit_of(row)}}</span></th>
<td class="num">{{t(val(row[1]))}}</td><td class="num">{{t(val(row[2]))}}</td><td class="num" style="font-weight:500">{{t(val(row[3]))}}</td><td class="num">{{t(val(row[4]))}}</td>
<td class="num">{{t(val(row[5])) if units.get(row[5]) != 's' else (val(row[5]) + ' s')}}</td>
</tr>
% end
</tbody>
</table>
</section>
% end
<section class="card scroll">
<h2 style="margin-bottom:8px">{{t('Balancing, heater, capacity, recovery')}}</h2>
<table><tbody>
% for label, k1, k2 in misc:
% keys = [k for k in (k1, k2) if k]
<tr class="{{'diff' if diff & set(keys) else ''}}" title="{{per_pack(keys) if diff & set(keys) else ''}}">
<th class="l rowh" scope="row">{{t(label)}}</th>
<td class="num">{{' / '.join(t(val(k)) for k in keys)}} {{units.get(k1, '') if units.get(k1) not in ('ms', 'min') else ''}}</td>
</tr>
% end
</tbody></table>
</section>
</div>
% end
<p class="small" style="margin:0">{{t('Source: Topband command 83H. Writing parameters is deliberately not offered.')}}</p>
