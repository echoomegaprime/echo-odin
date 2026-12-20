const fs = require('fs')
const read = path=>fs.readFileSync('node_modules/leaflet/'+path,'utf8').replace(/\r/g,'')
const css = read('dist/leaflet.css').replace(/\/\*[\s\S]*?\*\//g,'').replace(/[^\n]+url\([^\n]+/g,'').replace(/\s+/g,' ')
fs.writeFileSync('style.js','/*! '+read('LICENSE')+' */\nexport default '+ JSON.stringify(css)+'\n')
