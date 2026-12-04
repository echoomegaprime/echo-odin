import {axes, corridorWidths, junction} from './geometry.js';
import {createApplicationViewer} from './vendor/gev/src/render/cesium/applicationViewer.js';

export async function makeRenderer(container, credits, onSelect, onFailure) {
  const C=globalThis.Cesium;
  const viewer=createApplicationViewer({container,creditContainer:credits,showRenderLoopErrors:false,msaa:2});
  const scene=viewer.scene;
  try {
    const texture=await C.SingleTileImageryProvider.fromUrl(new URL('./blue-marble.png',import.meta.url).href,{
      credit:new C.Credit('NASA Blue Marble · historical mosaic')
    });
    viewer.imageryLayers.addImageryProvider(texture);
    scene.globe.show=true;
    scene.globe.baseColor=C.Color.fromCssColorString('#203e4f');
    scene.globe.enableLighting=false;
    scene.screenSpaceCameraController.minimumZoomDistance=450_000;
    scene.requestRenderMode=true;
    scene.maximumRenderTimeChange=60;
    viewer.targetFrameRate=30;
    viewer.resolutionScale=Math.min(1.5,window.devicePixelRatio||1);
    const roughAltitude=window.innerWidth>720?15_500_000:22_000_000;
    viewer.camera.setView({destination:C.Cartesian3.fromDegrees(-134,22,roughAltitude)});
  } catch(e) { viewer.destroy();throw e; }

  const groups={events:new C.CustomDataSource('USGS earthquakes'),zones:new C.CustomDataSource('Odin watch zones'),axis:new C.CustomDataSource('Odin meridians'),thor:new C.CustomDataSource('Thor meridians and junction')};
  await Promise.all(Object.values(groups).map(g=>viewer.dataSources.add(g)));
  for(const axis of axes) for(const lon of axis.meridians) {
    const axisColor=C.Color.fromCssColorString(axis.color);
    for(const width of corridorWidths) {
      const alpha=width===10?.12:.29;
      groups[axis.id].entities.add({rectangle:{coordinates:C.Rectangle.fromDegrees(lon-width,-89.99,lon+width,89.99),material:axisColor.withAlpha(alpha),height:1000}});
    }
    for(const pos of [lon-10,lon,lon+10]) {
      const degrees=[];
      for(let lat=-89.9;lat<90;lat+=3)degrees.push(pos,lat,2000);
      groups[axis.id].entities.add({polyline:{positions:C.Cartesian3.fromDegreesArrayHeights(degrees),width:pos===lon?1.45:.7,material:axisColor.withAlpha(pos===lon?.82:.35)}});
    }
  }
  groups.thor.entities.add({
    id:junction.key, position:C.Cartesian3.fromDegrees(junction.lon,junction.lat,16000),
    point:{pixelSize:11,color:C.Color.fromCssColorString('#c995ff'),outlineColor:C.Color.BLACK,outlineWidth:2},
    label:{text:'Antarctic junction',font:'14px sans-serif',fillColor:C.Color.WHITE,outlineColor:C.Color.BLACK,outlineWidth:3,
      style:C.LabelStyle.FILL_AND_OUTLINE, horizontalOrigin:C.HorizontalOrigin.LEFT,pixelOffset:new C.Cartesian2(10,-9)}
  });
  const pin=document.createElement('canvas');pin.width=36;pin.height=36;
  const ctx=pin.getContext('2d');
  ctx.translate(18,18);ctx.rotate(Math.PI/4);ctx.fillStyle='#183a37';ctx.fillRect(-10,-10,20,20);ctx.strokeStyle='#91f6db';ctx.lineWidth=2;ctx.strokeRect(-10,-10,20,20);ctx.fillStyle='#91f6db';ctx.fillRect(-3,-3,6,6);
  const pinImage=pin.toDataURL();
  const eventColor=C.Color.fromCssColorString('#ffac65'),edge=C.Color.fromCssColorString('#473226');
  let entries=new Map();
  let lastEvents=null,lastZones=null;
  function rebuild(group,rows,isZone) {
    const dataSource=groups[group];
    dataSource.entities.removeAll();
    for(const item of rows) {
      const marker={id:item.key,position:C.Cartesian3.fromDegrees(item.lon,item.lat,14000)};
      if(isZone){
        const size=Number.isFinite(item.saturation)?18+9*Math.max(0,Math.min(1,item.saturation)):18;
        marker.billboard={image:pinImage,width:size,height:size};
      }
      else marker.point={pixelSize:Math.min(17,Math.max(6,2*item.mag)),color:eventColor,outlineColor:edge,outlineWidth:2};
      dataSource.entities.add(marker);
    }
  }
  viewer.screenSpaceEventHandler.setInputAction(e=>{
    const candidates=scene.drillPick(e.position,12);
    const hit=candidates.find(obj=>entries.has(obj.id?.id));
    if(hit)onSelect(entries.get(hit.id.id));
  },C.ScreenSpaceEventType.LEFT_CLICK);
  scene.renderError.addEventListener((_scene,err)=>{
    console.warn('odin_globe_render_error',{reason:err?.name||'render failure'});
    onFailure(); requestAnimationFrame(()=>{if(!viewer.isDestroyed())viewer.destroy();});
  });
  return {
    resize(){if(!viewer.isDestroyed()){viewer.resize();scene.requestRender();}},
    focus(item){viewer.camera.flyTo({destination:C.Cartesian3.fromDegrees(item.lon,item.lat,7_500_000),duration:window.matchMedia('(prefers-reduced-motion: reduce)').matches?0:.8});},
    draw(data){
      const eventKey=data.events.map(o=>[o.key,o.lon,o.lat,o.mag].join('/')).join('|');
      const zoneKey=data.zones.map(o=>[o.key,o.lon,o.lat,o.saturation].join('/')).join('|');
      if(eventKey!==lastEvents){rebuild('events',data.events,false);lastEvents=eventKey;}
      if(zoneKey!==lastZones){rebuild('zones',data.zones,true);lastZones=zoneKey;}
      groups.events.show=data.eventsVisible;groups.zones.show=data.zonesVisible;groups.axis.show=data.axisVisible;groups.thor.show=data.thorVisible;
      entries=new Map([...(data.eventsVisible?data.events:[]),...(data.zonesVisible?data.zones:[]),...(data.thorVisible?[junction]:[])].map(o=>[o.key,o]));
      scene.requestRender();
    }
  };
}
