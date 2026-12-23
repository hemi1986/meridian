"use strict";
const $=id=>document.getElementById(id);
const D=JSON.parse($("data").textContent), env=D.environment, canvas=$("canvas");
const clamp=(v,a,b)=>Math.max(a,Math.min(v,b)), rad=Math.PI/180;
const add=(a,b)=>a.map((x,j)=>x+b[j]), sub=(a,b)=>a.map((x,j)=>x-b[j]);
const mul=(a,k)=>a.map(x=>x*k),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const norm=v=>Math.sqrt(dot(v,v)),unit=v=>mul(v,1/Math.max(1e-10,norm(v)));
const pad=(n,w=2)=>String(n).padStart(w,"0");
const number=n=>n.toLocaleString("de-DE");
const decimal=(n,d=2)=>n.toFixed(d).replace(".",",");
const triple=v=>v.map(x=>decimal(x)).join("  /  ");
const cap=s=>s.charAt(0).toUpperCase()+s.slice(1).replace(/[-_]/g," ");
const aspect=D.portrait?9/16:16/9;
let index=D.frame,live=false,flight=false,cam,viewer,pose,pick,limit=1440;
let width=0,height=0,dirty=false,posted=false,last=0;
const held=new Set();
function fail(error){
    live=false;
    viewer=null;
    $("wait").hidden=false;
    $("progress").hidden=true;
    $("status").textContent="Die 3D-Probe konnte nicht geladen werden.\n"+error.message;
    console.error(error);
}
function tick(){
    if(!posted){posted=true;requestAnimationFrame(update)}
}
function draw(){dirty=true;tick()}
function orientation(f){
    const R=unit(cross(f,Math.abs(f[1])<.99999?[0,1,0]:[0,0,-1]));
    return [R,cross(R,f)];
}
function view(c){
    const z=c.fwd,s=1/Math.tan(c.fov*rad/2),n=.025,f=8000;
    const a=mul(c.right,s/aspect),b=mul(c.up,s),d=mul(z,(f+n)/(f-n));
    return new Float32Array([a[0],b[0],d[0],z[0],a[1],b[1],d[1],z[1],a[2],b[2],d[2],z[2],
        -dot(a,c.eye),-dot(b,c.eye),-dot(d,c.eye)-2*n*f/(f-n),-dot(z,c.eye)]);
}
async function expand(){
    if(!window.DecompressionStream)throw Error("Zum Öffnen wird ein aktueller Browser mit DecompressionStream benötigt.");
    const src=$("binary");
    const str=atob(src.textContent.trim());
    src.remove();
    const raw=new Uint8Array(str.length);
    for(let i=0;i<str.length;i++)raw[i]=str.charCodeAt(i);
    const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
    const bytes=await new Response(stream).arrayBuffer();
    if(bytes.byteLength!==D.bytes)throw Error("Unvollständige Geometriedaten.");
    return bytes;
}

class SetView {
    constructor(gl,bytes){
        this.gl=gl;
        this.cpu=bytes;
        this.cameras=new Float32Array(bytes,D.camera,19*D.frames);
        this.cards=new Float32Array(bytes,D.cards,16*D.count*D.frames);
        this.power=new Float32Array(bytes,D.power,4*D.frames);
        const files=$("glsl").textContent.split(/^\/\/ @stage (\w+)\s*$/m);
        this.src={};
        for(let i=1;i<files.length;i+=2)this.src[files[i]]=files[i+1];
        this.shade=this.link("surface");
        this.post=this.link("post");
        this.rain=env.rain;
        this.pool=false;
        if(this.rain){
            this.shelter=this.link("depth");
            this.drops=this.link("rain");
            this.depthTexture=this.texture(gl.DEPTH_COMPONENT24,1024,1024,false);
            this.shadow=gl.createFramebuffer();
            gl.bindFramebuffer(gl.FRAMEBUFFER,this.shadow);
            gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,this.depthTexture,0);
            gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
            this.check();
            this.shadowFrame=-1;
        }
        // Positions and indices are shared by instances. Bound ranges retain each object's name.
        const stream=gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER,stream);
        gl.bufferData(gl.ARRAY_BUFFER,bytes,gl.STATIC_DRAW);
        const faces=gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,faces);
        const cuts=new Map();
        let indices=0;
        for(const o of D.objects){
            if(!cuts.has(o.index)){cuts.set(o.index,indices);indices+=o.indices}
        }
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,4*indices,gl.STATIC_DRAW);
        const loaded=new Set();
        for(const o of D.objects){
            o.positions=new Float32Array(bytes,o.position,3*o.vertices);
            o.faces=new Uint32Array(bytes,o.index,o.indices);
            o.normals=new Uint8Array(bytes,o.normal,4*o.vertices);
            o.poses=new Float32Array(bytes,o.model,16*(o.fixed?1:D.frames));
            o.start=4*cuts.get(o.index);
            o.vao=gl.createVertexArray();gl.bindVertexArray(o.vao);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,faces);
            if(!loaded.has(o.index)){
                gl.bufferSubData(gl.ELEMENT_ARRAY_BUFFER,o.start,o.faces);
                loaded.add(o.index);
            }
            const attrib=(n,k,offset)=>{
                gl.enableVertexAttribArray(n);
                gl.vertexAttribPointer(n,k,n?gl.UNSIGNED_BYTE:gl.FLOAT,n>0,0,offset);
            };
            attrib(0,3,o.position);attrib(1,4,o.normal);attrib(2,4,o.color);
            if(o.uv!==null){
                gl.enableVertexAttribArray(8);
                gl.vertexAttribPointer(8,2,gl.UNSIGNED_SHORT,true,0,o.uv);
            }
            o.lighting.forEach((v,i)=>attrib(i+3,4,v));
            if(this.rain&&!this.pool){
                const values=o.normals;
                for(let j=0;j<o.vertices;j++){
                    if((values[4*j+3]===182||values[4*j+3]===181)&&o.fixed){
                        const tr=o.poses,p=o.positions;
                        this.pool=true;
                        this.surface=tr[1]*p[j*3]+tr[5]*p[j*3+1]+tr[9]*p[j*3+2]+tr[13];
                        break;
                    }
                }
            }
        }
        gl.bindVertexArray(null);gl.bindBuffer(gl.ARRAY_BUFFER,null);
        gl.bindFramebuffer(gl.FRAMEBUFFER,null);
        this.blank=this.texture(gl.RGBA8,1,1,false);
        for(const [kind,unit] of [[6,1],[16,2]]){
            gl.activeTexture(gl.TEXTURE0+unit);
            const src=D.printing[kind];
            if(src){
                const [w,h]=src.size,mono=kind===6;
                const m=this.texture(mono?gl.R8:gl.RGB8,w,h,true);
                gl.bindTexture(gl.TEXTURE_2D,m);
                gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,w,h,mono?gl.RED:gl.RGB,gl.UNSIGNED_BYTE,
                    new Uint8Array(bytes,src.offset,w*h*(mono?1:3)));
                gl.generateMipmap(gl.TEXTURE_2D);
            }else gl.bindTexture(gl.TEXTURE_2D,this.blank);
        }
        gl.activeTexture(gl.TEXTURE0);
        this.current=-1;
    }
    link(name){
        const g=this.gl,p=g.createProgram();
        for(const [kind,part] of [[g.VERTEX_SHADER,"Vertex"],[g.FRAGMENT_SHADER,"Fragment"]]){
            const shader=g.createShader(kind);
            g.shaderSource(shader,"#version 300 es\n"+this.src.common+this.src[name+part]);
            g.compileShader(shader);
            if(!g.getShaderParameter(shader,g.COMPILE_STATUS))throw Error(name+" · "+g.getShaderInfoLog(shader));
            g.attachShader(p,shader);g.deleteShader(shader);
        }
        g.linkProgram(p);
        if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));
        const loc={};
        for(let i=0,n=g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i<n;i++){
            const key=g.getActiveUniform(p,i).name;
            loc[key.replace("[0]","")]=g.getUniformLocation(p,key);
        }
        return {p,loc};
    }
    texture(fmt,w,h,mips){
        const g=this.gl,t=g.createTexture();
        g.bindTexture(g.TEXTURE_2D,t);
        g.texStorage2D(g.TEXTURE_2D,mips?1+Math.floor(Math.log2(Math.max(w,h))):1,fmt,w,h);
        for(const axis of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,axis,g.CLAMP_TO_EDGE);
        g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,mips?g.LINEAR:g.NEAREST);
        g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,mips?g.LINEAR_MIPMAP_LINEAR:g.NEAREST);
        g.bindTexture(g.TEXTURE_2D,null);
        return t;
    }
    check(){
        if(this.gl.checkFramebufferStatus(this.gl.FRAMEBUFFER)!==this.gl.FRAMEBUFFER_COMPLETE)
            throw Error("Der Browser kann keinen Bildpuffer für diese Größe bereitstellen.");
    }
    target(prev,w,h){
        const g=this.gl;
        if(prev){g.deleteFramebuffer(prev.fb);g.deleteTexture(prev.tex);g.deleteRenderbuffer(prev.depth)}
        const tex=this.texture(g.RGBA8,w,h,true),depth=g.createRenderbuffer(),fb=g.createFramebuffer();
        g.bindFramebuffer(g.FRAMEBUFFER,fb);
        g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,tex,0);
        g.bindRenderbuffer(g.RENDERBUFFER,depth);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,w,h);
        g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,depth);
        this.check();
        return {tex,depth,fb,w,h};
    }
    resize(w,h){
        if(!this.frame||this.frame.w!==w||this.frame.h!==h){
            this.frame=this.target(this.frame,w,h);
            if(this.pool)this.reflection=this.target(this.reflection,Math.ceil(w*.62),Math.ceil(h*.62));
        }
    }
    time(t){
        if(this.current===t)return;
        this.current=t;
        for(const o of D.objects){
            const offset=o.fixed?0:t*16;
            o.mat=o.poses.subarray(offset,offset+16);
        }
    }
    objects(program){
        const g=this.gl;
        for(const o of D.objects){
            g.bindVertexArray(o.vao);g.uniformMatrix4fv(program.loc.model,false,o.mat);
            g.drawElements(g.TRIANGLES,o.indices,g.UNSIGNED_INT,o.start);
        }
        g.bindVertexArray(null);
    }
    setup(prog,target){
        const g=this.gl,l=prog.loc;
        g.useProgram(prog.p);
        if(l.panels && D.count)g.uniform4fv(l.panels,this.cards.subarray(16*D.count*index,16*D.count*(index+1)));
        if(l.cardCount)g.uniform1i(l.cardCount,D.count);
        if(l.viewProjection)g.uniformMatrix4fv(l.viewProjection,false,pose);
        if(l.rainProjection)g.uniformMatrix4fv(l.rainProjection,false,this.rain.projection);
        if(l.pixel)g.uniform2f(l.pixel,1/target.w,1/target.h);
        if(l.exposure)g.uniform1f(l.exposure,Math.pow(2,env.exposure+cam.ev));
        if(l.time)g.uniform1f(l.time,index/D.fps+(this.rain?.offset_s??0));
        return l;
    }
    surfaces(t,ref){
        const g=this.gl;
        g.bindFramebuffer(g.FRAMEBUFFER,t.fb);g.viewport(0,0,t.w,t.h);
        g.clearColor(...env.sky,1);g.clear(g.DEPTH_BUFFER_BIT|g.COLOR_BUFFER_BIT);
        const u=this.setup(this.shade,t);
        g.uniform1i(u.baked,!!D.rays);
        g.uniform1i(u.mirror,ref);g.uniform1f(u.surface,this.surface||0);
        g.uniform1i(u.hasMirror,this.pool&&!ref);
        g.uniform3fv(u.eye,ref?[cam.eye[0],2*this.surface-cam.eye[1],cam.eye[2]]:cam.eye);
        g.uniform4fv(u.power,this.power.subarray(index*4,index*4+4));
        g.uniform3fv(u.sun,env.sun);g.uniform3fv(u.sunlight,env.sunlight);g.uniform3fv(u.sky,env.sky);
        g.uniform3fv(u.ambient,add(env.ambient,mul(env.fill,.64)));
        let wet=this.rain?.wetness??0,fall=1;
        if(this.rain?.end){
            const stop=this.rain.end,left=stop.at_s-(this.rain.offset_s+index/D.fps);
            if(left<=0){fall=0;wet*=2**(left/stop.dry_half_life_s);}
            else if(left<stop.fade_s){const f=left/stop.fade_s;fall=f*f*(3-2*f);}
        }
        g.uniform1f(u.haze,env.haze);g.uniform1f(u.wet,wet);
        g.bindTexture(g.TEXTURE_2D,this.pool&&!ref?this.reflection.tex:this.blank);
        g.uniform1i(u.reflected,0);g.uniform1i(u.typeMap,1);g.uniform1i(u.labels,2);
        this.objects(this.shade);
        if(!ref&&this.rain&&fall>0){
            const r=this.rain,l=this.setup(this.drops,t);
            g.uniform3fv(l.eye,cam.eye);g.uniform3fv(l.span,r.size);g.uniform3fv(l.cloud,r.center);
            g.uniform3f(l.velocity,r.wind[0],-r.speed,r.wind[1]);g.uniform1f(l.season,r.seed%16381);
            g.bindTexture(g.TEXTURE_2D,this.depthTexture);g.uniform1i(l.shelter,0);
            g.enable(g.BLEND);g.blendFunc(g.SRC_ALPHA,g.ONE);g.depthMask(false);
            const count=Math.min(92000,Math.max(1,Math.round(r.size.reduce((a,b)=>a*b)*r.strength*.062)));
            g.drawArraysInstanced(g.TRIANGLE_STRIP,0,4,Math.round(count*fall));
            g.disable(g.BLEND);g.depthMask(true);
        }
        g.bindFramebuffer(g.FRAMEBUFFER,null);
        g.bindTexture(g.TEXTURE_2D,t.tex);
        g.generateMipmap(g.TEXTURE_2D);
        g.bindTexture(g.TEXTURE_2D,null);
    }
    render(){
        const g=this.gl;
        this.time(index);
        pose=view(cam);
        this.resize(canvas.width,canvas.height);
        g.enable(g.DEPTH_TEST);
        if(this.rain&&this.shadowFrame!==index){
            g.bindFramebuffer(g.FRAMEBUFFER,this.shadow);
            g.viewport(0,0,1024,1024);g.clear(g.DEPTH_BUFFER_BIT);
            this.setup(this.shelter,this.frame);this.objects(this.shelter);
            this.shadowFrame=index;
        }
        if(this.pool)this.surfaces(this.reflection,true);
        this.surfaces(this.frame,false);
        g.disable(g.DEPTH_TEST);g.viewport(0,0,canvas.width,canvas.height);
        const l=this.setup(this.post,this.frame);
        g.uniform1f(l.bloom,env.bloom);g.uniform1i(l.image,0);
        g.bindTexture(g.TEXTURE_2D,this.frame.tex);g.drawArrays(g.TRIANGLES,0,3);
        g.bindTexture(g.TEXTURE_2D,null);
        const err=g.getError();
        if(err!==g.NO_ERROR)throw Error("WebGL "+err);
    }
}

// Ray tests use the exact indexed geometry, including the matrices of moving objects.
function local(o,P,vector=false){
    const m=o.mat,x=P[0]-(vector?0:m[12]),y=P[1]-(vector?0:m[13]),z=P[2]-(vector?0:m[14]);
    return [m[0]*x+m[1]*y+m[2]*z,m[4]*x+m[5]*y+m[6]*z,m[8]*x+m[9]*y+m[10]*z];
}
function nearest(eye,dir){
    let best=8000,result=null;
    for(const o of D.objects){
        const origin=local(o,eye),ray=local(o,dir,true);
        let enter=.025,exit=best;
        for(let i=0;i<3;i++){
            if(Math.abs(ray[i])<1e-10){
                if(origin[i]<o.lo[i]||origin[i]>o.hi[i]){exit=-1;break}
            }else{
                const a=(o.lo[i]-origin[i])/ray[i],b=(o.hi[i]-origin[i])/ray[i];
                enter=Math.max(enter,Math.min(a,b));exit=Math.min(exit,Math.max(a,b));
            }
        }
        if(enter>exit+.000001)continue;
        const [dx,dy,dz]=ray,[sx,sy,sz]=origin;
        const v=o.positions,f=o.faces;
        for(let i=0;i<f.length;i+=3){
            const a=f[i]*3,b=f[i+1]*3,c=f[i+2]*3;
            const ax=v[a],ay=v[a+1],az=v[a+2];
            const x=v[b]-ax,y=v[b+1]-ay,z=v[b+2]-az;
            const X=v[c]-ax,Y=v[c+1]-ay,Z=v[c+2]-az;
            const A=dy*Z-dz*Y,B=dz*X-dx*Z,C=dx*Y-dy*X;
            const det=x*A+y*B+z*C;
            if(Math.abs(det)<1e-12)continue;
            const ux=sx-ax,uy=sy-ay,uz=sz-az;
            const u=(ux*A+uy*B+uz*C)/det;
            if(u<0||u>1)continue;
            const aa=uy*z-uz*y,bb=uz*x-ux*z,cc=ux*y-uy*x;
            const q=(dx*aa+dy*bb+dz*cc)/det;
            if(q<0||u+q>1)continue;
            const t=(X*aa+Y*bb+Z*cc)/det;
            if(t>.025&&t<best){
                // Match inspect --pixel. Pick the rigid substrate through printed overlays.
                const material=o.normals[4*f[i]+3];
                if(material===6||material===16)continue;
                best=t;
                result={id:o.id,asset:o.asset,material:D.materials[material],distance:t,xyz:add(eye,mul(dir,t))};
            }
        }
    }
    return result;
}
function clearPoint(){
    pick=null;
    $("readout").hidden=$("pin").hidden=true;
}
function sample(x,y,extend){
    play(false);
    const rect=canvas.getBoundingClientRect();
    const u=(x-rect.left)/rect.width,v=(y-rect.top)/rect.height;
    const k=Math.tan(cam.fov*rad*.5);
    const dir=unit(add(cam.fwd,add(mul(cam.right,k*(2*u-1)*aspect),mul(cam.up,k*(1-2*v)))));
    viewer.time(index);
    const hit=nearest(cam.eye,dir),prev=pick;
    clearPoint();
    if(!hit)return;
    pick=hit;
    $("pin").style.left=100*u+"%";$("pin").style.top=100*v+"%";
    $("pin").hidden=$("readout").hidden=false;
    const mode=extend&&prev?"Strecke "+decimal(norm(sub(prev.xyz,hit.xyz)),3):"Abstand "+decimal(hit.distance,3);
    $("picked").textContent=hit.id+" · "+mode+" m";
    $("finish").textContent=hit.asset+" · "+hit.material;
    $("coords").textContent="XYZ   "+triple(hit.xyz)+" m";
    $("hint").style.opacity=0;
}
function lens(){
    const a=viewer.cameras.subarray(19*index,19*(index+1)),v=i=>Array.from(a.subarray(i,i+3));
    cam={eye:v(0),fwd:v(12),right:v(6),up:v(9),fov:a[15],ev:a[16],focus:a[17],iris:a[18],distance:norm(sub(v(3),v(0)))};
}
function readCamera(){
    $("look").textContent=decimal(cam.fov,1)+"°   ·   "+decimal(cam.focus,1)+" m";
    $("eye").textContent=triple(cam.eye);
}
function mode(enable){
    if(!viewer)return;
    flight=enable;
    if(!flight)lens();
    $("lens").setAttribute("aria-pressed",String(!flight));
    $("free").setAttribute("aria-pressed",String(flight));
    clearPoint();readCamera();draw();
}
function choose(frame){
    if(!viewer)return;
    index=clamp(frame,0,D.frames-1);
    if(!flight)lens();
    clearPoint();
    const shot=D.shots.findIndex(s=>index>=s.first&&index<=s.last);
    const s=D.shots[shot];
    $("shot").textContent=pad(shot+1)+" / "+cap(s.id);
    [...$("shots").children].forEach((el,i)=>el.setAttribute("aria-current",String(shot===i)));
    $("tc").textContent=pad(Math.floor(index/(60*D.fps)))+":"+pad(Math.floor(index/D.fps)%60)+":"+pad(index%D.fps);
    $("seek").value=index;
    $("pos").style.width=(100*index/Math.max(D.frames-1,1))+"%";
    $("number").textContent="F "+pad(index,3)+" / "+pad(D.frames-1,3);
    readCamera();draw();
}
let start=0,from=0;
function play(go){
    if(!viewer)return;
    if(go){
        if(index===D.frames-1)choose(0);
        start=performance.now();from=index;
        $("hint").style.opacity=0;clearPoint();
    }
    live=go;
    $("play").querySelector("use").setAttribute("href",go?"#pauseIcon":"#playIcon");
    $("play").setAttribute("aria-label",go?"Anhalten":"Abspielen");
    $("play").title=go?"Anhalten (Leertaste)":"Abspielen (Leertaste)";
    draw();
}
function step(n){play(false);choose(index+n)}
function jump(i){
    if(!viewer||i<0||i>=D.shots.length)return;
    const s=D.shots[i];
    play(false);mode(false);
    choose(Math.round((s.first+s.last)/2));
}
function look(yaw,pitch){
    if(!flight)mode(true);
    const a=cam.fwd;
    const angle=Math.atan2(a[0],-a[2])+yaw;
    const v=clamp(Math.asin(clamp(a[1],-1,1))+pitch,-1.557,1.557);
    cam.fwd=[Math.sin(angle)*Math.cos(v),Math.sin(v),-Math.cos(angle)*Math.cos(v)];
    [cam.right,cam.up]=orientation(cam.fwd);
    clearPoint();readCamera();draw();
}
function advance(dt){
    if(!held.size)return;
    const x=Number(held.has("KeyD"))-Number(held.has("KeyA"));
    const y=Number(held.has("KeyE"))-Number(held.has("KeyQ"));
    const z=Number(held.has("KeyW"))-Number(held.has("KeyS"));
    if(!(x||y||z))return;
    if(!flight)mode(true);
    const forward=unit([cam.fwd[0],0,cam.fwd[2]]);
    const delta=add(add(mul(forward,z),mul(cross(forward,[0,1,0]),x)),[0,y,0]);
    cam.eye=add(cam.eye,mul(unit(delta),dt*(held.has("fast")?7.2:2.6)));
    clearPoint();readCamera();dirty=true;
}
function update(now){
    posted=false;
    if(!viewer)return;
    if(live){
        const next=from+Math.floor(Math.max(now-start,0)*D.fps/1000);
        if(next>=D.frames)play(false);
        if(next!==index)choose(next);
    }
    advance(Math.min(.085,Math.max(0,now-last)/1000));
    last=now;
    if(dirty){
        dirty=false;
        try{viewer.render()}catch(error){fail(error);return}
    }
    if(live||held.size)tick();
}
function resize(){
    const w=$("stage").clientWidth,h=$("stage").clientHeight;
    width=Math.max(1,Math.min(w,h*aspect));height=width/aspect;
    for(const el of [canvas,$("inside")]){
        el.style.width=width+"px";el.style.height=height+"px";
    }
    const ratio=Math.min(limit/Math.max(width,height),Math.max(devicePixelRatio,1.25));
    canvas.width=Math.max(4,Math.round(width*ratio));
    canvas.height=Math.max(4,Math.round(height*ratio));
    $("size").textContent=canvas.width+" × "+canvas.height;
    draw();
}
function exportPose(){
    play(false);
    const [right,up]=orientation(cam.fwd);
    const roll=Math.atan2(dot(cam.right,up),dot(cam.right,right))/rad;
    const spec={eye:cam.eye,aim:add(cam.eye,mul(cam.fwd,cam.distance)),fov:cam.fov,roll:roll,ev:cam.ev,focus_m:cam.focus};
    return {keys:[{t:0,...spec},{t:1,...spec}],iris_mm:cam.iris};
}
function save(){
    if(!viewer)return;
    const key=exportPose();
    const raw=JSON.stringify(key,(k,v)=>typeof v==="number"?Number(v.toFixed(7)):v,2);
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([raw+"\n"],{type:"application/json"}));
    link.download=D.id+"-F"+pad(index,5)+(D.portrait?"-hoch":"")+"-kamera.json";
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1500);
}
function manual(){
    if($("manual").open){$("manual").close();return}
    play(false);held.clear();$("manual").showModal();
}
function controls(){
    $("seek").max=D.frames-1;
    $("seek").addEventListener("input",e=>{play(false);choose(Number(e.target.value))});
    for(const [i,s] of D.shots.entries()){
        const b=document.createElement("button"),n=document.createElement("span");
        n.textContent=pad(i+1);b.append(n,cap(s.id));
        b.title="F "+s.first+" – "+s.last+(s.subject?"  ·  "+s.subject:"");
        b.onclick=()=>jump(i);$("shots").append(b);
        if(i){
            const mark=document.createElement("em");
            mark.style.left=(100*s.first/(D.frames-1))+"%";$("line").append(mark);
        }
    }
    $("free").onclick=()=>mode(true);$("lens").onclick=()=>mode(false);
    $("help").onclick=manual;$("close").onclick=manual;$("save").onclick=save;
    $("wide").onclick=async()=>{
        if(document.fullscreenElement)await document.exitFullscreen();
        else await document.documentElement.requestFullscreen();
    };
    if(!document.fullscreenEnabled)$("wide").hidden=true;
    $("play").onclick=()=>play(!live);$("prev").onclick=()=>step(-1);$("next").onclick=()=>step(1);
    for(const b of $("scale").children)b.onclick=()=>{
        limit=Number(b.dataset.px);
        for(const c of $("scale").children)c.setAttribute("aria-pressed",String(c===b));
        resize();
    };
    let drag;
    canvas.addEventListener("pointerdown",e=>{
        if(e.button!==0||drag||!viewer)return;
        canvas.focus({preventScroll:true});
        drag={id:e.pointerId,x:e.clientX,y:e.clientY,moved:false};
        canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove",e=>{
        if(!drag||drag.id!==e.pointerId)return;
        const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
        if(!drag.moved&&Math.hypot(dx,dy)<3)return;
        drag.moved=true;drag.x=e.clientX;drag.y=e.clientY;
        $("hint").style.opacity=0;
        const factor=cam.fov*rad/Math.max(90,height)*1.46;
        look(dx*factor,-dy*factor);
    });
    canvas.addEventListener("pointerup",e=>{
        if(!drag||drag.id!==e.pointerId)return;
        if(!drag.moved)sample(e.clientX,e.clientY,e.shiftKey);
        drag=null;
    });
    canvas.addEventListener("lostpointercapture",()=>drag=null);
    canvas.addEventListener("wheel",e=>{
        if(!viewer)return;
        e.preventDefault();
        if(!flight)mode(true);
        cam.fov=clamp(cam.fov*Math.exp(clamp(e.deltaY,-240,240)*.0011),5,105);
        clearPoint();readCamera();draw();
    },{passive:false});
    const movement=new Set(["KeyW","KeyS","KeyA","KeyD","KeyQ","KeyE"]);
    window.addEventListener("keydown",e=>{
        if(!viewer||e.altKey||e.ctrlKey||e.metaKey||$("manual").open)return;
        if(movement.has(e.code)){
            $("hint").style.opacity=0;
            held.add(e.code);if(e.shiftKey)held.add("fast");
            if(!e.repeat){last=performance.now();advance(.022)}
            tick();e.preventDefault();return;
        }
        if(e.key==="Shift"){if(held.size)held.add("fast");return}
        if(e.code==="Space"&&e.target.tagName==="BUTTON")return;
        if(e.code==="Space")play(!live);
        else if(e.code==="ArrowLeft")step(-1);
        else if(e.code==="ArrowRight")step(1);
        else if(e.code==="KeyK")save();
        else if(e.code==="KeyR")mode(false);
        else if(e.code==="KeyF")mode(true);
        else if(e.code==="KeyH")manual();
        else if(e.key==="Escape")clearPoint();
        else if(/^[1-9]$/.test(e.key))jump(Number(e.key)-1);
        else return;
        e.preventDefault();
    });
    window.addEventListener("keyup",e=>{
        held.delete(e.code);if(!e.shiftKey||held.size===1&&held.has("fast"))held.delete("fast");
    });
    window.addEventListener("blur",()=>{held.clear();play(false)});
    document.addEventListener("visibilitychange",()=>{if(document.hidden){held.clear();play(false)}});
    for(const [id,key] of Object.entries({rise:"KeyE",sink:"KeyQ",forward:"KeyW",back:"KeyS",left:"KeyA",right:"KeyD"})){
        const button=$(id);
        button.onpointerdown=e=>{
            button.setPointerCapture(e.pointerId);held.add(key);last=performance.now();advance(.025);tick()
        };
        button.onlostpointercapture=()=>held.delete(key);
    }
    new ResizeObserver(resize).observe($("stage"));
}
async function boot(){
    document.title=D.title+" · Meridian · Am Set";
    $("project").textContent=D.title;
    $("geometry").textContent=number(D.objects.length)+" Teile · "+number(D.triangles)+" Dreiecke";
    $("bake").textContent="3D-Probe · "+(D.rays?D.rays+" Lichtpfade pro Punkt":"Direktlicht");
    $("limitations").textContent=D.omitted.join(" ");
    const gl=canvas.getContext("webgl2",{alpha:false,antialias:false,powerPreference:"low-power",preserveDrawingBuffer:true});
    if(!gl)throw Error("Bitte WebGL 2 aktivieren oder einen anderen Browser verwenden.");
    const bytes=await expand();
    $("status").textContent="Kameras und Oberflächen werden vorbereitet …";
    viewer=new SetView(gl,bytes);
    controls();resize();choose(D.frame);
    viewer.render();
    $("wait").hidden=true;
    canvas.addEventListener("webglcontextlost",()=>fail(Error("Grafikverbindung verloren. Bitte das Set erneut öffnen.")));
    setTimeout(()=>$("hint").style.opacity=0,8000);
}
boot().catch(fail);
