(()=>{
const catalog=__MOONS__,images=__IMAGES__,au=149597870.7
const panels=['Earth','Mars','Jupiter','Saturn','Uranus','Neptune','Pluto','Dwarf planets','Interstellar','Asteroid belt','Kuiper belt & beyond','Spacecraft']
const db={},vec={},cache={},stars={},elA=id=>document.getElementById(id),ui={}
for(let n of document.querySelectorAll('#atlas [id],#atlas'))ui[n.id.replace(/A$/,'')]=n
const {atlas,sky,portrait,system,items,detail,props,notes}=ui,ctx=sky.getContext('2d')
let group='Jupiter',chosen='',yaw=0,pitch=.32,zoomA=1,mode='system',hits=[],drag=null,dx=0,dy=0,serial=0,viewRadius=1
const rows=g=>Object.keys(db).filter(k=>db[k].group===g)
for(let [k,r] of Object.entries(catalog))db[k]={name:r[1],group:r[0],r}
for(let [k,name] of Object.entries({'999':'Pluto',d1:'Ceres',d136108:'Haumea',d136199:'Eris',d136472:'Makemake',d1i:'1I/ʻOumuamua',d2i:'2I/Borisov',d3i:'3I/ATLAS',d2:'Pallas',d4:'Vesta',d10:'Hygiea',d50000:'Quaoar',d90377:'Sedna',d90482:'Orcus',d486958:'Arrokoth',d20000:'Varuna'}))db[k]={name,group:k.endsWith('i')?panels[8]:['d2','d4','d10'].includes(k)?panels[9]:['d50000','d90377','d90482','d486958','d20000'].includes(k)?panels[10]:panels[7]}
for(let g of panels)system.add(new Option(g+(rows(g)[0]&&catalog[rows(g)[0]]?' · '+rows(g).length+' moons':''),g))
async function pull(file){
 try{let r=await fetch('/globe/data/'+file+'.json',{cache:'no-store',signal:AbortSignal.timeout(14000)});if(r.ok)return await r.json()}catch{}
}
async function load(g){
 let name=panels.indexOf(g)<7?g:'Sun'
 let d=await pull('system-'+name)
 if(d)Object.assign(vec,d)
 if(g===panels[9]||g===panels[10]){
 let b=await pull('belts')
 if(b)for(let [i,row] of b.data[g===panels[9]?'MBA':'TNO'].entries()){
 let n=row[0].trim()
 if(Object.values(db).some(t=>!t.belt&&n.split(' ').includes(t.name)))continue
 db[g+i]={name:n,group:g,belt:row,at:b.at}
 }}
 if(g==='Spacecraft')for(let f of fleet)if(typeof f.id==='number')db['s'+f.id]={name:f.name,group:g,ship:f}
}
function sample(k,t=Date.now()/1000){
 let entry=db[k]
 if(entry?.ship){
 let a=entry.ship.rows,ix=(t/86400+2440587.5-a[0][0])/(a[1][0]-a[0][0]),j=Math.floor(ix)
 if(j<0||j>=a.length-1)return
 return [1,2,3].map(i=>au*(a[j][i]+(ix-j)*(a[j+1][i]-a[j][i])))
 }
 if(entry?.belt){
 let [,a,e,i,period,,,epoch,m,node,w]=entry.belt.map(Number),rad=Math.PI/180
 let M=(m+360*(t/86400+2440587.5-epoch)/period)*rad,E=M
 for(let j=0;j<12;j++)E-=(E-e*Math.sin(E)-M)/(1-e*Math.cos(E))
 let x=a*(Math.cos(E)-e),y=a*Math.sqrt(1-e*e)*Math.sin(E),X=x*Math.cos(w*rad)-y*Math.sin(w*rad),Y=x*Math.sin(w*rad)+y*Math.cos(w*rad)
 return [X*Math.cos(node*rad)-Y*Math.cos(i*rad)*Math.sin(node*rad),X*Math.sin(node*rad)+Y*Math.cos(i*rad)*Math.cos(node*rad),Y*Math.sin(i*rad)].map(z=>z*au)
 }
 let d=vec[k];if(!d)return
 let h=d.step,s=(t-d.start)/h,j=Math.floor(s),u=s-j,a=d.rows[j],b=d.rows[j+1]
 if(!a||!b)return
 return [0,1,2].map(i=>a[i]+(b[i]-a[i])*u*u*(3-2*u)+h*u*(1-u)*((1-u)*a[i+3]-u*b[i+3]))
}
function add(tag,text,parent=notes){let e=document.createElement(tag);e.textContent=text;parent.append(e);return e}
function link(text,url){let e=add('a',text,add('p',''));e.href=url;e.target='_blank';e.rel='noopener'}
function prop(n,v){if(v&&v!=='-'&&!v.startsWith('n/a')){add('dt',n,props);add('dd',v,props)}}
function list(){
 let q=ui.find.value.toLowerCase().trim(),keys=q?Object.keys(db).filter(k=>(db[k].name+' '+db[k].group+' '+k).toLowerCase().includes(q)):rows(group)
 items.replaceChildren();ui.count.textContent=keys.length+' objects · '+(q?'search results':group)
 keys.sort((a,b)=>Number(catalog[a]?.[6]||0)-Number(catalog[b]?.[6]||0))
 for(let k of keys){let b=add('button',db[k].name,items);b.dataset.key=k;b.classList.toggle('active',k===chosen);b.onclick=()=>db[k].group===group?select(k):open(db[k].group,k)}
}
function reset(m){mode=m;zoomA=1;dx=dy=0;portrait.hidden=m!=='photo';ui.pic.classList.toggle('active',m==='photo');ui.track.classList.toggle('active',m==='track');paint()}
function select(k,initial=false){
 chosen=k;let token=++serial
 if(!initial){atlas.classList.remove('noInfo');if(innerWidth<=950)atlas.classList.add('noList')}
 for(let b of items.children)b.classList.toggle('active',b.dataset.key===k)
 let obj=db[k],r=obj?.r,img=images[k]
 props.replaceChildren();notes.replaceChildren();ui.raw.textContent='';ui.record.hidden=true;ui.record.open=false;detail.scrollTop=0
 ui.name.textContent=obj?.name||group;ui.category.textContent=group.toUpperCase()+(r?' · JPL '+k:'')
 ui.pic.hidden=!img?.[1];ui.track.disabled=!k
 if(img?.[1]){portrait.alt=obj.name+' · NASA reference image';portrait.src='/globe/solar-atlas/'+k+'.jpg';link('NASA source image ↗',img[1])}
 if(img)link('NASA · '+obj.name+' ↗',img[0])
 if(r){
 let p=r[18]
 if(p){
 for(let [i,n,u] of [[0,'GM',' km³/s²'],[3,'Mean radius',' km'],[6,'Density',' g/cm³']])prop(n,p[i]+(p[i+1]!=='n/a'?' ± '+p[i+1]:'')+u)
 }else add('small','No physical table entry. See Horizons below for any additional data.')
 ;['Ephemeris','Reference frame','Epoch · TDB','Semimajor axis · km','Eccentricity','Periapsis · °','Mean anomaly · °','Inclination · °','Ascending node · °','Period · days','Apsidal period · y','Nodal period · y','Pole RA · °','Pole Dec · °','Tilt · °'].forEach((n,i)=>prop(n,r[i+3]))
 if(!img?.[1])add('small','No verified close-up loaded. Track centers the orbital position when available.')
 if(['501','502','503'].includes(k))add('p','Laplace resonance · Io, Europa and Ganymede complete approximately 4, 2 and 1 orbits in the same interval.')
 let neighbors=rows(group).filter(x=>x!==k).map(x=>[x,Math.max(+r[12],+catalog[x][12])/Math.min(+r[12],+catalog[x][12])]).filter(x=>Number.isFinite(x[1])).sort((a,b)=>a[1]-b[1])
 if(neighbors.length)add('small','Nearest orbital period · '+db[neighbors[0][0]].name+' · ratio '+neighbors[0][1].toFixed(5)+' (proximity alone does not establish resonance).')
 }
 if(obj?.belt){let b=obj.belt;['a · AU','Eccentricity','Inclination · °','Period · days','Diameter · km','Absolute magnitude','Epoch · JD TDB','Mean anomaly · °','Node · °','Periapsis · °'].forEach((n,i)=>prop(n,b[i+1]));add('small','Approximate two-body calculation · JPL SBDB retrieved '+iso(obj.at*1000)+' UTC');link('JPL small-body database ↗','https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html')}
 if(k&&!obj.belt&&!obj.ship)pull('orbit-'+k).then(d=>{if(token!==serial||!d)return;vec[k]=d;ui.raw.textContent=d.facts;ui.record.hidden=!d.facts;paint()})
 if(k==='999'){add('button','Explore Pluto’s five moons').onclick=()=>open('Pluto')}
 let mission={Jupiter:['Galileo','galileo'],Saturn:['Cassini','cassini'],Neptune:['Voyager 2','voyager/voyager-2'],Uranus:['Voyager 2','voyager/voyager-2'],Pluto:['New Horizons','new-horizons'],Mars:['Mars Reconnaissance Orbiter','mars-reconnaissance-orbiter'],Earth:['Lunar Reconnaissance Orbiter','lro']}[group]
 if(mission)link(mission[0]+' · mission history ↗','https://science.nasa.gov/mission/'+mission[1]+'/')
 add('small','Drag to rotate the orbital view. Scroll to zoom. Select a point or use Objects. Marker sizes are symbolic.')
 reset(initial||!k?'system':img?.[1]?'photo':'track')
}
