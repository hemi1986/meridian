// The untrusted packet is loaded in a sandboxed, opaque-origin frame.
// Each pause fetches just one local image. No directory picker or server.
function pointInspector($, read, stop) {
  "use strict";
  const probe = $("probe"), mark = $("reticle"), box = $("sample"), stage = $("stage");
  const text = (key,str) => { $(key).textContent = str; };
  const decimal = (x,k=2) => x.toFixed(k).replace(".",",");
  const metres = x => decimal(x,x < 1 ? 2 : 1) + " m";
  let active = false, fixed = false, u = .5, v = .5, pending = null, pixels = null, timer;
  function legend(mode) {
    const m = read().view.measure;
    probe.hidden = !m;
    $("range").hidden = !m || mode !== "depth";
    $("compass").hidden = !m || mode !== "flow";
    if (!$("compass").hidden) {
      Array.from($("compass").children).forEach((tag,k)=>{tag.style.color="#"+m.directions[k];});
      text("legend","Hellere Farben bedeuten mehr Bewegung. Grau steht für Ruhe, Schwarz für fehlende Werte.");
    }
    if (!$("range").hidden) {
      $("ramp").style.background = "linear-gradient(to right," + m.stops.map(([p,c])=>"#"+c+" "+p*100+"%").join(",") + ")";
      text("near",metres(m.near));
      text("mid",metres(Math.sqrt(m.near*m.far)));
      text("far",metres(m.far));
      text("legend","Tiefe im Kamerabild auf logarithmischer Skala. Schwarz steht für den Himmel.");
    }
    if (active) text("legend","Klick fixiert die Bildposition. Δ zeigt die Bewegung in Vorschaupixeln bis zum nächsten Bild.");
  }
  function cancel() {
    clearTimeout(timer);
    if (pending) pending.remove();
    pending = null;
  }
  function close() {
    if (!active) return;
    cancel();
    pixels = null;
    active = false;
    stage.classList.remove("picking");
    probe.setAttribute("aria-pressed","false");
    mark.hidden = box.hidden = true;
    restoreLegend();
  }
  let restoreLegend = () => {};
  function show() {
    const {view} = read();
    const [w,h] = view.size;
    const x = Math.max(0, Math.min(w-1,Math.floor(w*u)));
    const y = Math.max(0, Math.min(h-1,Math.floor(h*v)));
    mark.style.left = (x+.5)/w*100 + "%";
    mark.style.top = (y+.5)/h*100 + "%";
    mark.classList.toggle("fixed",fixed);
    box.classList.toggle("right",u<.5);
    box.classList.toggle("below",v<.5);
    text("xy", (fixed?"Fixiert  ·  ":"") + "X " + x + "   Y " + y);
    if (!pixels) return;
    const n=w*h, i=y*w+x;
    const name=view.measure.names[pixels[i]];
    const z=pixels[n+i];
    const signed=a=>a>=32768?a-65536:a;
    const dx=signed(pixels[2*n+i]), dy=signed(pixels[3*n+i]);
    text("object",name || "Himmel");
    $("object").title=name||"Himmel";
    const m = z ? decimal(2**(z/2048 - 12),3)+" m" : "—";
    const delta = dx===-32768 ? "—" : decimal(dx/16)+" / "+decimal(dy/16)+" px";
    text("readout","Z "+m+"   Δ "+delta);
  }
  function move(e,click) {
    if (!active || (fixed && !click && !e.buttons)) return;
    const rect=stage.getBoundingClientRect();
    u=(e.clientX-rect.left)/rect.width;
    v=(e.clientY-rect.top)/rect.height;
    if (click) fixed = e.pointerType==="touch" || !fixed;
    show();
  }
  async function decode(str, hash, width, height) {
    const n=width*height;
    if (typeof str!=="string" || str.length>12*n+128) throw Error("size");
    const bin=atob(str);
    const raw=new Uint8Array(bin.length);
    for(let i=0;i<bin.length;i++) raw[i]=bin.charCodeAt(i);
    const actual=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",raw)),
      x=>x.toString(16).padStart(2,"0")).join("");
    if (actual!==hash) throw Error("hash");
    const input=new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
    const buf=await new Response(input).arrayBuffer();
    if (buf.byteLength!==8*n) throw Error("length");
    const src=new DataView(buf), out=new Uint16Array(n*4);
    for(let k=0;k<out.length;k+=width){
      let sum=0;
      for(let x=k;x<k+width;x++){
        sum=(sum+src.getUint16(x*2,true)) & 65535;
        out[x]=sum;
      }
    }
    return out;
  }
  function failed(item) {
    if (pending!==item) return;
    cancel();
    text("object","Messdaten nicht verfügbar");
    text("readout","Prüfe den Ordner .Messung.");
  }
  window.addEventListener("message",async event=>{
    const item=pending;
    if (!active || !item || event.source!==item.contentWindow || event.origin!=="null") return;
    const {view,index}=read();
    try {
      const loaded=await decode(event.data,view.measure.hashes[index],...view.size);
      if (item!==pending) return;
      cancel();
      pixels=loaded;
      show();
    } catch { failed(item); }
  });
  function update() {
    if (!active) return;
    const {view,index}=read();
    cancel();
    pixels=null;
    text("object","Messpunkt wird geladen …");
    text("readout","");
    show();
    if (!globalThis.DecompressionStream || !globalThis.crypto?.subtle) {
      text("object","Messpunkte benötigen einen aktuellen Browser.");
      return;
    }
    const frame=document.createElement("iframe");
    frame.hidden=true;
    frame.setAttribute("sandbox","allow-scripts");
    frame.title="Messdaten";
    frame.src=view.measure.prefix+String(index).padStart(7,"0")+".html";
    pending=frame;
    timer=setTimeout(()=>failed(frame),5000);
    document.body.append(frame);
  }
  probe.onclick=()=>{
    if (active) { close(); return; }
    stop();
    active=true;
    fixed=false;
    probe.setAttribute("aria-pressed","true");
    stage.classList.add("picking");
    mark.hidden=box.hidden=false;
    legend(read().mode);
    update();
  };
  return {legend, close, move, update, active:()=>active, onClose:fn=>{restoreLegend=fn;}};
}
