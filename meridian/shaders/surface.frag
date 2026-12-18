#version 430
layout(early_fragment_tests) in;
#include "rays.glsl"
#include "instances.glsl"
#include "planet.glsl"
#include "panels.glsl"
uniform sampler2D typeMap, labels, propLayers;
uniform sampler2DArray propBase, propORM, propNormal, propEmission;
uniform sampler2DArray propDetailBase, propDetailORM, propDetailNormal, propDetailEmission;
uniform vec3 eye;
uniform float time;
uniform vec2 solarSample;
uniform uint sampleSeed;
uniform int reflectMode,giMode,selfIndex;
uniform vec2 stratum;
uniform float capture;
uniform float pixelsPerMm;
in vec3 p, localPoint, n, tint;
in vec4 gi;
in vec2 uv, aoUV;
in float opacity;
flat in int kind;
layout(location=0) out vec4 outColor;
layout(location=1) out vec4 outDiffusion;

float propCoord(float x,float mode){
    return mode==0.?x:mode==1.?clamp(x,.00003,.99997):1.-abs(mod(x,2.)-1.);
}
vec3 fromSRGB(vec3 c){
    return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c));
}
float sat(float v){return clamp(v,0.,1.);}
float sq(float v){return v*v;}
float pow5(float v){return v*v*v*v*v;}
vec3 fresnel(vec3 f,float c){return f+(1.-f)*pow5(1.-c);}
vec2 seam(vec2 x,vec2 size,float width){
    vec2 g=abs(fract(x/size+.5)-.5)*size;
    vec2 aa=max(fwidth(x),vec2(.0001));
    return (1.-smoothstep(vec2(width*.25),width+aa,g))*min(vec2(1.),vec2(width*1.86)/aa);
}
float band(vec2 v){return max(v.x,v.y);}
float hash2(vec2 v){
    vec3 a=fract(vec3(v.xyx)*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
#include "reflections.glsl"
// Directional filament lobe. The first UV axis follows the strand. The wide,
// pigmented secondary lobe has the opposite shift to the surface reflection.
vec3 filament(vec3 T,vec3 H,vec3 a,float rough){
    float th=clamp(dot(T,H),-1.,1.);
    float sigma=max(.055,rough*.255);
    float coat=exp(-.5*sq((th-.046)/sigma));
    float inner=exp(-.5*sq((th+.095)/(sigma*1.95)));
    return (.027*coat+.075*inner*sqrt(a))/sigma;
}
// Card radiance visible to a polished clear layer. Testing the actual ray
// keeps glints aligned to the light and occluded by intervening geometry.
vec3 coatReflection(vec3 origin,vec3 dir) {
    vec3 incoming=vec3(0.);
    for(int i=0;i<cardCount;i++){
        Card c=cards[i];
        vec3 delta=c.anchor.xyz-origin;
        vec3 n=normalize(cross(c.u.xyz,c.v.xyz));
        float dn=dot(dir,n);
        if(dn<=.00001)continue;
        float t=dot(delta,n)/dn;
        vec3 q=dir*t-delta;
        if(t<=0.||abs(dot(q,c.u.xyz))>.5*dot(c.u.xyz,c.u.xyz)||
            abs(dot(q,c.v.xyz))>.5*dot(c.v.xyz,c.v.xyz))continue;
        int inst;
        if(intersectAll(origin,dir,true,t,inst)<0)incoming+=c.emission.rgb;
    }
    return incoming;
}
// Rectangular emitters are separate from visible, modelled practical lights.
vec3 directPanel(vec3 root,vec3 N,vec3 V,vec3 diffuse,vec3 f0,float alpha2,float nv,vec2 xi,int i,
                 vec3 T,float fiber,float rough,inout vec3 scattered){
    float dist;int inst;vec3 L;
    vec3 incoming=cardSample(root,i,xi,L,dist);
    float nl=dot(N,L);
    if(nl<=0.||dot(incoming,incoming)==0.||intersectAll(root,L,true,dist,inst)>=0)return vec3(0.);
    vec3 h=normalize(L+V);
    float nh=sat(dot(N,h)),hv=sat(dot(h,V));
    vec3 F=fresnel(f0,hv);
    float D=alpha2/sq(nh*nh*(alpha2-1.)+1.);
    float G=.5/max(.00001,nl*sqrt(nv*nv*(1.-alpha2)+alpha2)+nv*sqrt(nl*nl*(1.-alpha2)+alpha2));
    vec3 spec=F*D*G;
    if(fiber>0.)spec=mix(spec,filament(T,h,diffuse,rough),fiber);
    scattered+=(1.-F)*diffuse*incoming*nl;
    return ((1.-F)*diffuse+spec)*incoming*nl;
}
// Cosine-weighted irradiance. The full path mode follows two surface
// interactions in the current pose. Hybrid only corrects contact between
// separately baked objects, fading to cached illumination away from contact.
vec3 indirect(vec3 origin,vec3 norm,vec3 L,uint pixelSeed) {
    if(giMode==0||(giMode==1&&modelCount==1))return gi.rgb;
    seed=pixelSeed;
    vec2 shift=vec2(rand(),rand());
    vec2 sample2=fract(stratum+shift);
    vec3 dir=cosineDir(norm,sample2.x,TAU*sample2.y);
    vec3 value=vec3(0.),weight=vec3(1.);
    for(int k=0;k<=2;k++) {
        float t=giMode==1?3.5:640.;
        int inst;
        int j=intersectAll(origin,dir,false,t,inst);
        if(giMode==1&&(j<0||inst==selfIndex))return gi.rgb;
        if(j<0){
            value+=weight*(ambient+fill*smoothstep(edge-.012,edge+.012,dot(fillDir,dir)));
            break;
        }
        Primitive hit=faces[j];
        vec3 a=coating(hit);
        if(a.r<0.){
            if(giMode==1)return mix(gi.rgb,abs(a),.32*(1.-smoothstep(.08,1.3,t)));
            value+=weight*abs(a);break;
        }
        if(k==2)break;
        vec3 n=faceNormal(hit)*mat3(models[inst].inv);
        if(dot(n,dir)>0.)n=-n;
        origin+=t*dir+n*.00101;
        weight*=a;
        float nl=dot(n,L);
        if(nl>0.)value+=weight*sunlight*nl*visible(origin,L);
        for(int i=0;i<cardCount;i++){
            vec3 ln;float dist;int part;
            vec3 light=cardSample(origin,i,vec2(rand(),rand()),ln,dist);
            float cosine=dot(n,ln);
            if(cosine>0.&&intersectAll(origin,ln,true,dist,part)<0)value+=weight*light*cosine;
        }
        if(giMode==1){
            float w=.78*(1.-smoothstep(.08,3.5,t));
            vec3 irr=value+weight*(ambient+fill*.052);
            return mix(gi.rgb,min(irr,gi.rgb*1.56+.083),w);
        }
        if(max(weight.r,max(weight.g,weight.b))<.002)break;
        dir=cosineDir(n,rand(),rand()*TAU);
    }
    return value;
}
// A recessed instrument rail and tiny screens, seen through smoke-tinted
// glazing. Parallax is expressed in metric pane coordinates.
vec3 interior(vec2 q,float cosV,vec2 lateral) {
    vec2 a=q-.292*lateral;
    vec2 b=q-.638*lateral;
    float rail=seam(a,vec2(.036,.361),.012).y;
    float consoles=seam(b,vec2(.236,.514),.047).y;
    vec2 address=floor(b*vec2(4.237,1.945));
    float face=hash2(address);
    float lcd=consoles*(1.-seam(b,vec2(.236,.514),.043).x);
    float slit=seam(b+vec2(.077,.143),vec2(.305,.818),.024).y;
    float shutter=seam(a,vec2(.315,.12),.036).x;
    vec3 blue=vec3(.028,.136,.19);
    vec3 amber=vec3(.193,.099,.037);
    vec3 radiance=mix(blue,amber,step(.47,face))*lcd*(.18+.75*face);
    radiance+=vec3(.064,.061,.048)*slit+.008*rail;
    return radiance*(1.-.81*rail)*(1.-.88*shutter)*smoothstep(.12,.72,cosV);
}
void main(){
    if(hasMasks && kind>=32 && removed(kind-32,uv,opacity))discard;
    vec3 V=normalize(eye-p);
    vec3 N=normalize(n);
    if(dot(N,V)<0.)N=-N;
    vec3 Ng=N;
    vec3 a=pow(clamp(tint,vec3(.001),vec3(1.)),vec3(2.2));
    float rough=.431,metal=.12;
    float emit=0.;
    float cavity=1.;
    vec3 optics=vec3(0.);
    vec3 behind=vec3(0.);
    bool glass=kind==4||kind==21;
    vec2 q=vec2(dot(localPoint,vec3(.7071,.289,-.654)),dot(localPoint,vec3(-.337,.94,.156)));
    vec4 dust=texture(randomMap,q*.563);
    vec4 fine=texture(randomMap,uv*2.7+.23);
    vec4 blanket=texture(randomMap,uv*.253);
    float wear=texture(randomMap,q*.11).x;
    float micro=texture(randomMap,q*8.).z;
    float v1=fract(dot(floor(uv*8.),vec2(12.3717,6.1249)));
    vec3 du=dFdx(p),dv=dFdy(p);
    vec2 uvx=dFdx(uv),uvy=dFdy(uv);
    vec3 T=du*uvy.y-dv*uvx.y;
    if(dot(T,T)<1.e-16)T=cross(N,abs(N.x)<.8?vec3(1.,0.,0.):vec3(0.,1.,0.));
    T=normalize(T);
    vec3 B=normalize(cross(N,T));
    float patina=(dust.x-.5)*.156+(wear-.5)*.235+(fine.x-.5)*.116;
    vec2 microN=(fine.yz-.5)*.029+(dust.yz-.5)*.017;
    if(kind==1){ // turned metallic tooling
        rough=.269;metal=.86;
        float grain=texture(randomMap,uv*vec2(.22,27.)).x-.5;
        patina+=grain*.242;
        microN.x+=.048*grain;
        rough+=grain*.13;
    }else if(kind==2){ // multi-layer thermal insulation
        rough=.318;metal=.766;
        vec4 fold=texture(randomMap,uv*.72+blanket.yz*.028);
        microN=(blanket.yz-.5)*.947+(fold.yz-.5)*.422+(dust.yz-.5)*.178;
        float seamLine=band(seam(uv,vec2(.629,.87),.016));
        microN*=1.-.86*seamLine;
        patina+=(fold.w-.5)*.321-seamLine*.27;
    }else if(kind==3||kind==12){ // separate wafer, interconnect and bus bar scales
        metal=.316;
        float gap=band(seam(uv,vec2(.128,.08),.0025));
        float bar=band(seam(uv,vec2(.512,.56),.009));
        float line=seam(uv,vec2(.016,1.),.0007).x;
        a*=.814+.32*v1;
        a+=vec3(.265,.152,.064)*gap+vec3(.083,.11,.14)*line;
        a=mix(a,vec3(.339,.186,.078),bar);
        rough=.181+.174*bar;
        microN=(blanket.yz-.5)*.014;
    }else if(glass){ // glass
        rough=.094;
        metal=.202;
        a*=.335;
        microN=(dust.yz-.5)*.002;
        if(kind==21){
            vec2 lateral=vec2(dot(V,T),dot(V,B))/max(.24,dot(N,V));
            behind=interior(uv,dot(N,V),lateral);
        }
    }else if(kind==5||kind==11||kind==13||kind==14){
        rough=.284;
        metal=0.;
        emit=kind==14?35.:kind==5?8.7:1.961;
        if(kind==11){
            float blink=fract(time*.782+floor(localPoint.x*.071)*.317);
            emit=.083+21.*(1.-smoothstep(.043,.097,blink));
        }
        if(kind==13){
            float divider=seam(uv,vec2(.51,1.),.035).x;
            float blinds=seam(uv,vec2(1.,.181),.033).y;
            emit*=(.24+.88*uv.y)*(1.-.83*divider)*(1.-.32*blinds);
        }
    }else if(kind==20){
        // Physical capture, with a tiny finite switch time.
        float lock=smoothstep(.9994,1.,capture);
        rough=.21;metal=0.;
        a=mix(vec3(1.,.232,.026),vec3(.045,1.,.39),lock);
        emit=3.76+lock*1.45;
    }else if(kind==6){
        float ink=texture(typeMap,uv).r;
        if(ink<.41)discard;
        metal=.018;rough=.528;
    }else if(kind==7){
        rough=.349;metal=.61;
    }else if(kind==8||kind==15){
        // Insulated tile pattern, UVs expressed in metres.
        vec2 s=kind==8?vec2(.833,1.121):vec2(1.171,1.531);
        float boundary=band(seam(uv,s,.005));
        vec2 local=fract(uv/s);
        float variation=hash2(floor(uv/s));
        float rr=length((abs(local-.5)-.451)*s);
        float footprint=max(length(uvx),length(uvy));
        float hole=(1.-smoothstep(.009,.013+footprint,rr))*min(1.,.01/max(.0001,footprint));
        patina+=(variation-.48)*(kind==8?.159:.055)-boundary*.604-hole*.668;
        metal=kind==8?.206:.136;
        rough=kind==8?.52:.274;
        microN+=.048*(blanket.yz-.5);
    }else if(kind==9){
        float line=seam(uv,vec2(.118,.027),.0076).y;
        a*=.347+line*.935;
        metal=.66;rough=.392;
        microN.y+=line*.29;
    }else if(kind==10){metal=.09;rough=.577;}
    else if(kind==16){
        a*=pow(texture(labels,uv).rgb,vec3(2.2));
        rough=.385;
        metal=.143;
    }else if(kind==17){
        vec2 fabric=uv*vec2(1.13,.97);
        float hem=band(seam(fabric,vec2(.673,.721),.009));
        float hem2=band(seam(fabric+.018,vec2(.673,.721),.0025));
        float stitching=band(seam(fabric,vec2(.009,.009),.0014));
        microN+=(blanket.yz-.5)*.241+(fine.yz-.5)*.026;
        rough=.691;
        metal=.064;
        patina+=.124*(blanket.w-.5)-.26*hem-.12*hem2-.065*stitching;
    }else if(kind==18){
        // Removable, folded aluminium panels. A different treatment from tile.
        vec2 dims=vec2(.361,.784);
        vec2 d=fract(uv/dims);
        float border=band(seam(uv,dims,.0038));
        float inset=band(seam(uv-.012,dims,.0012));
        float fastener=length((abs(d-.5)-vec2(.44,.451))*dims);
        float px=max(length(uvx),length(uvy));
        float mask=min(1.,.0067/max(.0001,px));
        float rivet=1.-smoothstep(.0045,.0067+.38*px,fastener);
        float glint=1.-smoothstep(.003,.004+px*.27,fastener);
        patina+=.18*(hash2(floor(uv/dims))-.5)-.671*border-.296*inset-mask*(rivet*.851-glint*.44);
        metal=.43;rough=.409;
    }else if(kind==19){
        metal=.83;
        rough=.312;
        patina+=(fine.x-.5)*.271+(texture(randomMap,uv*vec2(.067,41.)).z-.5)*.29;
        microN+=.048*(fine.yz-.5);
    }
    if(kind==22){
        // Oxide-coated tape edge. Individual turns merge with distance.
        vec2 point=localPoint.xy;
        float winding=length(point);
        float px=max(1e-5,fwidth(winding));
        float lines=sin(winding*49151.5+fine.w*4.)*clamp(.00016/px,0.,1.);
        patina+=.123*lines+.103*texture(randomMap,vec2(winding*4.,.02)).x;
        rough=.41;
        metal=.316;
    }else if(kind==23){
        // Tangentially cut walnut veneer. Long latewood pores follow the grain.
        vec2 wood=(abs(N.y)>.75?localPoint.xz:abs(N.x)>.78?localPoint.yz:localPoint.yx)*vec2(.51,4.24);
        float warp=texture(randomMap,wood*vec2(.83,.27)).x;
        float g=wood.y+(warp-.5)*.069+.016*sin(wood.x*27.+wood.y*3.);
        vec4 fiber=texture(randomMap,vec2(wood.x*.37,g));
        float phase=g*112.+fiber.x*2.7;
        float bands=cos(phase)*clamp(2.4/max(.0001,fwidth(phase)),0.,1.);
        float pores=texture(randomMap,vec2(wood.x*2.36,g*7.1)).x;
        float veins=texture(randomMap,vec2(wood.x*1.7,g*1.39)).x;
        patina=.071*bands+.81*(fiber.x-.5)+.31*(pores-.5)+.39*(warp-.5)+.8*(veins-.5);
        a.b*=.92+pores*.13;
        rough=.395+patina*.086;
        metal=.024;
        microN=vec2(.0097,.049)*(fiber.yz-.5);
        microN.y+=bands*.011;
    }else if(kind==24||kind==25){
        float brush=texture(randomMap,uv*vec2(1.43,81.)).x-.5;
        float scuff=texture(randomMap,q*vec2(.83,7.)).w-.5;
        metal=kind==24?.727:.942;
        rough=(kind==24?.357:.191)+.12*brush+.087*scuff;
        patina+=.159*brush+.086*scuff;
        microN=vec2(.006*(blanket.z-.5),.084*brush+.019*scuff);
    }else if(kind==26){
        float falloff=smoothstep(.16,1.,uv.y)*(1.-.49*pow(abs(uv.x*2.-1.),3.));
        emit=.649+.603*falloff;
        a*=vec3(1.,.817+.15*falloff,.71+.24*falloff);
        metal=0.;rough=.52;
    }else if(kind==27){
        rough=.838;
        metal=.02;
        patina+=(fine.w-.5)*.54;
        microN+=(fine.yz-.5)*.61;
    }
    if(kind>=32){
        int layer=kind-32;
        vec4 params=texelFetch(propLayers,ivec2(layer,0),0);
        vec4 secondary=texelFetch(propLayers,ivec2(layer,1),0);
        optics=texelFetch(propLayers,ivec2(layer,2),0).xyz;
        bool high=secondary.w<0.;
        vec3 tc=vec3(propCoord(uv.x,params.x),propCoord(uv.y,params.y),high ? -secondary.w-1. : secondary.w);
        vec3 orm,normalMap,emission,base;
        if(high){
            base=textureGrad(propDetailBase,tc,uvx,uvy).rgb;
            orm=textureGrad(propDetailORM,tc,uvx,uvy).rgb;
            emission=textureGrad(propDetailEmission,tc,uvx,uvy).rgb;
            normalMap=textureGrad(propDetailNormal,tc,uvx,uvy).xyz;
        }else{
            base=textureGrad(propBase,tc,uvx,uvy).rgb;
            orm=textureGrad(propORM,tc,uvx,uvy).rgb;
            emission=textureGrad(propEmission,tc,uvx,uvy).rgb;
            normalMap=textureGrad(propNormal,tc,uvx,uvy).xyz;
        }
        a*=fromSRGB(base);
        if(secondary.z>0.){
            vec2 c=vec2(propCoord(aoUV.x,secondary.x),propCoord(aoUV.y,secondary.y));
            vec3 at=vec3(c,tc.z);
            vec2 dx=dFdx(aoUV),dy=dFdy(aoUV);
            cavity=high ? textureGrad(propDetailORM,at,dx,dy).x : textureGrad(propORM,at,dx,dy).x;
        }else cavity=orm.x;
        rough=orm.y;
        metal=orm.z;
        behind=fromSRGB(emission)*params.w;
        patina=0.;
        normalMap=normalMap*2.-1.;
        float det=uvx.x*uvy.y-uvy.x*uvx.y;
        vec3 tangent=(du*uvy.y-dv*uvx.y)*sign(det);
        vec3 binormal=(dv*uvx.x-du*uvy.x)*sign(det);
        if(dot(tangent,tangent)>1e-19&&dot(binormal,binormal)>1e-19){
            T=normalize(tangent); B=normalize(binormal);
            microN=params.z*normalMap.xy/max(.055,normalMap.z);
        }else{microN=vec2(0.);optics.y=0.;}
    }
    // A film of dust and minute packing marks in object space.
    a=clamp(a*(1.+patina),vec3(.001),vec3(.98));
    rough=kind<32?clamp(rough+(dust.x-.5)*.128+.076*(micro-.5),.084,.928):clamp(rough,.084,1.);
    N=normalize(N+microN.x*T+microN.y*B);
    vec3 F0=mix(vec3(glass?.077:.039),a,metal);
    float nv=max(.0004,dot(N,V));
    vec3 u=normalize(cross(sun,abs(sun.z)>.96?vec3(1.,0.,0.):vec3(0.,0.,1.)));
    vec3 L=normalize(sun+solarSample.x*u+solarSample.y*cross(sun,u));
    float nl=max(dot(N,L),0.);
    vec3 h=normalize(L+V);
    float nh=sat(dot(N,h)),hv=sat(dot(h,V));
    vec3 F=fresnel(F0,hv);
    float alpha=rough*rough;
    // A subpixel change of normal changes the half-vector fit. Integrate a
    // wider GGX lobe when the surface curves across a pixel, instead of
    // allowing a single unresolved crown or bolt to return a solar spike.
    vec3 nx=dFdx(N),ny=dFdy(N);
    float variance=min(.057,(dot(nx,nx)+dot(ny,ny))*.19);
    float alpha2=min(1.,alpha*alpha+variance);
    float D=alpha2/sq(nh*nh*(alpha2-1.)+1.);
    float G=.5/max(.00001,nl*sqrt(nv*nv*(1.-alpha2)+alpha2)+nv*sqrt(nl*nl*(1.-alpha2)+alpha2));
    // Keep the receiver offset tiny enough to respect fasteners, seams and collars.
    vec3 root=p+Ng*.00101;
    float occlusion=clamp(gi.a,0.,1.);
    float shadow=0.;
    if(nl>.001&&dot(Ng,L)>-.068)shadow=visible(root,L);
    vec3 diffuse=a*(1.-metal);
    vec3 spec=F*D*G;
    if(optics.y>0.)spec=mix(spec,filament(T,h,diffuse,rough),optics.y);
    vec3 direct=((1.-F)*diffuse+spec)*sunlight*nl*shadow;
    vec3 diffusePart=(1.-F)*diffuse*sunlight*nl*shadow;
    vec3 R=reflect(-V,N);
    float glazing=1.-rough;
    vec3 specEnv=reflectedSky(R,rough)*occlusion+gi.rgb*.37;
    float refl=clamp((.59-rough)*3.,0.,1.);
    if(reflectMode>0&&refl>.012&&emit==0.&&dot(R,Ng)>.0){
        seed=hash(uint(ivec2(gl_FragCoord.xy).x)*876427u+uint(ivec2(gl_FragCoord.xy).y)*17863u+sampleSeed);
        float radial=rough*rough*.516;
        vec3 dir=cosineDir(R,radial*radial*rand(),TAU*rand());
        vec3 rads=pathRadiance(root,dir,rough,1.);
        float weight=glass?1.:refl*mix(.286,.787,metal);
        specEnv=mix(specEnv,rads,weight);
    }
    vec3 envF=F0+(max(vec3(glazing),F0)-F0)*pow5(1.-nv);
    uint pixelSeed=hash(uint(gl_FragCoord.x)*71893u+uint(gl_FragCoord.y)*398293u);
    seed=hash(pixelSeed+975372u);
    for(int i=0;i<cardCount;i++){
        vec2 xi=fract(stratum+vec2(rand(),rand()));
        direct+=directPanel(root,N,V,diffuse,F0,alpha2,nv,xi,i,T,optics.y,rough,diffusePart);
    }
    vec3 bounce=indirect(root,Ng,L,pixelSeed);
    vec3 outLight=direct+cavity*(bounce*diffuse+envF*specEnv*(1.-.31*rough))+emit*a+behind;
    if(optics.z>0.){
        float reflectance=optics.z*(.027+.973*pow5(1.-nv));
        outLight=mix(outLight,coatReflection(p+Ng*.00014,R),reflectance);
    }
    outDiffusion=vec4(0.);
    if(optics.x>0.){
        float radius=min(128.,optics.x*pixelsPerMm*gl_FragCoord.w);
        outDiffusion=vec4(clamp(diffusePart+cavity*bounce*diffuse,0.,260.),radius);
    }
    outColor=vec4(clamp(outLight,vec3(0.),vec3(260.)),1.);
}
