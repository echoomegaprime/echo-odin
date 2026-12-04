// HUD styles, injected once per page so the widget only needs the script.
export const CSS = `
.og-root{position:relative;width:100%;height:100%;overflow:hidden;background:#010309;color:#d7e3ee;
  font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased;user-select:none;-webkit-user-select:none;touch-action:none}
.og-root *{box-sizing:border-box}
.og-root button{font:inherit;color:inherit;cursor:pointer}
.og-canvas{position:absolute;inset:0;width:100%;height:100%;display:block;outline:none}
.og-labels{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.og-mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums}
.og-panel{background:linear-gradient(160deg,rgba(14,26,44,.62),rgba(5,10,20,.55));border:1px solid rgba(87,215,255,.16);
  border-radius:12px;backdrop-filter:blur(12px) saturate(1.2);-webkit-backdrop-filter:blur(12px) saturate(1.2);
  box-shadow:0 10px 40px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.04)}
.og-root h3{margin:0 0 8px;font:600 10.5px/1.2 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.24em;color:#ffb454;text-transform:uppercase}
.og-title{position:absolute;left:22px;top:18px;pointer-events:none;z-index:4;text-shadow:0 2px 18px rgba(0,0,0,.8)}
.og-brand{font:700 26px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.26em;color:#fff}
.og-brand .og-t{color:#ffb454}
.og-sub{margin-top:6px;font:600 10.5px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.3em;color:#57d7ff}
.og-live{margin-top:8px;font:11.5px/1.2 ui-monospace,Menlo,Consolas,monospace;color:#9fb3c8;display:flex;align-items:center;gap:7px}
.og-dot{width:8px;height:8px;border-radius:50%;background:#5fd68a;box-shadow:0 0 0 0 rgba(95,214,138,.7);animation:og-ping 2s infinite}
.og-live.stale .og-dot{background:#ffb454;animation:none}
.og-live.down .og-dot{background:#ff7a6b;animation:none}
@keyframes og-ping{0%{box-shadow:0 0 0 0 rgba(95,214,138,.65)}70%{box-shadow:0 0 0 9px rgba(95,214,138,0)}100%{box-shadow:0 0 0 0 rgba(95,214,138,0)}}
.og-sun{position:absolute;left:22px;top:104px;width:330px;padding:12px 14px;z-index:4;display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px 12px}
.og-stat b{display:block;font:600 19px/1.1 ui-monospace,Menlo,Consolas,monospace;color:#fff;font-variant-numeric:tabular-nums}
.og-stat b small{font-size:11px;color:#8ea2b8;font-weight:500;margin-left:2px}
.og-stat span{display:block;margin-top:3px;font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:#7d8fa3}
.og-meter{grid-column:1/-1}
.og-meter .og-mlabel{display:flex;justify-content:space-between;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:#7d8fa3;margin-bottom:5px}
.og-meter .og-mlabel em{font-style:normal;color:#c6d6e6;letter-spacing:.04em;text-transform:none;font-family:ui-monospace,Menlo,Consolas,monospace}
.og-bar{position:relative;height:6px;border-radius:4px;background:rgba(255,255,255,.08);overflow:visible}
.og-bar i{position:absolute;left:0;top:0;bottom:0;border-radius:4px}
.og-bar u{position:absolute;top:-4px;bottom:-4px;width:2px;background:#ffb454;border-radius:1px;box-shadow:0 0 8px #ffb454}
.og-split{display:flex;height:6px;border-radius:4px;overflow:hidden}
.og-split i:first-child{background:linear-gradient(90deg,#3b7dff,#b79aff)}
.og-split i:last-child{background:linear-gradient(90deg,#ffb454,#ff7a6b)}
.og-rail{position:absolute;right:18px;top:18px;bottom:18px;width:336px;z-index:4;display:flex;flex-direction:column;gap:12px;pointer-events:none}
.og-rail>.og-panel{pointer-events:auto;padding:13px 14px}
.og-quakes{flex:1;min-height:0;display:flex;flex-direction:column}
.og-qlist{overflow:auto;min-height:0;flex:1;margin:0 -6px;padding:0 6px;scrollbar-width:thin;scrollbar-color:rgba(87,215,255,.3) transparent}
.og-zrow,.og-qrow{display:block;width:100%;text-align:left;background:transparent;border:0;border-radius:8px;padding:7px 8px;margin:0 -8px;width:calc(100% + 16px)}
.og-zrow:hover,.og-qrow:hover,.og-zrow.sel,.og-qrow.sel{background:rgba(87,215,255,.08)}
.og-zhead{display:flex;align-items:baseline;justify-content:space-between;gap:8px}
.og-zname{font-weight:600;color:#eef5fb;font-size:13.5px}
.og-zval{font:600 13px ui-monospace,Menlo,Consolas,monospace;color:#fff}
.og-zmeta{display:flex;justify-content:space-between;margin-top:5px;font-size:10.5px;color:#7d8fa3}
.og-zrow .og-bar{margin-top:6px;height:5px}
.og-chip{display:inline-block;padding:1px 7px;border-radius:20px;font:10px/1.5 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.06em;border:1px solid rgba(255,255,255,.16);color:#9fb3c8}
.og-chip.charge{color:#57d7ff;border-color:rgba(87,215,255,.6)}
.og-chip.hot{color:#ff7a6b;border-color:#ff7a6b;animation:og-blink 1.2s infinite}
@keyframes og-blink{50%{opacity:.45}}
.og-score-big{font:700 34px/1 ui-monospace,Menlo,Consolas,monospace;color:#fff}
.og-score-big small{font-size:14px;color:#8ea2b8;font-weight:500}
.og-fine{margin:6px 0 0;font-size:11px;color:#7d8fa3;line-height:1.4}
.og-seg{display:flex;gap:4px;margin:2px 0 8px}
.og-seg button{flex:1;padding:5px 6px;border-radius:7px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.03);font-size:11px;color:#9fb3c8}
.og-seg button.on{border-color:rgba(255,180,84,.7);color:#ffb454;background:rgba(255,180,84,.08)}
.og-qrow{display:grid;grid-template-columns:46px 1fr;gap:8px;align-items:center}
.og-mag{font:700 12px ui-monospace,Menlo,Consolas,monospace;text-align:center;border-radius:6px;padding:3px 0;color:#120a04}
.og-qtext{font-size:12.5px;color:#dfe9f2;line-height:1.25;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.og-qtext small{display:block;color:#7d8fa3;font-size:10.5px;margin-top:2px}
.og-layers{position:absolute;left:22px;bottom:46px;z-index:4;padding:8px;display:flex;flex-wrap:wrap;gap:6px;max-width:470px}
.og-layers button{display:flex;align-items:center;gap:6px;padding:5px 9px;border-radius:20px;border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.03);font-size:11.5px;color:#7d8fa3}
.og-layers button i{width:9px;height:9px;border-radius:50%;opacity:.35}
.og-layers button.on{color:#e3edf6;border-color:rgba(255,255,255,.22);background:rgba(255,255,255,.06)}
.og-layers button.on i{opacity:1;box-shadow:0 0 8px currentColor}
.og-controls{position:absolute;left:50%;bottom:44px;transform:translateX(-50%);z-index:5;display:flex;gap:6px;padding:6px}
.og-controls button,.og-btn{padding:7px 11px;border-radius:9px;border:1px solid rgba(87,215,255,.22);background:rgba(8,16,30,.7);font-size:12px;color:#cfe3f3;white-space:nowrap;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.og-controls button:hover,.og-btn:hover{border-color:#57d7ff;color:#fff}
.og-controls button.on{border-color:#ffb454;color:#ffb454}
.og-root button:focus-visible{outline:2px solid #ffb454;outline-offset:2px}
.og-card{position:absolute;z-index:6;left:22px;bottom:136px;width:330px;padding:14px 16px 14px;pointer-events:auto}
.og-card[hidden]{display:none}
.og-card .og-kind{font:600 10px ui-monospace,Menlo,Consolas,monospace;letter-spacing:.22em;color:#57d7ff;text-transform:uppercase}
.og-card h4{margin:5px 0 8px;font-size:18px;line-height:1.2;color:#fff;padding-right:26px}
.og-card dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:0;font-size:12.5px}
.og-card dt{color:#7d8fa3}
.og-card dd{margin:0;color:#e3edf6;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12px}
.og-card a{color:#57d7ff;text-decoration:none;font-size:12.5px;display:inline-block;margin-top:9px}
.og-card .og-x{position:absolute;right:8px;top:8px;width:28px;height:28px;border-radius:8px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.04)}
.og-foot{position:absolute;left:0;right:0;bottom:0;z-index:4;padding:9px 22px;font-size:11px;color:#6f8297;display:flex;gap:14px;justify-content:space-between;
  background:linear-gradient(0deg,rgba(1,3,9,.85),rgba(1,3,9,0));pointer-events:none}
.og-foot a{color:#8fb7cf;pointer-events:auto;text-decoration:none}
.og-disc{display:none;margin-top:6px;font:10px/1.3 system-ui,sans-serif;color:#8ea2b8;max-width:260px;letter-spacing:0}
.og-hint{position:absolute;left:50%;top:18px;transform:translateX(-50%);z-index:4;font-size:11.5px;color:#7d8fa3;pointer-events:none;letter-spacing:.04em}
.og-replay{position:absolute;left:50%;top:52px;transform:translateX(-50%);z-index:6;padding:8px 14px;font:600 12px ui-monospace,Menlo,Consolas,monospace;color:#ffb454;letter-spacing:.08em}
.og-replay[hidden]{display:none}
.og-loading{position:absolute;inset:0;z-index:20;display:grid;place-items:center;background:radial-gradient(circle at 50% 50%,#06142a 0,#010309 60%);transition:opacity .9s ease}
.og-loading.done{opacity:0;pointer-events:none}
.og-loader{display:grid;justify-items:center;gap:16px}
.og-ring{width:64px;height:64px;border-radius:50%;border:2px solid rgba(87,215,255,.15);border-top-color:#57d7ff;animation:og-spin 1.1s linear infinite;box-shadow:0 0 30px rgba(87,215,255,.25)}
@keyframes og-spin{to{transform:rotate(360deg)}}
.og-loader span{font:600 11px ui-monospace,Menlo,Consolas,monospace;letter-spacing:.38em;color:#57d7ff}
.og-fail{position:absolute;inset:0;z-index:21;display:grid;place-items:center;padding:24px;text-align:center;background:#02060d;color:#c2d2e0}
.og-fail img{max-width:min(720px,92%);border-radius:10px;border:1px solid #1c2f45;margin-top:14px}
.og-label{position:absolute;left:0;top:0;transform:translate(-50%,-50%);white-space:nowrap;pointer-events:none;transition:opacity .25s;will-change:transform}
.og-label .og-lt{font:600 11px ui-monospace,Menlo,Consolas,monospace;letter-spacing:.08em;color:#fff;text-shadow:0 1px 3px #000,0 0 10px rgba(0,0,0,.9)}
.og-label .og-ls{display:block;font:10px ui-monospace,Menlo,Consolas,monospace;color:#9fb3c8;text-shadow:0 1px 3px #000}
.og-label.zone .og-lt{color:var(--c,#fff)}
.og-label.axis .og-lt{font-size:10px;letter-spacing:.22em}
.og-label.junction .og-lt{color:#e5d8ff}
.og-label.sun .og-lt{color:#ffe08a;font-size:10px;letter-spacing:.16em}
.og-gate{position:absolute;left:50%;bottom:58px;transform:translateX(-50%);z-index:7}
.og-gate[hidden]{display:none}
.og-gate button{padding:10px 18px;border-radius:24px;border:1px solid rgba(87,215,255,.5);background:rgba(4,12,24,.72);color:#e9f6ff;font-size:13px;letter-spacing:.04em;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:0 0 24px rgba(87,215,255,.25)}
.og-handle{display:none}
.og-root.og-wide .og-rail{display:none}
/* Embed (site hero) and widget (inside a chat) modes */
.og-mode-embed .og-rail,.og-mode-widget .og-rail,.og-mode-embed .og-layers,.og-mode-embed .og-hint,.og-mode-widget .og-hint{display:none}
.og-mode-embed .og-sun,.og-mode-widget .og-sun{top:auto;bottom:42px;left:18px;width:auto;grid-template-columns:repeat(6,auto);gap:4px 18px;padding:10px 14px}
.og-mode-embed .og-meter,.og-mode-widget .og-meter{display:none}
.og-mode-embed .og-title,.og-mode-widget .og-title{left:18px;top:14px}
.og-mode-embed .og-controls,.og-mode-widget .og-controls{left:auto;right:14px;transform:none;bottom:44px}
.og-mode-embed .og-card,.og-mode-widget .og-card{left:auto;right:14px;bottom:96px}
.og-mode-widget .og-layers{display:none}
.og-mode-widget .og-controls{top:12px;bottom:auto}
.og-zstrip{display:none}
.og-mode-embed .og-zstrip,.og-mode-widget .og-zstrip{display:flex;position:absolute;right:14px;top:14px;z-index:4;gap:6px;flex-wrap:wrap;justify-content:flex-end;max-width:min(560px,60%)}
.og-mode-widget .og-zstrip{top:auto;bottom:96px;left:18px;right:auto;justify-content:flex-start}
.og-zstrip button{display:flex;gap:7px;align-items:center;white-space:nowrap;flex:none;padding:5px 10px;border-radius:20px;border:1px solid rgba(255,255,255,.14);background:rgba(4,10,20,.62);font-size:11.5px;color:#dfe9f2;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.og-zstrip b{font:600 11px ui-monospace,Menlo,Consolas,monospace}
.og-zstrip i{width:8px;height:8px;border-radius:50%}
@media (max-width:1100px){
  .og-rail{width:290px}
  .og-sun{width:300px}
  .og-controls{bottom:40px}
  .og-layers{max-width:360px}
}
@media (max-width:760px),(max-height:520px) and (max-width:1000px){
  .og-mode-full .og-title{left:14px;top:12px}
  .og-brand{font-size:20px}
  .og-sub{font-size:9px;letter-spacing:.24em}
  .og-mode-full .og-sun{left:10px;right:10px;top:84px;width:auto;display:flex;overflow-x:auto;gap:16px;padding:9px 12px;scrollbar-width:none}
  .og-mode-full .og-sun::-webkit-scrollbar{display:none}
  .og-mode-full .og-meter{display:none}
  .og-stat b{font-size:16px}
  .og-mode-full .og-rail{position:absolute;left:0;right:0;top:auto;bottom:0;width:auto;max-height:46%;padding:0 10px 30px;gap:8px;overflow:auto;transform:translateY(calc(100% - 108px));transition:transform .35s ease;pointer-events:auto;
    background:linear-gradient(0deg,rgba(1,3,9,.96) 70%,rgba(1,3,9,0))}
  .og-mode-full .og-rail.open{transform:none}
  .og-mode-full .og-handle{display:block;position:sticky;top:0;z-index:2;width:100%;padding:10px 0 6px;background:transparent;border:0;color:#9fb3c8;font:600 11px ui-monospace,Menlo,Consolas,monospace;letter-spacing:.12em}
  .og-handle::before{content:"";display:block;width:44px;height:4px;border-radius:3px;background:rgba(255,255,255,.25);margin:0 auto 7px}
  .og-mode-full .og-quakes{flex:none}
  .og-mode-full .og-qlist{max-height:240px}
  .og-mode-full .og-layers{position:static;max-width:none;order:9}
  .og-mode-full .og-controls{left:10px;right:10px;transform:none;bottom:116px;overflow-x:auto;scrollbar-width:none}
  .og-mode-full .og-card{left:10px;right:10px;width:auto;bottom:160px}
  .og-mode-full .og-foot{display:none}
  .og-mode-full .og-disc{display:block}
  .og-foot{font-size:9.5px;padding:6px 12px;bottom:0}
  .og-foot span:last-child{display:none}
  .og-stat span{white-space:nowrap}
  .og-label .og-lt{font-size:9.5px}
  .og-label.axis .og-ls,.og-label.zone .og-ls{display:none}
  .og-hint{display:none}
  .og-mode-embed .og-sun,.og-mode-widget .og-sun{left:10px;right:10px;bottom:40px;display:flex;overflow-x:auto;gap:14px;scrollbar-width:none}
  .og-mode-embed .og-zstrip{top:auto;bottom:96px;left:10px;right:10px;max-width:none;justify-content:flex-start;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
  .og-mode-embed .og-controls,.og-mode-widget .og-controls{top:12px;bottom:auto;right:10px}
  .og-mode-embed .og-card,.og-mode-widget .og-card{left:10px;right:10px;width:auto;bottom:140px}
  .og-mode-embed .og-gate{bottom:146px}
}
@media (max-width:560px){
  .og-mode-embed .og-long,.og-mode-widget .og-long{display:none}
  .og-mode-embed .og-sub,.og-mode-widget .og-sub{display:none}
  .og-mode-embed .og-brand,.og-mode-widget .og-brand{font-size:18px}
  .og-mode-embed .og-controls [data-a="spin"],.og-mode-widget .og-controls [data-a="spin"],
  .og-mode-widget .og-controls [data-a="odin"],.og-mode-widget .og-controls [data-a="thor"]{display:none}
  .og-mode-widget .og-zstrip{bottom:92px;left:10px;right:10px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
  .og-mode-widget .og-sun{left:10px;right:10px;bottom:40px;display:flex;overflow-x:auto;gap:14px;scrollbar-width:none}
}
`;
