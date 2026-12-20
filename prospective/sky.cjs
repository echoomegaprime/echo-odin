const A=require('./astro.cjs'),date=new Date(+process.argv[2]*1000)
console.log(JSON.stringify(JSON.parse(process.argv[3]).map(([name,lat,lon])=>{
 let observer=new A.Observer(lat,lon,0)
 function alt(body){let q=A.Equator(body,date,observer,true,true);return A.Horizon(date,observer,q.ra,q.dec).altitude}
 let moon=alt('Moon'),sun=alt('Sun'),km=A.GeoMoon(date).Length()*149597870.7
 return {sun,moon,km,tide:(3*Math.sin(moon*Math.PI/180)**2-1)/2*(384400/km)**3}
})))
