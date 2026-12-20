const other={
 'Eris':['d136199',['Dysnomia','Nearly circular orbit. NASA reports an orbital period of about 16 days.']],
 'Haumea':['d136108',['Namaka','Inner moon, discovered in 2005.'],['Hiʻiaka','Outer moon, discovered in 2005.']],
 'Makemake':['d136472',['MK 2','Provisional S/2015 (136472) 1. Estimated radius about 80 km. Observed separation about 13,000 miles.']]
}
for(let [planet,entries] of Object.entries(other)){
 panels.push(planet)
 for(let [name,note] of entries.slice(1)){
 db[name]={name,group:planet,note}
 images[name]=[images[entries[0]][0],planet==='Haumea'?'':images[entries[0]][1]]
 }}
