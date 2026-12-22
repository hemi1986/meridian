"use strict";
(() => {
    const $ = id => document.getElementById(id);
    const page = JSON.parse($("payload").textContent);
    const mobile = window.matchMedia("(max-width: 880px)");
    const versions = new Map();
    const parts = page.assets;
    const base = item => item.id.split("@")[0];
    const version = item => Number(item.id.split("@")[1]);
    const labels = ["Breite X", "Höhe Y", "Tiefe Z"];
    const fmt = n => Number(n.toFixed(4)).toLocaleString("de-DE", {maximumFractionDigits:4});
    const metric = n => n < 0.1 ? fmt(n*1000) + " mm" : fmt(n) + " m";
    const text = (tag, content, cls) => {
        const node = document.createElement(tag);
        node.textContent = content;
        if (cls) node.className = cls;
        return node;
    };
    const option = (parent, name, label) => parent.append(new Option(label, name));
    let shown, view = "iso", previous;
    const fields = new Set();
    for (const item of parts) {
        versions.set(base(item), Math.max(version(item), versions.get(base(item)) || 0));
        fields.add(item.section);
    }
    for (const section of fields) option($("group"), section, section);
    const latest = it => version(it) === versions.get(base(it));
    const find = id => parts.find(item => item.id === id);
    const fold = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");
    function gallery() {
        const q = fold($("query").value.trim()), filter = $("group").value;
        const chosen = parts.filter(item => {
            if (!$("all").checked && !latest(item) && !q.includes("@")) return false;
            if (filter && item.section !== filter) return false;
            const haystack = fold([item.label, item.section, item.id, item.summary, ...Object.keys(item.anchors), ...Object.keys(item.finish_slots || {})].join(" "));
            return q.split(/\s+/).every(term => haystack.includes(term));
        });
        $("total").textContent = chosen.length + (chosen.length === 1 ? " Bauteil" : " Bauteile");
        $("empty").hidden = chosen.length > 0;
        $("grid").replaceChildren();
        for (const [i, item] of chosen.entries()) {
            const tile = document.createElement("button");
            tile.className = "tile";
            tile.dataset.id = item.id;
            tile.setAttribute("aria-pressed", String(shown === item));
            if (item.views.iso) {
                const thumb = new Image();
                thumb.alt = "";
                if (i > 12) thumb.loading = "lazy";
                thumb.src = item.views.iso.image;
                tile.append(thumb);
            } else {
                tile.append(text("div", "DATEI +", "missing"));
            }
            tile.append(text("strong", item.label), text("code", item.id));
            tile.onclick = () => {previous = tile; select(item, true);};
            $("grid").append(tile);
        }
        if (chosen.length && !chosen.includes(shown)) select(chosen[0]);
    }
    function marker() {
        const key = $("point").value;
        const pose = shown.anchors[key] || {pos:[0,0,0], rot:[0,0,0]};
        const uv = shown.views[view].project.map(row => pose.pos.reduce((a,x,i) => a + x * row[i], row[3]));
        const dot = $("spot");
        dot.hidden = !key || uv.some(v => v<0 || v>1);
        dot.style.left = (uv[0] * 100) + "%";
        dot.style.top = (uv[1] * 100) + "%";
        $("where").hidden = !key;
        $("where").textContent = "XYZ  " + pose.pos.map(fmt).join(" / ") + " m\n" +
            "Rot  " + pose.rot.map(fmt).join(" / ") + " °" +
            (dot.hidden ? "\nAußerhalb der Ansicht" : "");
    }
    function redraw() {
        if (!shown.views[view]) return;
        const data = shown.views[view], row = data.project[0];
        $("photo").src = data.image;
        $("tilt").hidden = !data.tilt_deg;
        $("tilt").textContent = data.tilt_deg ? "Um " + data.tilt_deg + "° geneigt" : "";
        $("photo").alt = shown.label + " · " + shown.id;
        const perM = Math.hypot(...row.slice(0,3));
        const goal = 0.17 / perM;
        const unit = Math.pow(10, Math.floor(Math.log10(goal)));
        const nice = unit * [5,2,1].find(n => n * unit <= goal);
        $("unit").style.width = (100 * nice * perM) + "%";
        $("unit").replaceChildren(text("span", metric(nice)));
        for (const b of $("angles").children) b.setAttribute("aria-pressed", String(b.dataset.dir === view));
        marker();
    }
    function trap() {
        const inspect = mobile.matches && document.body.classList.contains("inspect");
        document.querySelector(".library").inert = inspect;
        document.querySelector("header").inert = inspect;
    }
    function materialChoices(item) {
        const panel = $("materials");
        const slots = Object.keys(item.finish_slots || {});
        panel.hidden = !slots.length;
        panel.open = false;
        $("bindings").replaceChildren();
        const choices = [];
        const update = () => {
            const changed = {};
            for (const [slot, select] of choices) {
                select.parentNode.classList.toggle("changed", Boolean(select.value));
                if (select.value) changed[slot] = select.value;
            }
            const n = Object.keys(changed).length;
            $("slots").textContent = (slots.length === 1 ? "1 Oberfläche" : slots.length + " Oberflächen")
                + (n ? " · " + n + " geändert" : " bearbeiten");
            $("clear").hidden = !n;
            const obj = item.object;
            if (!obj) return;
            $("snippet").textContent = "- id: " + obj.id + "\n  asset: " + obj.asset + "\n  seed: " +
                obj.seed + (Object.keys(obj.params).length ? "\n  params: " + JSON.stringify(obj.params) : "")
                + (n ? "\n  finish_map: " + JSON.stringify(changed) : "");
            $("copy").textContent = "Kopieren";
        };
        for (const slot of slots) {
            const input = document.createElement("select"), label = text("label",slot);
            option(input,"","Original");
            for (const finish of page.finishes) if (finish !== slot) option(input,finish,finish);
            input.onchange = update;
            label.append(input);
            $("bindings").append(label);
            choices.push([slot,input]);
        }
        $("clear").onclick = () => {
            for (const [,input] of choices) input.value = "";
            update();
            choices[0]?.[1].focus({preventScroll:true});
        };
        update();
    }
    function select(item, open=false) {
        shown = item;
        for (const b of $("grid").children) b.setAttribute("aria-pressed", String(item.id === b.dataset.id));
        $("detail").scrollTop = 0;
        $("title").textContent = item.label;
        $("field").textContent = item.section;
        $("identifier").textContent = item.id;
        $("summary").textContent = item.summary;
        $("copy").textContent = "Kopieren";
        $("defaults").textContent = JSON.stringify(item.defaults, null, 2);
        $("plates").hidden = !item.object;
        $("supply").hidden = !!item.object;
        $("how").textContent = item.object ? "Objekt in YAML" : "Parameter prüfen";
        materialChoices(item);
        if (item.object) {
            const other = find(item.refinement || item.source);
            $("sibling").hidden = !other;
            if (other) {
                $("sibling").href = "#" + other.id;
                $("sibling").textContent = (item.refinement ? "Detailmodell" : "Grundmodell") + " ansehen · " + other.id + " ↗";
            }
            $("sizes").replaceChildren();
            item.size_m.forEach((value,i) => {
                const group = document.createElement("div");
                group.append(text("dt", labels[i]), text("dd",metric(value)));
                $("sizes").append(group);
            });
            $("stats").textContent = item.triangles.toLocaleString("de-DE") + " Dreiecke · " +
                Object.keys(item.anchors).length + " Anschlüsse · " + item.panes + " Glasflächen";
            $("point").replaceChildren();
            option($("point"),"","Keiner markiert");
            option($("point"),"#","Ursprung");
            for (const name of Object.keys(item.anchors)) option($("point"), name, name);
            redraw();
        } else {
            $("supply").textContent = "Externe Quelle erforderlich. Pflichtfelder im Objekt sind " + item.required.join(", ") + ".";
            $("snippet").textContent = "python studio.py describe " + item.id + " --json";
        }
        if (open) {
            if (location.hash.slice(1) !== item.id) location.hash = item.id;
            if (mobile.matches) {
                document.body.classList.add("inspect");
                trap();
                $("back").focus({preventScroll:true});
            }
        }
    }
    function close() {
        document.body.classList.remove("inspect");
        trap();
        if (mobile.matches && location.hash) location.hash = "";
        if (previous?.isConnected) previous.focus({preventScroll:true});
    }
    function restore() {
        const item = find(location.hash.slice(1));
        if (!item) { close(); return; }
        if (shown === item && (!mobile.matches || document.body.classList.contains("inspect"))) return;
        if (![...$("grid").children].some(t => t.dataset.id === item.id)) {
            $("query").value = "";
            $("group").value = "";
            $("all").checked = !latest(item);
            gallery();
        }
        select(item,true);
    }
    $("point").onchange = marker;
    $("back").onclick = close;
    $("query").oninput = $("group").onchange = $("all").onchange = () => {
        document.querySelector(".library").scrollTop=0; gallery();
        if (mobile.matches) window.scrollTo(0,0);
    };
    $("reset").onclick = () => { $("group").value=""; $("query").value=""; gallery(); $("query").focus(); };
    for (const b of $("angles").children) b.onclick = () => { view = b.dataset.dir; redraw(); };
    $("copy").onclick = async () => {
        const value = $("snippet").textContent;
        try {
            await navigator.clipboard.writeText(value);
            $("copy").textContent = "Kopiert";
        } catch {
            const range = document.createRange();
            range.selectNodeContents($("snippet"));
            const selected = window.getSelection();
            selected.removeAllRanges(); selected.addRange(range);
            $("copy").textContent = "Text markiert";
        }
    };
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && document.body.classList.contains("inspect")) close();
    });
    mobile.addEventListener("change", trap);
    window.addEventListener("hashchange",restore);
    $("credit").textContent = "Meridian " + page.engine + "  ·  Geometriestudie in lokaler Ausrichtung. Maße ohne Anbauteile. Glas und Materialeffekte bleiben ausgeblendet.";
    shown = find(location.hash.slice(1)) || find("rail.motor@1") || parts[0];
    $("all").checked = !latest(shown);
    gallery(); select(shown, Boolean(location.hash));
})();
