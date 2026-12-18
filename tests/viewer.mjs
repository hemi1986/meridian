// Optional Node test. Feed an actual generated programme to the viewer's control logic.
// Media decoding is checked by Python and FFmpeg. These events test navigation and timing.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const viewer = new URL('../meridian/viewer/',import.meta.url);
const source = readFileSync(new URL('screen.js',viewer),'utf8');
const html = readFileSync(new URL('screen.html',viewer),'utf8');
const file = process.argv[2];
if(!file)throw Error('node tests/viewer.mjs PATH/Studio.html');
const doc = readFileSync(file,'utf8');
const db = JSON.parse(doc.match(/id="data">(.+?)<\/script>/s)[1]);

class Element {
  constructor(tagName){
    this.tagName = tagName.toUpperCase();
    this.children = [];
    this.events = {};
    this.attrs = {};
    this.style = {setProperty(k,v){this[k]=v}};
    this.classList = new Set();
    this.classList.toggle=(k,b)=>b?this.classList.add(k):this.classList.delete(k);
    this.classList.remove=k=>this.classList.delete(k);
    this.dataset = {};
    this.paused = true;
    this.readyState = 0;
  }
  append(child){this.children.push(child)}
  replaceChildren(){this.children.length=0}
  addEventListener(event,action){this.events[event]=action}
  send(event,data={}){this.events[event]?.(data)}
  setAttribute(name,value){this.attrs[name]=String(value)}
  matches(){return false}
  querySelectorAll(tag){
    return this.children.flatMap(n=>[...(n.tagName===tag.toUpperCase()?[n]:[]), ...n.querySelectorAll(tag)]);
  }
  querySelector(selector){
    if(selector==='use')return this.icon??=new Element('use');
    if(selector==='.meter span')return this.children.find(n=>n.className==='meter').children[0];
    const found=this.querySelectorAll(selector)[0];
    assert.ok(found,selector);
    return found;
  }
  click(){if(!this.disabled){this.send('click');this.onclick?.()}}
  play(){this.paused=false; this.send('play');return Promise.resolve()}
  pause(){this.paused=true;this.send('pause')}
  load(){this.readyState=0; this.currentTime=0}
  loaded(){this.readyState=3;this.send('loadedmetadata');this.send('seeked')}
}
const nodes=Object.fromEntries([...html.matchAll(/<(\w+)\b[^>]*?\bid="([^"]+)"/g)].map(m=>[m[2],new Element(m[1])]));
nodes.data.textContent=JSON.stringify(db);
nodes.speed.value='1';
const video=nodes.film;
const document=new Element('document');
document.getElementById=k=>{assert.ok(nodes[k],k);return nodes[k]};
document.createElement=k=>new Element(k);
const key=(key,shiftKey=false)=>document.send('keydown',{target:video,key,shiftKey,preventDefault(){}});
let clock;
runInNewContext(source,{
  document,window:new Element('window'),setTimeout:()=>1,clearTimeout(){},
  requestAnimationFrame:fn=>{clock=fn;return 1},cancelAnimationFrame(){}
},{filename:'screen.js',timeout:3000});

function expectFrame(film,fmt,i){
  const pos=film.shots.findIndex(s=>i>=s.a&&i<s.b);
  assert.equal(nodes.index.textContent,'F '+String(i).padStart(4,'0'));
  assert.equal(Number(nodes.seek.value),i);
  assert.equal(nodes['shot-title'].textContent,film.shots[pos].title);
  assert.equal(nodes.clip.href,fmt.clips[pos]);
  assert.equal(nodes.download.href,fmt.src);
  assert.equal(video.src,fmt.src);
  assert.equal(nodes.versions.children.filter(x=>x.attrs['aria-pressed']==='true').length,1);
  assert.equal(nodes['shot-note'].textContent,fmt.notes?.[pos]||film.shots[pos].note);
  assert.equal(nodes.shots.querySelectorAll('img')[pos].src,film.previews[fmt.track][pos]);
  assert.equal(nodes.fov.textContent,film.optics[fmt.track][i][0].toFixed(1).replace('.',',')+'°');
  assert.equal(video.muted,!fmt.audio);
  assert.equal(nodes.sound.disabled,!fmt.audio);
  assert.equal(nodes.player.classList.has('portrait'),fmt.portrait);
  assert.equal(Math.floor((video.currentTime-fmt.start)*film.fps+1e-5),i);
}

let transitions=0;
for(const [n,f] of db.films.entries()){
  nodes.programmes.children[n].click();
  video.loaded();
  assert.equal(nodes.heading.textContent,f.label);
  assert.equal(nodes.ports.hidden,!f.docks.length);
  assert.equal(video.paused,true);
  expectFrame(f,f.formats[0],0);
  for(const [j,fmt] of f.formats.entries()){
    if(j){
      const last=Number(nodes.seek.value);
      nodes.versions.children[j].click();
      video.loaded();
      expectFrame(f,fmt,last);
    }
    for(const [k,s] of f.shots.entries()){
      if(k<9)key(String(k+1)); else nodes.shots.children[k].click();
      expectFrame(f,fmt,s.a);
      nodes.seek.value=s.b-1;
      nodes.seek.send('input');
      expectFrame(f,fmt,s.b-1);
      nodes.next.click();
      expectFrame(f,fmt,Math.min(f.frames-1,s.b));
      transitions++;
    }
    for(const [idx,dock] of f.docks.entries()){
      key('Home');
      const port=nodes.ports.children[idx];
      port.querySelector('button').click();
      expectFrame(f,fmt,dock.contact);
      port.querySelector('button').click();
      expectFrame(f,fmt,dock.locked);
      assert.equal(port.dataset.state,'LOCKED');
    }
    key('End');expectFrame(f,fmt,f.frames-1);
    key(' ');assert.equal(video.paused,false);
    video.currentTime=fmt.start+1.15/f.fps;
    clock();expectFrame(f,fmt,1);
    key('ArrowRight',true);expectFrame(f,fmt,Math.min(f.frames-1,f.fps+1));
    assert.equal(video.paused,true);
  }
  if(f.formats.length>1){
    const fmt=f.formats.at(-1), alt=f.formats.at(-2);
    key('Home');key(' ');
    key('v');video.loaded();expectFrame(f,alt,0);
    assert.equal(video.paused,false);
    key('V');key('v');video.loaded();expectFrame(f,alt,0);
    assert.equal(video.paused,false,'lost resume while changing a still-loading film');
    key('v');key('ArrowRight');video.loaded();expectFrame(f,fmt,1);
    assert.equal(video.paused,true);
  }
}
console.log(JSON.stringify({ok:true,films:db.films.length,transitions}));
