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
