(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const data = JSON.parse($("data").textContent);
  const { fps, frames, shots, marks } = data;
  const main = $("main"), layer = $("layer"), sound = $("audio");
  const names = {film: "Film", proxy: "Vorschau", depth: "Tiefe", flow: "Bewegung", mask: "Maske"};
  const about = {
    film: "Fertiger Schnitt in SDR. Wähle einen zweiten Kanal und ziehe die Trennlinie durchs Bild.",
    proxy: "Schnelle Geometrievorschau ohne indirektes Licht, Glas und Schärfentiefe.",
    depth: "Nahe Flächen sind hell, ferne dunkel. Die Tiefe in Metern liegt in den Rohdaten.",
    flow: "Rot und Grün zeigen Bewegung nach rechts und unten. Schwarz bedeutet ungültig, auch am Schnitt.",
    mask: "Weiß markiert die ausgewählten sichtbaren Flächen im Geometriemodell."
  };
  const formats = Object.keys(data.views).sort();
  const pad = (n, digits=2) => String(n).padStart(digits, "0");
  const seconds = t => t.toFixed(2).replace(".", ",") + " s";
  const tc = n => [Math.floor(n / (fps*60)), Math.floor(n / fps) % 60, n % fps].map(k => pad(k)).join(":");
  const limit = i => Math.max(0, Math.min(frames-1, i));
  const icon = (id, name, title) => {
    const button = $(id);
    button.querySelector("use").setAttribute("href", "#i-" + name);
    button.setAttribute("aria-label", title);
    button.title = title;
  };
  const pressed = (button, active) => button.setAttribute("aria-pressed", String(active));
  const text = (id, value) => { $(id).textContent = value; };
  const button = (parent, label, action) => {
    const item = document.createElement("button");
    item.type = "button";
    item.textContent = label;
    item.onclick = action;
    $(parent).append(item);
    return item;
  };
  function files(id, entries) {
    $(id).replaceChildren();
    for (const [label, url] of entries) {
      const link = document.createElement("a");
      link.textContent = label;
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener";
      $(id).append(link);
    }
  }

  let view, format, mode, base, shot = -1, index = 0, selectedMark = -1;
  let playing = false, loop = false, muted = false, anim = 0, generation = 0;
  let first = true;
  const cards = [], markers = [], tabs = new Map(), aspect = new Map();
  const aux = () => [ ...(base !== mode ? [layer] : []), ...(data.audio ? [sound] : []) ];
  const current = () => limit(Math.floor(main.currentTime * fps + 0.0001));

  function size() {
    const { width, height } = $("mat").getBoundingClientRect();
    const ratio = view.size[0] / view.size[1];
    $("stage").style.width = Math.min(width, height * ratio) + "px";
    $("stage").style.height = Math.min(height, width / ratio) + "px";
  }
  function draw(i) {
    index = limit(i);
    const j = shots.findIndex(s => s.last >= index);
    if (shot !== j) {
      shot = j;
      const s = shots[j];
      cards.forEach((card, k) => pressed(card, k === j));
      const card = cards[j];
      const strip = $("shots");
      const x = card.offsetLeft - strip.offsetLeft;
      if (x < strip.scrollLeft || x + card.offsetWidth > strip.scrollLeft + strip.clientWidth) {
        strip.scrollLeft = x - (strip.clientWidth - card.offsetWidth) / 2;
      }
      text("shotIndex", "Einstellung " + pad(j+1) + " / " + pad(shots.length));
      text("shotDuration", seconds((s.last - s.first + 1)/fps));
      text("shotLabel", s.label);
      text("note", s.note);
      files("ends", [["Erstes Bild",view.images[s.first]], ["Letztes Bild",view.images[s.last]]]);
    }
    const active = marks.findLastIndex(m => m.frame <= index);
    if (active !== selectedMark) {
      selectedMark = active;
      markers.forEach((item, k) => pressed(item,k === active));
    }
    const lens = view.cameras[index];
    text("focus", lens[0].toFixed(2).replace(".",",") + " m");
    text("fov", lens[1].toFixed(1).replace(".",",") + "°");
    text("tc", tc(index));
    text("frames", "F " + pad(index,3) + " / " + pad(frames-1,3));
    $("progress").style.width = 100 * (index + 0.5) / frames + "%";
    $("seek").value = index;
    $("seek").setAttribute("aria-valuetext", tc(index));
    meter.update();
  }
  function align(force=false) {
    const t = main.currentTime;
    for (const other of aux()) {
      if (!other.readyState || other.seeking) continue;
      const drift = t - other.currentTime;
      if (force || Math.abs(drift) > (other === sound ? 0.055 : 1.1/fps)) {
        other.currentTime = t;
      }
    }
  }
  function jump(frame) {
    first = false;
    $("splash").hidden = true;
    const i = limit(frame);
    // Seek just inside a frame. Decimal times right on a boundary can decode its predecessor.
    const time = (i + 0.06) / fps;
    main.currentTime = time;
    for (const other of aux()) other.currentTime = time;
    draw(i);
  }
  function paint() {
    if (!playing) return;
    if (loop && current() > shots[shot].last) jump(shots[shot].first);
    if (current() !== index) draw(current());
    if (!main.seeking) align();
    anim = requestAnimationFrame(paint);
  }
  function pause() {
    generation++;
    playing = false;
    cancelAnimationFrame(anim);
    for (const el of [main, layer, sound]) el.pause();
    icon("toggle","start","Abspielen (Leertaste)");
    align(true);
  }
  function play(media, turn) {
    media.play().catch(err => {
      if (turn !== generation || err.name === "AbortError" || !playing) return;
      pause();
      failure("Wiedergabe fehlgeschlagen. Prüfe, ob die Dateien und der Codec verfügbar sind.");
    });
  }
  function start() {
    if (playing) return;
    meter.close();
    const turn = ++generation;
    first = false;
    $("splash").hidden = true;
    if (main.ended || index >= frames-1) jump(loop ? shots[shot].first : 0);
    playing = true;
    icon("toggle", "pause", "Pause (Leertaste)");
    play(main, turn);
    for (const other of aux()) play(other, turn);
    anim = requestAnimationFrame(paint);
  }
  function toggle() { if (playing) pause(); else start(); }
  function step(n) { pause(); jump(index+n); }
  function failure(message) {
    text("error", message);
    $("error").hidden = false;
  }
  function gain() {
    main.muted = muted || !!data.audio;
    sound.muted = muted;
    layer.muted = true;
    icon("mute",muted ? "silent" : "sound",muted ? "Ton an (M)" : "Ton aus (M)");
  }
  function mix() {
    const edge = 100 - Number($("mix").value);
    $("stage").style.setProperty("--edge", edge+"%");
    $("boundary").hidden = base === mode || edge === 100 || edge === 0;
    $("mix").setAttribute("aria-valuetext", (100-edge)+" % "+names[mode]);
  }
  function select(kind) {
    if (!view.videos[kind]) return;
    mode = kind;
    for (const [key,item] of tabs) pressed(item, key === kind);
    layer.pause();
    layer.hidden = $("blend").hidden = kind === base;
    text("fromName", names[base]);
    text("toName", names[kind]);
    text("legend", about[kind]);
    meter.legend(kind);
    if (kind !== base) {
      first = false;
      $("splash").hidden = true;
      layer.src = view.videos[kind];
      layer.currentTime = main.currentTime;
      if (playing) play(layer,generation);
    }
    mix();
  }
  function change(key) {
    const resume = playing;
    pause();
    $("error").hidden = true;
    view = data.views[key];
    format = key;
    base = view.videos.film ? "film" : "proxy";
    $("review").classList.toggle("tall", format === "9x16");
    for (const [a,item] of aspect) pressed(item, format === a);
    tabs.clear();
    $("modes").replaceChildren();
    const modes = Object.keys(names).filter(k => k in view.videos);
    $("modes").style.setProperty("--modes", modes.length);
    modes.forEach((k,i) => {
      const item = button("modes",names[k],() => select(k));
      item.title = names[k] + " (" + (i+1) + ")";
      tabs.set(k,item);
    });
    cards.forEach((card,i) => {
      const s = shots[i];
      const mid = (s.first + s.last) * 0.5;
      const best = Object.keys(view.images).map(Number).filter(x=>x>=s.first && x<=s.last)
        .sort((a,b)=>Math.abs(a-mid)-Math.abs(b-mid))[0];
      card.querySelector("img").src = view.images[best];
    });
    files("files", [...Object.entries(data.links),...Object.entries(view.links)]);
    shot = -1;
    main.src = view.videos[base];
    if (first) draw(0); else jump(index);
    select(mode in view.videos ? mode : base);
    gain();
    size();
    if (resume) start();
  }

  function timeline() {
    const pins = $("pins");
    const pin = (tag, frame) => {
      const item = document.createElement(tag);
      item.style.left = 100 * frame / frames + "%";
      pins.append(item);
    };
    text("beats",data.bpm ? String(data.bpm).replace(".",",") + " BPM" : seconds(frames/fps));
    $("shots").style.setProperty("--count", shots.length);
    shots.forEach((s,i) => {
      const card = button("shots","",() => jump(s.first));
      const img = document.createElement("img");
      img.alt = "";
      const label = document.createElement("span");
      const n = document.createElement("em");
      n.textContent = pad(i+1);
      label.append(n,document.createTextNode(s.label));
      card.title = tc(s.first) + " · " + s.label;
      card.append(img,label);
      cards.push(card);
      pin("i",s.first);
    });
    marks.forEach(m => {
      const item = button("cues",m.name,() => jump(m.frame));
      item.title = tc(m.frame) + " · Beat " + m.beat;
      markers.push(item);
      pin("b",m.frame);
    });
    if (data.waveform.length) {
      const path = document.createElementNS("http://www.w3.org/2000/svg","path");
      path.setAttribute("d",data.waveform.map((a,i)=>{
        const h = Math.max(.55,a/255*29);
        return "M" + (2*i+1) + " " + (31-h).toFixed(2) + "v" + (2*h).toFixed(2);
      }).join(""));
      $("wave").append(path);
    } else {
      $("strip").style.height = "20px";
    }
    $("seek").max = frames-1;
    $("seek").oninput = () => jump(Number($("seek").value));
  }

  document.title = data.title + " · Meridian Regie";
  text("title", data.title);
  text("fps", fps + " fps");
  formats.forEach(key => aspect.set(key,button("formats", key.replace("x",":"), () => {
    if (format !== key) change(key);
  })));
  timeline();
  if (data.audio) sound.src = data.audio;
  $("mute").hidden = !data.hasAudio;
  $("toggle").onclick = $("splash").onclick = toggle;
  $("next").onclick = () => step(1);
  $("back").onclick = () => step(-1);
  $("mute").onclick = () => { muted = !muted; gain(); };
  $("loop").onclick = () => { loop = !loop; pressed($("loop"),loop); };
  $("mix").oninput = mix;
  $("fullscreen").hidden = !document.fullscreenEnabled;
  $("fullscreen").onclick = () => {
    if (!document.fullscreenElement) $("player").requestFullscreen();
    else document.exitFullscreen();
  };
  document.addEventListener("fullscreenchange",()=>{
    if (document.fullscreenElement) icon("fullscreen","x","Vollbild beenden (F)");
    else icon("fullscreen","full","Vollbild (F)");
  });
  const stage = $("stage");
  const meter = pointInspector($, () => ({view, index, mode}), () => {
    pause();
    jump(current());
  });
  meter.onClose(() => { text("legend",about[mode]); meter.legend(mode); });
  let drag = null;
  stage.onpointerdown = e => {
    if (e.button !== 0 || e.target.closest("button")) return;
    if (meter.active()) { meter.move(e,true); return; }
    drag = {x:e.clientX, moved:false};
    stage.setPointerCapture(e.pointerId);
  };
  stage.onpointermove = e => {
    if (meter.active()) { meter.move(e,false); return; }
    if (!drag || mode === base) return;
    if (Math.abs(e.clientX-drag.x)>3 || drag.moved) {
      drag.moved = true;
      const box = stage.getBoundingClientRect();
      $("mix").value = Math.round(100*(box.right-e.clientX)/box.width);
      mix();
    }
  };
  stage.onpointerup = () => {
    if (drag && !drag.moved) toggle();
    drag = null;
  };
  stage.onpointercancel = () => { drag = null; };
  main.onended = () => {
    pause();
    if (loop) { jump(shots[shot].first); start(); }
    else draw(frames-1);
  };
  main.onseeked = () => { if (!main.seeking) align(true); };
  for (const media of [main, layer, sound]) {
    media.onerror = () => {
      if (!media.getAttribute("src")) return;
      pause();
      failure("Die lokale Mediendatei konnte nicht geladen werden.");
    };
    if (media !== main) media.onloadedmetadata = () => { media.currentTime = main.currentTime; };
  }
  document.addEventListener("keydown",event => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.target.tagName === "INPUT" && event.key.startsWith("Arrow")) return;
    const k = event.key.toLowerCase();
    if (k === " ") toggle();
    else if (k === "arrowleft" || k === "arrowright") step((k==="arrowleft"?-1:1)*(event.shiftKey ? fps : 1));
    else if (k === "f" && document.fullscreenEnabled) $("fullscreen").click();
    else if (k === "m" && data.hasAudio) $("mute").click();
    else if (k === "p" && view.measure) $("probe").click();
    else if (k === "escape" && meter.active()) meter.close();
    else if (k === "l") $("loop").click();
    else if (/^[1-5]$/.test(k)) select(Array.from(tabs.keys())[Number(k)-1]);
    else return;
    event.preventDefault();
  });
  new ResizeObserver(size).observe($("mat"));
  change(formats[0]);
})();
