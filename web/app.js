const destination = new URL('https://acexon1212.github.io/SILENT-CORE/');
destination.searchParams.set('module', 'patterns');

const notice = document.createElement('main');
notice.style.cssText = 'min-height:100vh;display:grid;place-content:center;gap:12px;padding:28px;background:#07101a;color:#e8f0f8;font:15px system-ui,sans-serif;text-align:center';
notice.innerHTML = '<p style="letter-spacing:.16em;color:#88b5d3;font-size:11px;font-weight:700">SILENT PATTERN INTELLIGENCE</p><h1 style="margin:0;font-size:28px">Now integrated into SILENT CORE</h1><p style="max-width:480px;color:#9db0c3;line-height:1.6">Your market terminal, account, watchlist, candle archive, pattern analysis and signal journal now live in one workspace.</p><a id="core-link" style="justify-self:center;padding:12px 18px;border:1px solid #547c9a;border-radius:9px;color:#eaf5ff;text-decoration:none" href="' + destination.href + '">OPEN SILENT CORE</a>';

document.body.replaceChildren(notice);
window.location.replace(destination.href);
