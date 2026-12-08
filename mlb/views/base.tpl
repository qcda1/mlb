<!doctype html>
<html lang="{{lang}}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
% if get('refresh'):
<meta http-equiv="refresh" content="{{refresh}}">
% end
<title>{{title}} · MapleLeaf BMS</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="/static/style.css">
</head>
<body>
<header>
<div class="bar">
<div class="brand">
<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#5EC4D3" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="7" width="16" height="12" rx="2"></rect><path d="M21 11v4"></path><path d="M11 10l-2 3h4l-2 3"></path></svg>
MapleLeaf BMS
</div>
<nav aria-label="{{t('Main')}}">
<a href="/" class="{{'on' if active == 'overview' else ''}}">{{t('Overview')}}</a>
<a href="/pack/{{get('pack_n', 0)}}" class="{{'on' if active == 'pack' else ''}}">{{t('Pack detail')}}</a>
<a href="/parameters" class="{{'on' if active == 'parameters' else ''}}">{{t('Parameters')}}</a>
<a href="/history" class="{{'on' if active == 'history' else ''}}">{{t('History')}}</a>
% if desktop:
<a href="/settings" class="{{'on' if active == 'settings' else ''}}">{{t('Settings')}}</a>
% end
</nav>
<div class="conn">
<span><span class="dot {{'stale' if st['stale'] else ''}}"></span>{{st.get('device', '?')}} · {{t('read')}} {{local(st.get('heartbeat'))[11:]}}</span>
<a href="{{lang_url}}" lang="{{other_lang}}" aria-label="{{'Français' if other_lang == 'fr' else 'English'}}">{{other_lang.upper()}}</a>
% if desktop == 'browser':
<form method="post" action="/quit" class="noprint"><button type="submit" title="{{t('Stop mlb (reading stops too)')}}">{{t('Quit')}}</button></form>
% end
</div>
</div>
</header>
<main>
<div class="printonly small">MapleLeaf BMS · {{title}} · {{t('Printed')}} {{printed}}</div>
% if st['stale']:
<div class="banner bad" role="alert"><span><b>{{t('Data is not up to date.')}}</b> {{t('Last reading')}} {{local(st.get('heartbeat'))}}.
% if desktop:
<a href="/settings">{{t('Check the connection in Settings.')}}</a></span></div>
% else:
{{t('Check the collector:')}} <span class="num">systemctl status mlb-collector</span></span></div>
% end
% end
% if alerts:
<div class="banner bad alerts" role="alert">
<b>{{t('Active alarms')}} ({{len(alerts)}})</b>
<ul>
% for pk, kind, text in alerts:
<li><a href="/pack/{{pk}}">{{t('Pack')}} {{pk}}</a> · {{tr(text)}}</li>
% end
</ul>
</div>
% end
{{!base}}
</main>
% if desktop == 'browser':
<script>/* mlb bureau in a browser: tells mlb a page is open; mlb stops a few minutes after the last one is closed */
function mlbAlive(){fetch('/_alive',{method:'POST'}).catch(function(){})}mlbAlive();setInterval(mlbAlive,20000);</script>
% end
</body>
</html>
