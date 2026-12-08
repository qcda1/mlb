% rebase('base.tpl', title=t('Settings'), refresh=(5 if state['phase'] == 'searching' else None))
<div class="row">
<h1>{{t('Settings')}}</h1>
<span class="chip info">{{t('Read-only')}}</span>
</div>
% if saved:
<div class="banner ok" role="status"><span>{{t('Saved.')}}</span></div>
% end
<div class="grid g-params">
<section class="card">
<h2>{{t('Connection')}}</h2>
% if state['phase'] == 'no_access':
<div class="banner bad" role="alert" style="margin-top:10px"><span>
<b>{{t('This account cannot open the serial port {p}.', p=', '.join(d for d, _ in state['blocked']))}}</b>
% if relogin:
{{t('The account is already in the {g} group: log out and log in again (or restart the computer).', g=state['blocked'][0][1])}}
% else:
{{t('On Linux the account must be in the {g} group. Give access with the button below (the system asks for your password), then log out and log in again.', g=state['blocked'][0][1])}}
<br><span class="small">{{t('Or in a terminal:')}} <span class="num">sudo usermod -aG {{state['blocked'][0][1]}} $USER</span></span>
% end
</span></div>
% if not relogin:
<form method="post" action="/settings/access" style="margin-top:10px"><button type="submit" class="btn primary">{{t('Give access to the serial port')}}</button></form>
% end
% end
% if access:
<div class="banner {{'ok' if access[0] else 'bad'}}" role="status" style="margin-top:10px"><span>
% if access[0]:
<b>{{t('Access given.')}}</b> {{t('Log out and log in again (or restart the computer) for it to take effect.')}}
% else:
<b>{{t('Access not given:')}}</b> <span class="num">{{access[1]}}</span>
% end
</span></div>
% end
% if state['phase'] == 'no_access':
% pass
% elif state['phase'] == 'searching':
<div class="banner warn" role="status" style="margin-top:10px"><span>{{t('Searching for the battery bank…')}}</span></div>
% elif state['phase'] == 'not_found':
<div class="banner bad" role="alert" style="margin-top:10px"><span>
% if state['tried']:
<b>{{t('No battery bank found.')}}</b> {{t('Ports tried: {p}. New try every {s} s.', p=', '.join(state['tried']), s=retry_s)}}
% else:
<b>{{t('No serial port on this computer. Plug in the USB-RS485 adapter.')}}</b>
% end
<br>{{t('Check that the adapter is plugged in, that its driver is installed and that the cable goes to the Link IN of the master pack (address 0).')}}
</span></div>
% else:
<div class="banner {{'bad' if st['stale'] else 'ok'}}" role="status" style="margin-top:10px"><span>
<b>{{t('Reading on {d}', d=state['device'])}}</b>
% if st.get('device') == state['device'] and st.get('packs_answering') is not None:
 · {{t('packs answering: {p}', p=', '.join(str(x) for x in st['packs_answering']) or '—')}}
% end
</span></div>
% end
<form method="post" action="/settings" style="margin-top:14px">
<label class="k-label" for="device">{{t('Serial port')}}</label><br>
<select id="device" name="device" class="btn" style="margin-top:6px;min-width:280px">
<option value="auto" {{'selected' if settings['device'] == 'auto' else ''}}>{{t('Automatic (recommended)')}}</option>
% known = [d for d, _ in ports]
% for d, desc in ports:
<option value="{{d}}" {{'selected' if settings['device'] == d else ''}}>{{d}} · {{desc}}</option>
% end
% if settings['device'] != 'auto' and settings['device'] not in known:
<option value="{{settings['device']}}" selected>{{settings['device']}} · {{t('Port not found')}}</option>
% end
</select>
<p class="small">{{t('Automatic: every port is tried with a reading of pack 0 (42H).')}}</p>
<h2 style="margin-top:18px">{{t('Data')}}</h2>
<p><label for="retention_days">{{t('Keep readings for')}}</label>
<input id="retention_days" name="retention_days" type="number" min="1" max="3650" value="{{settings['retention_days']}}" class="btn" style="width:110px"> {{t('days')}}</p>
<p><label for="interval">{{t('Reading period')}}</label>
<input id="interval" name="interval" type="number" min="10" max="3600" value="{{settings['interval']}}" class="btn" style="width:110px"> {{t('seconds')}}</p>
<div class="row"><button type="submit" class="btn primary">{{t('Save')}}</button></div>
</form>
<form method="post" action="/settings/search" style="margin-top:10px">
<button type="submit" class="btn">{{t('Search again')}}</button>
</form>
</section>
<section class="card">
<h2>{{t('About')}}</h2>
<dl class="kv">
<dt>{{t('Version')}}</dt><dd class="num">mlb {{version}}</dd>
<dt>{{t('Data folder')}}</dt><dd class="num" style="word-break:break-all">{{folder}}</dd>
<dt>{{t('Log')}}</dt><dd><span class="num" style="word-break:break-all">{{log_path}}</span> · <a href="/settings/log" target="_blank">{{t('Show the log')}}</a></dd>
</dl>
<p class="small">{{t('Pack labels: put a packs.json file in this folder.')}}</p>
<p class="small">{{t('mlb only reads the batteries: it never writes to the BMS.')}}</p>
% if browser_mode:
<p class="small">{{t('mlb stops by itself {m} minutes after the last page is closed, or with Quit.', m=idle_min)}}</p>
<form method="post" action="/quit" style="margin-top:14px"><button type="submit" class="btn">{{t('Quit mlb')}}</button></form>
% end
</section>
</div>
