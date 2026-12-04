// The research model defines Direct within 1.2 degrees and Grid within 10 degrees.
// https://github.com/echoomegaprime/echo-odin/commit/1ae01965cecffcf97da49605e507cf204b4e1f5b
export const axes = [
  { id: 'axis', name: 'Odin', meridians: [-120.5, 59.5], color: '#c1ef77' },
  { id: 'thor', name: 'Thor', meridians: [29.5, -150.5], color: '#c995ff' }
];
export const corridorWidths = [10, 1.2];
export const junction = { key: 'junction:antarctic', kind: 'junction', title: 'Odin–Thor Antarctic junction', lat: -78, lon: 110 };
