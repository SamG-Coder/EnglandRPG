"use strict";

// Index positions are original reading points in the modern crop. No parcel outlines.
const sites = [
  { x:364, y:250, left:true, title:"West Row", plate:"green",
    evidence:"Six early plots on the northern row had frontages of about 18.5 m. Later yards and houses changed those divisions. The long strips behind them climb west.",
    choice:"Try one gate on the downhill edge. Check the return with a load, then the turn into the yard. Leave the number of occupied neighbours open.",
    ref:"W1 pp. 37, 314–315 · W7" },
  { x:313, y:568, left:true, title:"Southern pond", plate:"aerial",
    evidence:"The southern mill had ceased working by the end of the 13th century. A mill still yielded income in 1368. The northern site is a stronger candidate.",
    choice:"Use the bank as a starting point for a walk. Investigate a spring for household water. Keep the wheel, modern sheep wash and pump out of this view.",
    ref:"W2 pp. 1–3, 8, 13–22 · W4" },
  { x:330, y:490, title:"St Martin’s", plate:"church",
    evidence:"Arches visible in the surviving walls once opened to aisles. Both the east end and the tower changed in stages. The last arrangement came long after 1368.",
    choice:"Look uphill past the nave from a working churchyard. Test the earlier east end first. Withhold the high late tower stage and the infilled arcade.",
    ref:"W1 ch. 15 · W4" },
  { x:258, y:457, left:true, title:"Large house", plate:"green",
    evidence:"A southern West Row building reached about 28 m. This was exceptional. The synthesis offers different readings of which end was domestic.",
    choice:"Reserve the plot. Resolve its phases before placing an open fire or a cattle entrance. Do not give its exceptional fittings to every household.",
    ref:"W1 pp. 314, 330, 341 · W4" },
  { x:368, y:394, title:"Cottages", late:true, plate:"aerial",
    evidence:"A line of later farm buildings stands near the way down to the church. It is a strong visual landmark in the present village.",
    choice:"Remove this landmark from the 1368 sight line. Investigate the ground beneath and the earlier route independently.",
    ref:"W4 · W1 fig. 9 · W7" },
  { x:299, y:333, left:true, title:"South Manor", plate:"green",
    evidence:"There were once two manorial centres. The southern one went out of use in the 13th century. Part of its area became village plots.",
    choice:"Test a change in boundary or slope here. A second active manor would put two dates in the same view.",
    ref:"W1 chs 14, 16 · W3–W4" },
  { x:468, y:287, title:"East Row", plate:"green",
    evidence:"Some frontages measure roughly 16–22 m. These plots back towards lower ground. One possible early way and the better-supported lane run differently.",
    choice:"Test buildings side on to the lane. Keep the lower end sensitive to drainage and resist mirroring the opposite row.",
    ref:"W1 pp. 34–35, fig. 9 · W7" },
  { x:420, y:228, title:"Green", plate:"green",
    evidence:"The roads open onto a steep triangular space of about a hectare. Circular features may have held animals. Their function remains uncertain.",
    choice:"Use the crossfall. Check how a cart turns and where animals gather in wet conditions. Leave the position of any pound provisional.",
    ref:"W1 p. 38, fig. 9 · W4" },
  { x:474, y:167, title:"North Row", plate:"aerial",
    evidence:"A short row beside the northern route helps define the head of the green. Surviving earthworks record several periods.",
    choice:"Test the approach along the road before adding yards. A plot on a plan does not establish who lived there in September.",
    ref:"W1 pp. 35–38 · W7" },
  { x:369, y:139, left:true, title:"North Manor", plate:"aerial",
    evidence:"The estate retained a northern focus. Documentary valuations suggest poor repair. Cart ruts in this area are about 1.5 m apart.",
    choice:"Allow a working entrance with room for the vehicle and a person at its side. Treat the ruts as local evidence, with no fixed village road width.",
    ref:"W1 pp. 321, 342 · W3" },
  { x:605, y:85, left:true, title:"Rail cutting", late:true, plate:"deep",
    evidence:"A narrow cut follows the eastern side of the dale on the survey. The railway was a much later intervention into this slope.",
    choice:"Mask the cut and its spoil before reconstructing the valley wall. Use the east–west section to see how severe the intervention is.",
    ref:"W7 · L2" },
  { x:286, y:680, title:"Deep Dale", plate:"deep",
    evidence:"Water rises south of the church. The valley runs north through the settlement. The modern ground model flattens water surfaces.",
    choice:"Follow the catchment past the study boundary. Test flow and bank heights independently of the present pond outline.",
    ref:"W2 pp. 1–3 · L1–L2" },
];
const plates = {
  green:["P2", "Crossfall above the cottages", "Jonathan Thacker", "April 2009"],
  aerial:["P1", "Pond and church from above", "Chris", "May 2018"],
  church:["P4", "Arcade at St Martin’s", "Trish Steel", "July 2007"],
  deep:["P3", "View along Deep Dale", "Dr Patty McAlpin", "July 2009"],
};
const notes = {
  carry:["Pond to West Row", "A proposed walk across present ground. The line tests effort and visibility. Access, the water source and the route in 1368 remain open."],
  cross:["West ridge to eastern slope", "The railway cut is 1.28 m lower than the hollow 51 m to its west. This later change could mislead a reconstruction of medieval drainage."],
};

const el = id => document.getElementById(id);
const survey = window.surveyGrid;
let levels;
const at = (x,y) => levels[y*survey.width+x] / 100;
// Round ties up in the centimetre data regardless of binary floating-point.
const fmt = n => (Math.round(n*10+1e-9)/10).toFixed(1);
const mapX = x => survey.west+x+0.5;
const mapY = y => survey.north-y-0.5;

async function unpack() {
  const raw = Uint8Array.from(atob(survey.delta_cm), b => b.charCodeAt(0));
  const decoded = new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
  const view = new DataView(await new Response(decoded).arrayBuffer());
  const n = survey.width*survey.height;
  if (view.byteLength !== n*2) throw new Error("Survey size mismatch");
  levels = new Uint16Array(n);
  for (let i=0; i<n; ++i) {
    levels[i] = (i%survey.width ? levels[i-1] : 0) + view.getUint16(2*i,true);
  }
  if (at(364,250)!==153.20 || at(313,568)!==136.85) throw new Error("Survey orientation mismatch");
}

// Light from grid NW. Slope is exaggerated solely for relief shading.
function relief() {
  const {width:w, height:h} = survey;
  const ctx = el("hill").getContext("2d", {alpha:false});
  const pixels = ctx.createImageData(w,h);
  const ticks = el("showContours").checked;
  for (let y=0; y<h; y++) for (let x=0; x<w; x++) {
    const z = at(x,y);
    const dx = at(Math.min(w-1,x+1),y) - at(Math.max(0,x-1),y);
    const dy = at(x,Math.min(h-1,y+1)) - at(x,Math.max(0,y-1));
    const slope = Math.sqrt(dx*dx+dy*dy);
    const light = (.56*dx+.56*dy+.61)/Math.sqrt(1+slope*slope);
    const height = Math.min(1, Math.max(0,(z-126)/52));
    const dist = Math.abs(z-5*Math.round(z/5));
    const contour = ticks ? Math.max(0,1-dist/(.52*slope+.015)) : 0;
    const shade = 76*(light-.61)-40*contour;
    const i = 4*(y*w+x);
    pixels.data[i]=140+94*height+shade;
    pixels.data[i+1]=168+52*height+shade;
    pixels.data[i+2]=146+32*height+shade;
    pixels.data[i+3]=255;
  }
  ctx.putImageData(pixels,0,0);
}

function choose(index) {
  const s = sites[index];
  el("siteChoice").selectedIndex = index;
  Array.from(el("pins").children).forEach((pin,i) => pin.setAttribute("aria-pressed",i===index));
  el("count").textContent = "Site "+String(index+1).padStart(2,"0")+" / "+sites.length;
  el("siteTitle").textContent = s.title;
  el("evidence").textContent = s.evidence;
  el("direction").textContent = s.choice;
  el("cite").textContent = (s.late ? "Later change" : "Evidence")+"  ·  "+s.ref;
  const [id,alt,author,date] = plates[s.plate];
  el("photoLink").href = el("photo").src = "../plates/"+s.plate+".jpg";
  el("photo").alt = alt;
  el("credit").textContent = id+" · "+alt+". "+author+", Geograph, "+date+". CC BY-SA 2.0. Open photograph at full size.";
}

function markers() {
  sites.forEach((s,i) => {
    const pin = document.createElement("button");
    pin.className = s.left ? "pin left" : "pin";
    pin.style.left = 100*(s.x+.5)/survey.width+"%";
    pin.style.top = 100*(s.y+.5)/survey.height+"%";
    const dot = document.createElement("i");
    dot.className = s.late ? "dot excluded" : "dot";
    const label = document.createElement("span");
    label.className = "tag";
    label.textContent = s.title;
    pin.append(dot,label);
    pin.onclick = () => choose(i);
    el("pins").append(pin);
    el("siteChoice").add(new Option(s.title));
  });
  el("siteChoice").onchange = e => choose(e.target.selectedIndex);
  choose(0);
}

function profile(line) {
  const points = [];
  let base = 0;
  for (let i=1; i<line.length; ++i) {
    const [x0,y0] = line[i-1], [x1,y1] = line[i];
    const length = Math.hypot(x1-x0,y1-y0);
    const count = Math.ceil(length);
    for (let j=points.length ? 1 : 0; j<=count; ++j) {
      const x = Math.round(x0+(x1-x0)*j/count);
      const y = Math.round(y0+(y1-y0)*j/count);
      points.push({d:base+length*j/count,x,y,z:at(x,y)});
    }
    base += length;
  }
  return points;
}

function plot(name) {
  el("carry").setAttribute("aria-pressed",name==="carry");
  el("cross").setAttribute("aria-pressed",name==="cross");
  const line = survey.lines[name];
  const vertices = line.map(([x,y])=>[x+.5,y+.5].join(",")).join(" ");
  for (const id of ["halo","transect"]) el(id).setAttribute("points",vertices);
  const points = profile(line);
  const end = points.at(-1), net = end.z - points[0].z;
  const low = Math.min(...points.map(p=>p.z)), high = Math.max(...points.map(p=>p.z));
  const step = (high-low)>26 ? 10 : 5;
  const a = step*Math.floor(low/step), b = step*Math.ceil(high/step);
  const X = d => 42+401*d/end.d;
  const Y = z => 89-79*(z-a)/(b-a);
  const path = points.map(p=>fmt(X(p.d))+","+fmt(Y(p.z))).join(" L");
  let svg = '<g fill="#4d5d54" font-size="11" text-anchor="end">';
  for (let z=a; z<=b; z+=step)
    svg += `<path d="M42 ${Y(z)}H443" stroke="#c6c9b8" stroke-width=".85"/><text x="37" y="${Y(z)+4}">${z} m</text>`;
  svg += `<text x="54" y="109">0</text><text x="443" y="109">${Math.round(end.d)} m</text></g>
  <path d="M${path} V89 H42 Z" fill="#bccabd" opacity=".68"/>
  <path d="M${path}" stroke="#253e32" fill="none" stroke-width="1.6"/>
  <path id="cursor" stroke="#963914" stroke-dasharray="3,2"/>
  <circle id="level" r="4.8" fill="#963914" stroke="#fff"/>`;
  el("profile").innerHTML = svg;
  el("sectionTitle").textContent = notes[name][0];
  el("interpret").textContent = notes[name][1]+" Vertical scale exaggerated.";
  el("stats").textContent = fmt(end.d)+" m along line  ·  "+(net>=0?"+":"−")+fmt(Math.abs(net))+" m net  ·  low "+fmt(low)+" m ODN";
  const slider = el("slider");
  slider.max = points.length-1;
  function move(n) {
    slider.value = n;
    const p = points[n];
    const x = X(p.d), y = Y(p.z);
    el("level").setAttribute("cx",x);
    el("level").setAttribute("cy",y);
    el("cursor").setAttribute("d",`M${x} 5V90`);
    el("locator").setAttribute("transform",`translate(${p.x+.5} ${p.y+.5})`);
    el("position").textContent = fmt(p.d)+" m · "+fmt(p.z)+" m ODN";
    slider.setAttribute("aria-valuetext",el("position").textContent);
  }
  slider.oninput = () => move(+slider.value);
  el("profile").onpointerdown = e => {
    el("profile").setPointerCapture(e.pointerId);
    scrub(e);
  };
  function scrub(e) {
    const rect = el("profile").getBoundingClientRect();
    const d = ((e.clientX-rect.left)*450/rect.width-42)/401*end.d;
    let i = 0;
    while (i<points.length-1 && d>(points[i].d+points[i+1].d)/2) ++i;
    move(i);
  }
  el("profile").onpointermove = e => { if (e.buttons & 1) scrub(e); };
  el("jumps").hidden = name!=="cross";
  if (name==="cross") {
    el("hollow").onclick = () => move(349);
    el("cutting").onclick = () => move(400);
  }
  move(name==="cross" ? 400 : Math.floor(points.length/2));
}

async function start() {
  await unpack();
  relief();
  let grid = "";
  for (let x=100; x<survey.width; x+=100) grid += "M"+x+" 0V"+survey.height;
  for (let y=100; y<survey.height; y+=100) grid += "M0 "+y+"H"+survey.width;
  el("grid").setAttribute("d",grid);
  el("hill").onpointerdown = el("hill").onpointermove = e => {
    const rect = e.target.getBoundingClientRect();
    const x = Math.max(0, Math.min(survey.width-1, Math.floor((e.clientX-rect.left)*survey.width/rect.width)));
    const y = Math.max(0, Math.min(survey.height-1, Math.floor((e.clientY-rect.top)*survey.height/rect.height)));
    el("hover").textContent = "E "+mapX(x)+"   N "+mapY(y)+"  ·  "+fmt(at(x,y))+" m ODN";
  };
  markers();
  el("showPins").onchange = e => { el("pins").hidden = !e.target.checked; };
  el("showContours").onchange = relief;
  el("showLine").onchange = e => el("section").style.display = e.target.checked ? "" : "none";
  el("carry").onclick = () => plot("carry");
  el("cross").onclick = () => plot("cross");
  plot("carry");
  el("loading").hidden = true;
}
if (typeof document==="undefined") {
  module.exports = {unpack,profile,mapX,mapY,fmt,sites,plates};
} else start().catch(e => {
  el("loading").textContent = "Cannot read the terrain. Use a current browser with DecompressionStream support and keep ground.js beside this page. The profiles are also available in the CSV file.";
  console.error(e);
});
