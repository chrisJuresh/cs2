'use strict';
// The side sets the light: CT is a cool sunrise in the east of the map, T a warm sunset in its west. Each has a dark and a light look.
// sun: direction (0 south, 90 east, 180 north) and height in degrees. key: sunlight, fill: the sky above, glow: the bright horizon around the sun, far: the floor away from it.
// room is the light under a roof, where no sky reaches.
// top, air and airSun are the sky in first person: overhead, at the horizon, and toward the sun. ground is --bg in style.css.
const THEMES = {
  ct:{
    dark:{ground:'#14243a', line:'#eef4ff', shadow:'#040b18', shadowOpacity:.62, exposure:1.04, key:'#ffdac0', power:1.5, fill:'#6fa2e6', glow:'#e0a08c', far:'#4a82c8', pool:.17, deck:'#13263d', wall:'#3f556f', rim:'#dfe6ea', sun:[114, 37], room:'#a9a3a8', top:'#1c3a6b', air:'#7f9cc9', airSun:'#ffc2a6'},
    light:{ground:'#cbdaea', line:'#10223b', shadow:'#2e4a74', shadowOpacity:.42, exposure:1.06, key:'#ffecdc', power:1.4, fill:'#a9ccf8', glow:'#ffcdb8', far:'#a9c8ee', pool:.42, deck:'#31486a', wall:'#8ba4c0', rim:'#fbfdff', sun:[114, 40], room:'#d3cfd2', lamp:.45, top:'#6fa3df', air:'#cfe0f2', airSun:'#ffdcc8'}},
  t:{
    dark:{ground:'#2b1c1a', line:'#ffeedd', shadow:'#10060a', shadowOpacity:.62, exposure:1.14, key:'#ffb566', power:1.85, fill:'#ad9aa6', glow:'#f07a30', far:'#70404e', pool:.2, deck:'#2a1b1e', wall:'#5f4848', rim:'#dccfbc', sun:[-112, 34], room:'#b08470', top:'#3b2a55', air:'#b0607a', airSun:'#ff9a4a'},
    light:{ground:'#ecd2b6', line:'#2e160d', shadow:'#6a3040', shadowOpacity:.42, exposure:1.02, key:'#ffd28c', power:1.75, fill:'#d3c0c4', glow:'#ffa55e', far:'#dba6a4', pool:.45, deck:'#553a3a', wall:'#ac8c80', rim:'#fff3dc', sun:[-112, 37], room:'#dcb89c', lamp:.45, top:'#a58fc0', air:'#f2c0a0', airSun:'#ffc473'}}};
// The sun over each map. It goes the way the real one does, up on one side, highest at noon, down on the other: T plays late in the day, CT as long before noon.
// time: hour of the T sun, noon 12. turn: how far the sun's path is turned over the map, clockwise from above; at 0 the noon sun stands in the south of the map. noon: its height then. Chosen by eye for each map together with the angle it opens at (OWN in pipeline/scene/src/index.js).
// pipeline/maquette/light.py and bounce.py read this line too, as JSON. Run them again for a map whose sun moves by more than a few degrees.
const DAY = {"mirage":{"time":13.7, "turn":135, "noon":68}, "dust2":{"time":13.7, "turn":40, "noon":68}, "inferno":{"time":13.5, "turn":-66, "noon":67}, "nuke":{"time":13.5, "turn":-10, "noon":68}, "ancient":{"time":14.2, "turn":-135, "noon":66}, "anubis":{"time":13.3, "turn":-80, "noon":74}, "cache":{"time":13.6, "turn":12, "noon":60}, "overpass":{"time":13.5, "turn":58, "noon":62}, "train":{"time":14, "turn":-107, "noon":62}, "vertigo":{"time":14, "turn":-50, "noon":68}};
const {sunAt, sunlit, lookFor} = (() => {
  const RAD = Math.PI / 180, clamp = v => Math.min(1, Math.max(0, v));
  function sunAt({time, turn, top}) { const h = (time - 12) * 15 * RAD, t = top * RAD; return {az:-turn - Math.atan2(Math.sin(h), Math.cos(t) * Math.cos(h)) / RAD, el:Math.asin(Math.sin(t) * Math.cos(h)) / RAD}; } // az as in looks.js
  // Low sunlight comes through more air, which takes out blue first and then green (air mass after Kasten and Young). The looks are made for one height, so this is the difference from that one; and the eye gets used to most of the change in brightness.
  const mass = el => 1 / (Math.sin(el * RAD) + .50572 * (el + 6.07995) ** -1.6364), TAU = [.1, .17, .31];
  const lin = v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, hex = v => Math.round(255 * clamp(v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)).toString(16).padStart(2, '0');
  function sunlit(look, {az, el}) {
    const own = look.sun[1], more = mass(el) - mass(own), c = [1, 3, 5].map((i, k) => lin(parseInt(look.key.slice(i, i + 2), 16) / 255) * Math.exp(-TAU[k] * more)), most = Math.max(...c);
    return {...look, sun:[az, el], key:'#' + c.map(v => hex(v / most)).join(''), power:look.power * most * (Math.sin(own * RAD) / Math.sin(el * RAD)) ** .6};
  }
  const kept = {}; // the look of a side on a map, always the same object
  function lookFor(map, side, mode) { const {time, turn, noon} = DAY[map]; return kept[map + side + mode] ||= sunlit(THEMES[side][mode], sunAt({time:side === 't' ? time : 24 - time, turn, top:noon})); }
  return {sunAt, sunlit, lookFor};
})();
