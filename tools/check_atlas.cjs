"use strict";
const fs = require("node:fs");
const assert = require("node:assert/strict");
const path = require("node:path");
const root = path.resolve(__dirname, "../docs/history/atlas");
global.window = {};
require(path.join(root,"ground.js"));
const {unpack,profile,mapX,mapY,fmt,sites,plates} = require(path.join(root,"study.js"));

async function main() {
  await unpack();
  const grid = window.surveyGrid;
  const rows = fs.readFileSync(path.join(root,"profiles.csv"),"ascii").trim().split(/\r?\n/);
  let index = 1;
  for (const [name, line] of Object.entries(grid.lines)) {
    const points = profile(line);
    for (const p of points) {
      assert.equal(rows[index++],[name,p.d.toFixed(3),mapX(p.x),mapY(p.y),p.z.toFixed(2)].join(","));
    }
    const start = points[0], end = points.at(-1);
    if(name==="cross") {
      assert.equal(points[349].d,349);
      assert.equal(points[349].z,128.60);
      assert.equal(points[400].d,400);
      assert.equal(points[400].z,127.32);
      assert.equal(Math.min(...points.map(p=>p.z)),points[400].z);
      assert.equal(Math.min(...points.slice(255,365).map(p=>p.z)),points[349].z);
    }
    console.log(name,points.length,fmt(end.d),fmt(start.z),fmt(end.z),fmt(Math.abs(end.z-start.z)));
  }
  assert.equal(index,rows.length);
  assert.equal(fmt(136.85),"136.9");
  assert.equal(fmt(153.20-136.85),"16.4");
  assert.equal(new Set(sites.map(s=>s.title)).size, sites.length);
  for(const s of sites) {
    assert(s.x>=0 && s.x<grid.width && s.y>=0 && s.y<grid.height);
    assert(s.evidence && s.choice && s.ref && plates[s.plate]);
    assert(fs.statSync(path.join(root,"../plates",s.plate+".jpg")).size>0);
  }
  console.log(sites.length,"sites with evidence, directions and plates");
}
main().catch(e => { console.error(e); process.exitCode=1; });
