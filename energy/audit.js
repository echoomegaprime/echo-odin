 if(d.scored){
 const sensitivity=d.hits+d.misses,alerts=d.hits+d.false
 line(res,'Miss rate · '+(sensitivity?(100*d.misses/sensitivity).toFixed(1)+'% of '+sensitivity+' positive zone-hours':'no positive outcomes yet'))
 line(res,'False alarm ratio · '+(alerts?(100*d.false/alerts).toFixed(1)+'% of '+alerts+' flagged zone-hours':'no flags yet'))
 }
 if(d.byZone){
 const details=document.createElement('details'),title=document.createElement('summary')
 title.textContent='Zone audit · signed outcomes'
 details.append(title);res.append(details)
 for(const z of d.byZone)line(details,z.name+' · '+z.n+' scored · '+z.hit+' hits · '+z.miss+' misses · '+z.false+' false alarms · '+z.quiet+' quiet')
 }
