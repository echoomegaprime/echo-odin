function historyPlot(k){
 let f=__FLY__[k];if(!f)return
 let [craft,date,m,path]=f,sec=add('details',''),r=Math.min(...path.map(v=>Math.hypot(...v)))
 add('summary',craft+' · '+date,sec)
 add('p','Archived JPL flyby · nearest 2-minute sample '+Math.round(r).toLocaleString()+' km from center at '+String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')+' UTC.',sec)
 let c=add('canvas','',sec);c.width=520;c.height=300;c.style.cssText='display:block;position:static;width:100%;height:auto;background:#050f19'
 let g=c.getContext('2d');g.translate(260,150);g.scale(1,-1)
 let v=new V(...path.at(-1)).sub(new V(...path[0])).normalize(),normal=new V(...path[0]).cross(v).normalize(),up=v.clone().cross(normal)
 let scale=235/Math.max(...path.map(a=>Math.hypot(...a)))
 g.strokeStyle='#ffbf70';g.lineWidth=3;g.beginPath();g.arc(0,0,4,0,Math.PI*2);g.stroke()
 g.beginPath();g.strokeStyle='#7ce5e4'
 for(let a of path){let p=new V(...a);g.lineTo(scale*v.dot(p),scale*up.dot(p))}
 g.stroke();add('small','Encounter plane · gold marks the target center. Teal traces the spacecraft trajectory.',sec)
}
