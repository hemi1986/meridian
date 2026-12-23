// Optional Node smoke test for the actual controls. Read only the JSON from the
// local report. Run the viewer source shipped with the studio, not input scripts.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";

const file=process.argv[2];
if(!file)throw Error("node tests/measure.mjs PATH/Tisch.html");
const html=readFileSync(file,"utf8");
const root=new URL("../meridian/viewer/",import.meta.url);
const script=readFileSync(new URL("measure.js",root),"utf8");
const content=html.match(/<script type="application\/json" id="data">(.+?)<\/script>/s)[1];
const report=JSON.parse(content);

class Element {
    constructor(tag){
        this.tag=tag;this.children=[];this.style={};
        this.attrs={};this.classList=new Set();
        this.clientWidth=1000;this.clientHeight=600;
    }
    append(...items){this.children.push(...items)}
    replaceChildren(){this.children=[]}
    setAttribute(k,v){this.attrs[k]=v}
    getBoundingClientRect(){return {width:1000,height:600,left:0,top:0}}
    getContext(){return {getImageData(){return {width:2,height:2}},putImageData(){},drawImage(){}}}
}
const nodes=Object.fromEntries([...html.matchAll(/<(\w+)\b[^>]*\sid="([^"]+)"/g)]
    .map(([,tag,id])=>[id,new Element(tag)]));
nodes.data.textContent=content;
Object.assign(nodes.image,{complete:true,naturalWidth:2,naturalHeight:2});
const document={
    getElementById(id){assert.ok(nodes[id],id);return nodes[id]},
    createElement(tag){return new Element(tag)},
    createElementNS(ns,tag){return new Element(tag)},
    createTextNode(value){return value}
};
runInNewContext(script,{document,window:{addEventListener(){}}});
const expected=report.observations.flatMap(o=>Object.values(o.planes).flatMap(p=>
    p.layout?[...Object.values(p.layout.pin),...Object.values(p.layout.verify)]:[]));
assert.ok(expected.length,"use a placement report with at least one mark");
const click=([x,y])=>nodes.surface.onclick({clientX:x*1000,clientY:y*600});
const close=(p,q)=>assert.ok(Math.hypot(p[0]-q[0],p[1]-q[1])<1e-7);
let index=0;
for(const option of nodes.targets.children){
    nodes.targets.onchange({target:option});
    if(!option.textContent.match(/ · (Platzierung|Gegenprobe)( · prüfen)?$/))continue;
    const mark=expected[index++];
    assert.ok(nodes.marks.children.some(e=>e.tag==="g"));
    nodes.tool.value="pose";nodes.tool.onchange();
    click(mark.center);
    assert.equal(nodes.span.hidden,false);
    close(JSON.parse(nodes.span.value).center,mark.center);
    if(mark.axis){
        click(mark.axis[0]);assert.equal(nodes.span.hidden,true);
        click(mark.axis[1]);assert.equal(nodes.span.hidden,false);
        const result=JSON.parse(nodes.span.value);
        close(result.axis[0],mark.axis[0]);close(result.axis[1],mark.axis[1]);
    }
    nodes.clear.onclick();assert.equal(nodes.span.hidden,true);
    nodes.show.onclick();assert.equal(nodes.marks.children.length,0);
    nodes.show.onclick();assert.ok(nodes.marks.children.length>0);
}
assert.equal(index,expected.length);
console.log("OK",index,"placements");
