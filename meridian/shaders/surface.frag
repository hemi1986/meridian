#version 430
layout(early_fragment_tests) in;
#include "rays.glsl"
#include "instances.glsl"
#include "planet.glsl"
#include "panels.glsl"
#include "sparks.glsl"
#include "clouds.glsl"
#include "impressions.glsl"
uniform sampler2D typeMap, labels, propLayers;
#ifdef FABRIC_PRINTS
uniform sampler2DArray fabricPrints;
#endif
uniform sampler2DArray propBase, propORM, propNormal, propEmission;
uniform sampler2DArray propDetailBase, propDetailORM, propDetailNormal, propDetailEmission;
uniform vec3 eye;
uniform float time;
uniform vec2 solarSample;
uniform uint sampleSeed;
uniform int reflectMode,giMode,selfIndex;
flat in float luminosity;
uniform vec2 stratum;
uniform float capture;
uniform float pixelsPerMm;
in vec3 p, localPoint, n, tint;
in vec4 gi;
in vec2 uv, aoUV;
in vec2 aging;
#ifdef IMPORT_WEAR
flat in int importedFinish;
#endif
in float opacity;
flat in int kind;
layout(location=0) out vec4 outColor;
#ifdef FILM_SIGNALS
layout(location=1) out vec4 filmBounce;
layout(location=2) out vec4 filmReflection;
layout(location=3) out vec4 filmEmit;
layout(location=4) out vec4 outDiffusion;
#ifdef SPECTRAL_DIFFUSION
layout(location=5) out vec4 outSupport;
#endif
#else
layout(location=1) out vec4 outDiffusion;
#ifdef SPECTRAL_DIFFUSION
layout(location=2) out vec4 outSupport;
#endif
#endif
#ifdef SPECTRAL_DIFFUSION
vec2 encodeSurface(vec3 n){
    n/=max(1.e-12,abs(n.x)+abs(n.y)+abs(n.z));
    if(n.z<0.)n.xy=(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
    return n.xy;
}
#endif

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
#ifdef INSERTS
#include "hit_normal.glsl"
#endif
#include "reflections.glsl"
#include "industrial.glsl"
#include "coatings.glsl"
#include "aging.glsl"
#include "landscape.glsl"
#ifdef INSERTS
#include "closeups.glsl"
#endif
#ifdef LAKE_WATER
#include "waves.glsl"
#include "waterline.glsl"
in float lakeRise;
#endif
#include "wet.glsl"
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
        if(intersectAll(origin,dir,true,t,inst)<0)incoming+=c.emission.rgb*beamProfile(c,dir)*specularScale(c);
    }
    return incoming;
}
#include "glints.glsl"
vec3 directEmitter(vec3 incoming,vec3 L,vec3 N,vec3 V,vec3 diffuse,vec3 f0,float alpha2,float nv,
                 vec3 T,float fiber,float rough,float specScale,float invLight,inout vec3 scattered){
    float nl=dot(N,L);
    vec3 h=normalize(L+V);
    float nh=sat(dot(N,h)),hv=sat(dot(h,V));
    vec3 F=fresnel(f0,hv);
    float D=alpha2/sq(nh*nh*(alpha2-1.)+1.);
    float G=.5/max(.00001,nl*sqrt(nv*nv*(1.-alpha2)+alpha2)+nv*sqrt(nl*nl*(1.-alpha2)+alpha2));
    vec3 spec=F*D*G;
    if(invLight>0.){
        float pdfPi=D/(2.*(nv+sqrt(nv*nv*(1.-alpha2)+alpha2)));
        spec*=1./(1.+sq(pdfPi*invLight));
    }
    if(fiber>0.)spec=mix(spec,filament(T,h,diffuse,rough),fiber);
    scattered+=(1.-F)*diffuse*incoming*nl;
    return ((1.-F)*diffuse+spec*specScale)*incoming*nl;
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
        // Hybrid corrects only a nearer external hit. Skip the receiver's
        // acceleration structure until there is such a hit to occlude.
        int j=intersectExcept(origin,dir,false,t,inst,giMode==1?selfIndex:-1);
        // Keep the earlier instance on exact distance ties, as in intersectAll.
        if(giMode==1&&(j<0||covers(selfIndex,origin,dir,
            selfIndex<inst?uintBitsToFloat(floatBitsToUint(t)+1u):t)))return gi.rgb;
        if(j<0){
            value+=weight*(ambient+fill*smoothstep(edge-.012,edge+.012,dot(fillDir,dir)));
            break;
        }
        Primitive hit=faces[j];
        vec3 a=coating(hit);
        if(a.r<0.){
            a*=lampGain(j);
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
#ifdef GLTF_VARNISH
#include "varnish.glsl"
#endif
#ifdef TRANSLUCENCY
#include "translucency.glsl"
#endif
void main(){
    if(opticalKind(kind))discard;
    if(hasMasks && imported(kind) && removed(kind-32,uv,opacity))discard;
    vec3 V=normalize(eye-p);
    vec3 N=normalize(n);
    if(dot(N,V)<0.)N=-N;
    vec3 Ng=N;
    vec3 a=pow(clamp(tint,vec3(.001),vec3(1.)),vec3(2.2));
    float rough=.431,metal=.12;
    float emit=0.;
    float cavity=1.;
    vec3 optics=vec3(0.);
#ifdef TRANSLUCENCY
    vec4 medium=vec4(0.);
#endif
#ifdef SPECTRAL_DIFFUSION
    outSupport=vec4(0.);
    bool hasProfile=false;
#endif
#ifdef GLTF_VARNISH
    vec3 topN=Ng;
    vec2 top=vec2(0.);
#endif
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
    if((kind==HEMP||kind==SPUN)&&uvx.x*uvy.y<uvx.y*uvy.x)T=-T;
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
    }else if(kind==31){
        // The chord through the luminous gas shortens towards the edges of
        // a tube. Remove axial foreshortening. Preserve integrated radiance
        // when the glass becomes narrower than one pixel.
        float transverse=sqrt(max(.002,1.-sq(dot(V,B))));
        float chord=sat(dot(V,N)/transverse);
        float body=sqrt(max(0.,(chord*chord-.178)/.822));
        float resolved=1.-smoothstep(.24,1.04,length(fwidth(n)));
        float core=mix(.706,body,resolved);
        vec3 plasma=mix(a,a+vec3(dot(a,vec3(.051,.02,.006))),core*core);
        behind=plasma*(.78+18.6*core)*(.962+.076*dust.x);
        // Keep real unlit opaline glass and reflected practicals at gain 0.
        a=mix(vec3(.403,.407,.364),a,.28);
        rough=.119+.072*wear;metal=.024;patina*=.38;microN*=.13;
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
    }else if(kind==29){
        // A folded blade. The primary rib runs down u=.5 and the finer
        // veins branch out toward the tip. Fade ribs below pixel scale.
        float delta=abs(uv.x-.5);
        float rib=1.-smoothstep(.003,.018+fwidth(delta),delta);
        float t=uv.y*8.-delta*(2.+uv.y*1.3);
        float trace=abs(fract(t)-.5);
        float vein=(1.-smoothstep(.009,.051+fwidth(t),trace))*(1.-smoothstep(.075,.4,fwidth(t)));
        float detail=rib*(1.-smoothstep(.028,.12,fwidth(uv.x)))+.41*vein;
        rough=.486+fine.x*.181;
        metal=0.;
        a*=vec3(1.+.081*detail,1.,1.-.17*detail);
        patina+=.39*detail+.177*(fine.z-.5);
        microN+=vec2(.073*detail*sign(uv.x-.5),0.);
    }else if(kind==30){
        // Bark follows the local circumference and axial distance in metres.
        vec2 bark=uv*vec2(.41,.069);
        vec4 groove=texture(randomMap,bark+vec2(.009*dust.x,0.));
        vec4 split=texture(randomMap,bark*vec2(4.3,1.74)+.031*groove.yz);
        float crack=1.-smoothstep(.037,.187,abs(groove.x-.14));
        rough=.879;metal=0.;
        microN+=vec2(.368*(groove.y-.5)+.19*(split.x-.5),.101*(split.z-.5));
        patina+=(groove.w-.5)*.61+.28*(split.z-.5)-.55*crack;
    }
    float water=0.;
    float clearLayer=0.;
#ifdef FABRIC
    float clothThrough=0.;
    if(kind==226){
        int info=int(localPoint.z+.5);
        float weight=float(info/32)*.5;
#ifdef FABRIC_PRINTS
        int layer=info%32;
        if(layer>0)a=pow(textureGrad(fabricPrints,vec3(uv,layer-1),uvx,uvy).rgb,vec3(2.2));
#endif
        // Distances to the two hem pairs are measured on the unstrained pattern in metres.
        float edge=min(localPoint.x,localPoint.y);
        float footprint=max(.0001,fwidth(edge));
        float width=uv.x<.49?.026:.014;
        if(localPoint.y<localPoint.x)width=.014;
        float doubled=1.-smoothstep(width-footprint,width+footprint,edge);
        float hem=1.-smoothstep(.00041,.0016+footprint,abs(edge-width));
        float line=1.-smoothstep(.00032,.00073+footprint,abs(edge-width+.0033));
        vec2 st=uv*vec2(1.47,1.);
        float px=max(length(uvx),length(uvy));
        vec2 frequency=vec2(1450,984)*mix(1.53,.81,weight);
        vec2 grid=sin(6.283185*frequency*st);
        float warp=grid.x*grid.y*(1.-smoothstep(.0001,.00051,px));
        float stitches=(.62+.38*cos(6.283185*(localPoint.y<localPoint.x?st.x:st.y)*190.))*line;
        vec4 yarn=textureGrad(randomMap,st*vec2(.8,17.),uvx*vec2(.8,17.),uvy*vec2(.8,17.));
        float grain=(fine.x-.5)*.24+(yarn.z-.5)*.24+(blanket.y-.5)*.21;
        patina=grain+.103*warp-.16*doubled-.47*hem+.34*stitches;
        microN=(fine.yz-.5)*.091+(yarn.yz-.5)*.055+vec2(.062,-.035)*warp;
        microN+=vec2(.16,.095)*hem*sign(edge-width);
        metal=0.;rough=.54+.29*weight+.06*grain;
        optics.y=.35-.22*weight;
        clothThrough=mix(.56,.14,weight)*(1.-.56*doubled);
    }else
#endif
#ifdef INSERTS
    if(kind>=JOINERY&&kind<=SHAVED_WOOD){
        insertFinish(a,N,rough,metal,microN,patina,cavity,clearLayer,water);
    }else
#endif
    if(kind==227 || kind==228 || kind==229){
        // Crowd UVs follow the cut or the face, independent of skeletal motion.
        // Let the woven nap and the hair pick up separate grazing highlights.
        vec2 stretch=kind==229 ? vec2(17.,.62) : vec2(1.7,3.8);
        vec4 fibre=textureGrad(randomMap,uv*stretch,uvx*stretch,uvy*stretch);
        metal=0.;
        rough=(kind==227 ? .59 : kind==228 ? .78 : .49)+.11*(fibre.x-.5);
        patina=(kind==227 ? .07 : .22)*(fibre.z-.5);
        microN=(fibre.yw-.5)*(kind==227 ? .035 : .105);
        optics.y=kind==229 ? .43 : kind==228 ? .15 : 0.;
    }else if(kind>=CEDAR){
        landscapeFinish(a,N,rough,metal,microN,patina,cavity,water);
    }else if(kind==SEALER){
        sealedFloor(a, N, rough, metal, microN, patina, cavity, clearLayer);
    }else if(kind>=LACQUER){
        formedFinish(a, N, rough, metal, microN, patina, cavity, clearLayer);
    }else if(kind>=160){
        workshop(a, N, V, rough, metal, microN, patina, cavity, emit, water);
    }
    if(kind>=160 && aging.y>0.) ageFinish(kind,a,N,rough,metal,clearLayer,cavity);
    if(aging.y<-.5){
        // All patterns live in metric coordinates. Grime follows shelter,
        // floor contact and runoff, independent of cracks and missing tiles.
        float soil=clamp(-1.-aging.y,0.,1.);
        float clean=1.-smoothstep(.0,.28,soil);
        float flatness=smoothstep(.35,.9,Ng.y);
        float shelter=1.-smoothstep(.05,.70,gi.a);
        float skirting=(1.-smoothstep(.015,.6,p.y))*(1.-flatness);
        vec2 st=mix(vec2(localPoint.x+.73*localPoint.z,localPoint.y),localPoint.xz,flatness);
        vec4 field=texture(randomMap,st*.157+.024*dust.xy);
        vec4 dirt=texture(randomMap,st*1.14+.073*field.zw);
        vec4 grains=texture(randomMap,st*13.4+.12*dirt.yz);
        float drip=(1.-flatness)*texture(randomMap,st*vec2(4.5,.18)+.017*dirt.rg).b;
        float bands=.41*field.g+.36*dirt.x+.16*grains.b+.07*micro;
        float damp=smoothstep(.64,.82,bands+.11*drip+.17*skirting+.12*shelter);
        float dusting=smoothstep(.50,.84,.42*field.y+.28*dirt.a+.16*grains.g+.20*shelter+.049*flatness);
        float strength=smoothstep(.12,1.,soil);
        vec3 original=pow(clamp(tint,vec3(.001),vec3(1.)),vec3(2.2));
        a=mix(a,original,clean*((kind==LIME||kind==STONEWARE)?.81:.36));
        patina*=1.-.67*clean;
        cavity=mix(cavity,1.,.45*clean);
        a*=1.-strength*(.67*damp+.17*skirting);
        float powder=strength*dusting*(.17+.28*flatness+.23*shelter);
        a=mix(a,vec3(.234,.185,.126)*(.28+.82*dirt.g),powder);
        rough=mix(rough,.88,clamp(powder+strength*.41*damp,0.,.9));
        clearLayer*=1.-powder;
        metal*=1.-powder;
    }
    if(imported(kind)){
        int layer=kind-32;
        vec4 params=texelFetch(propLayers,ivec2(layer,0),0);
        vec4 secondary=texelFetch(propLayers,ivec2(layer,1),0);
        vec4 appearance=texelFetch(propLayers,ivec2(layer,2),0);
        optics=appearance.xyz;
#ifdef TRANSLUCENCY
        medium=texelFetch(propLayers,ivec2(layer,4),0);
#endif
#ifdef SPECTRAL_DIFFUSION
        hasProfile=appearance.w>.5;
#endif
        bool high=secondary.w<0.;
        vec3 tc=vec3(propCoord(uv.x,params.x),propCoord(uv.y,params.y),high ? -secondary.w-1. : secondary.w);
        vec4 weave=texelFetch(propLayers,ivec2(layer,5),0);
        vec2 clothUV=weave.xy*uv+weave.zw;
        vec3 normalTC=vec3(propCoord(clothUV.x,params.x),propCoord(clothUV.y,params.y),tc.z);
        vec4 colorTex,ormTex,emitTex,normalTex;
        if(high){
            colorTex=textureGrad(propDetailBase,tc,uvx,uvy);
            ormTex=textureGrad(propDetailORM,tc,uvx,uvy);
            emitTex=textureGrad(propDetailEmission,tc,uvx,uvy);
            normalTex=textureGrad(propDetailNormal,normalTC,uvx*weave.xy,uvy*weave.xy);
        }else{
            colorTex=textureGrad(propBase,tc,uvx,uvy);
            ormTex=textureGrad(propORM,tc,uvx,uvy);
            emitTex=textureGrad(propEmission,tc,uvx,uvy);
            normalTex=textureGrad(propNormal,normalTC,uvx*weave.xy,uvy*weave.xy);
        }
        vec3 orm=ormTex.rgb,normalMap=normalTex.rgb,emission=emitTex.rgb;
        a*=fromSRGB(colorTex.rgb);
#ifdef GLTF_VARNISH
        vec4 varnish=texelFetch(propLayers,ivec2(layer,3),0);
        top=varnish.xy;
        if(varnish.w>.5)top*=vec2(colorTex.a,ormTex.a);
#endif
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
#ifdef GLTF_VARNISH
            if(top.x>0. && varnish.z!=0.){
                vec2 m=clamp((vec2(normalTex.a,emitTex.a)*255.-128.)/127.,-1.,1.);
                float height=sqrt(max(.0001,1.-dot(m,m)));
                topN=normalize(height*Ng+varnish.z*(m.x*T+m.y*B));
                if(dot(V,topN)<0.)topN=Ng;
            }
#endif
        }else{microN=vec2(0.);optics.y=0.;}
#ifdef IMPORT_WEAR
        if(importedFinish!=0){
            // Resolve mixed materials from the sampled ORM, then weather the
            // authored base and both clearcoat paths in place.
            int finish=importedFinish==DIAL?(metal>.55?STEELWORK:PHENOLIC):importedFinish;
            float retention=1.;
            ageFinish(finish,a,N,rough,metal,retention,cavity);
            optics.z*=retention;
#ifdef GLTF_VARNISH
            top.x*=retention;
#endif
        }
#endif
    }
    emit*=luminosity;
    behind*=luminosity;
    // A film of dust and minute packing marks in object space.
    a=clamp(a*(1.+patina),vec3(.001),vec3(.98));
    rough=kind<32?clamp(rough+(dust.x-.5)*.128+.076*(micro-.5),.084,.928):clamp(rough,.084,1.);
    N=normalize(N+microN.x*T+microN.y*B);
    if(kind==IGUSA){
        T=normalize(B-N*dot(N,B));
        optics.y=.23;
    }
    if(kind==HEMP||kind==SPUN){
        // Yarn tangent, one cross-section in five pitches.
        vec3 yarn=B+.2697*T;
        T=normalize(yarn-N*dot(N,yarn));
        optics.y=.29;
    }
#ifdef LAKE_WATER
    if(kind==LAKE){
        vec3 slopes=waveSlope(p.xz,fieldTime,uv,airFlow.xy,du.xz,dv.xz);
        alongEdge(p-vec3(0.,lakeRise,0.),du.xz,dv.xz,fieldTime,uv,slopes.xy,a);
        vec3 waveNormal=normalize(vec3(-slopes.x,1.,-slopes.y));
        N=dot(waveNormal,V)>=0.?waveNormal:Ng;
        // The roughness parameter is the square root of the microfacet width.
        rough=pow(.0000014+.125*slopes.z,.25);
    }
#endif
#ifdef RAIN
    coatRain(a,Ng,N,rough,metal,water,max(length(du),length(dv)));
#endif
#ifdef IMPRESSIONS
    // A wet deposit coats the existing substrate. Keep its relief and the
    // stronger of rain, old standing water and newly transferred moisture.
    float depositedWater=deposited(p,Ng,du,dv)*clamp(.91+(micro-.45)*.34,.66,1.);
    float added=max(0.,depositedWater-water);
    if(added>0.){
        a*=mix(vec3(1.),vec3(.46,.51,.56),added*(1.-metal*.9));
        rough=mix(rough,min(rough,.126+.075*dust.x),added);
        N=normalize(mix(N,Ng,.52*added));
        water=depositedWater;
    }
#endif
    vec3 F0=mix(vec3(glass?.077:.039),a,metal);
    if(kind==227)F0=vec3(.027);
    if(water>0.)F0=mix(F0,vec3(.0204),water);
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
#ifdef LAKE_WATER
    // Secondary visibility uses the still plane. A trough must never reflect
    // the underside of that same plane or shadow itself against it.
    if(kind==LAKE)root.y-=min(0.,lakeRise);
#endif
    float occlusion=clamp(gi.a,0.,1.);
    float shadow=0.;
    filterRay(1024.);
    if(nl>.001&&dot(Ng,L)>-.068)shadow=visible(root,L);
    vec3 filteredSun=sunlight*lightFilter;
    filterRay(0.);
    if(shadow>0.)shadow*=lightThrough(root,L,1.e8);
    vec3 diffuse=a*(1.-metal);
#ifdef INSERTS
    vec3 vesselBounce=vec3(0.),vesselSun=vec3(0.);
    if(kind==DRINK){
        mat3 orientation=vesselSpace(du,dv,dFdx(localPoint),dFdy(localPoint));
        vesselSun=insideVessel(V,N,Ng,L,orientation,diffuse,vesselBounce);
    }
#endif
    float pigment=clearLayer*(kind==LACQUER?.061:.027);
    vec3 baseDiffuse=diffuse;
    diffuse*=1.-pigment;
#ifdef TRANSLUCENCY
    vec3 throughWeight=vec3(0.),front=Ng;
    bool translucent=medium.w>0.&&metal<1.;
    if(translucent){
        // Use the physical triangle slope for the ray side, not a normal
        // map that can put the light on the wrong side of a thin object.
        vec3 face=cross(du,dv);
        if(dot(face,face)>1.e-32)front=normalize(face)*sign(dot(face,V));
        vec3 share=medium.w*vec3(greaterThan(medium.xyz,vec3(0.)));
        throughWeight=share*diffuse*(.961*(1.-pow5(1.-clamp(dot(front,V),0.,1.))));
        diffuse*=1.-share;
    }
#endif
    vec3 spec=F*D*G;
    if(optics.y>0.)spec=mix(spec,filament(T,h,diffuse,rough),optics.y);
    vec3 direct=((1.-F)*diffuse+spec)*filteredSun*nl*shadow;
    vec3 diffusePart=(1.-F)*diffuse*filteredSun*nl*shadow;
#ifdef FABRIC
    if(kind==226){
        // Trace the incident light from the back of this sheet so a folded
        // panel still shadows itself. Grazing fibres catch a narrow rim.
        float back=max(0.,-dot(Ng,L));
        if(back>.001){
            vec3 exitPoint=p-Ng*.00079+L*.00027;
            float visibility=visible(exitPoint,L)*lightThrough(exitPoint,L,1.e8);
            direct+=sunlight*visibility*back*clothThrough*pow(a,vec3(.76));
        }
        direct+=filteredSun*shadow*nl*pow5(1.-nv)*.17*sqrt(a);
    }
#endif
#ifdef INSERTS
    if(kind==DRINK)direct+=vesselSun;
#endif
#ifdef TRANSLUCENCY
    if(translucent){
        vec3 light=transmittedLight(p,front,L,1024.,sunlight,medium.xyz,throughWeight);
        direct+=light;
        diffusePart+=light;
    }
#endif
    if(pigment>0.&&shadow>0.)direct+=filteredSun*shadow*baseLobe(N,V,L,baseDiffuse,pigment,rough);
    if((kind==29||kind==CANOPY||kind==WASHI) && dot(Ng,L)<-.001){
        // Sunlight transmitted through one blade. Probe the opposite
        // hemisphere for surrounding leaves instead of lighting the shadow.
        vec3 exitPoint=p-Ng*.00061+L*.00022;
        float back=max(0.,-dot(N,L))*visible(exitPoint,L);
        vec3 trans=kind==WASHI?vec3(.273,.267,.249)*a:vec3(.558,.734,.285)*sqrt(a)*.38;
        direct+=trans*sunlight*lightThrough(exitPoint,L,1.e8)*back;
    }
    vec3 R=reflect(-V,N);
    float glazing=1.-rough;
    vec3 specEnv=reflectedSky(R,rough)*occlusion+gi.rgb*.37;
    float refl=clamp((.59-rough)*3.,0.,1.);
    float film=0.;
#ifdef RAIN
    if(reflectMode>0)film=water*(1.-smoothstep(.14,.37,rough));
#elif defined(IMPRESSIONS)
    if(reflectMode>0)film=depositedWater*(1.-smoothstep(.14,.37,rough));
#endif
#ifdef LAKE_WATER
    if(kind==LAKE&&reflectMode>0)film=1.;
#endif
#ifdef INSERTS
    if((kind==JOINERY||kind==DRINK)&&reflectMode>0)film=water*(1.-smoothstep(.14,.37,rough));
#endif
    // Integrate small reflections of rectangular light sources along the
    // same ray as the surroundings. Cross-fade out the direct estimator.
    if(reflectMode>0&&clearLayer>0.)film=max(film,clearLayer*(1.-smoothstep(.118,.237,rough)));
    if(reflectMode>0&&refl>.012&&emit==0.&&dot(R,Ng)>.0){
        seed=hash(uint(ivec2(gl_FragCoord.xy).x)*876427u+uint(ivec2(gl_FragCoord.xy).y)*17863u+sampleSeed);
        float radial=rough*rough*.516;
        vec3 dir=cosineDir(R,radial*radial*rand(),TAU*rand());
        vec3 rads=pathRadiance(root,dir,rough,1.);
        // On smooth water, sample the emitter through the specular lobe
        // rather than hoping that an area sample strikes a very narrow peak.
        if(film>0.)rads+=film*coatReflection(root,dir);
        float weight=glass?1.:refl*mix(.286,.787,metal);
        if(water>0.)weight=mix(weight,1.,water);
        if(clearLayer>0.)weight=mix(weight,refl*.91,clearLayer);
        specEnv=mix(specEnv,rads,weight);
    }
    vec3 envF=F0+(max(vec3(glazing),F0)-F0)*pow5(1.-nv);
    uint pixelSeed=hash(uint(gl_FragCoord.x)*71893u+uint(gl_FragCoord.y)*398293u);
    bool useLobe=cardCount>0&&rough<.54&&optics.y==0.&&film<1.&&nv>.001;
    Glint lobe;
    if(useLobe){
        seed=hash(pixelSeed+472431u);
        lobe=microfacet(N,V,F0,nv,alpha2,fract(stratum.yx+vec2(rand(),rand())));
    }
    seed=hash(pixelSeed+975372u);
    for(int i=0;i<cardCount;i++){
        vec2 xi=fract(stratum+vec2(rand(),rand()));
        float dist,areaWeight;int inst;vec3 ln;
        vec3 incoming=cardDraw(root,i,xi,ln,dist,areaWeight);
#ifdef TRANSLUCENCY
        if(translucent){
            vec3 ray;float lengthToLight,pdf;
            vec3 light=cardDraw(p,i,xi,ray,lengthToLight,pdf);
            vec3 back=transmittedLight(p,front,ray,lengthToLight,light,medium.xyz,throughWeight);
            direct+=back;
            diffusePart+=back;
        }
#endif
        float scale=(1.-film)*specularScale(cards[i]);
        vec3 offset=cards[i].anchor.xyz-root;
        bool combine=useLobe&&scale>0.&&areaWeight!=0.&&cards[i].anchor.w>.25*alpha2*dot(offset,offset);
        if(combine&&dot(lobe.dir,N)>0.)direct+=scale*cardGlint(cards[i],root,lobe,areaWeight);
        filterRay(dist);
        if(dot(N,ln)<=0.||dot(incoming,incoming)==0.||intersectAll(root,ln,true,dist,inst)>=0)continue;
        incoming*=lightFilter;
        incoming*=lightThrough(root,ln,dist);
        if(pigment>0.)direct+=incoming*specularScale(cards[i])*baseLobe(N,V,ln,baseDiffuse,pigment,rough);
        direct+=directEmitter(incoming,ln,N,V,diffuse,F0,alpha2,nv,T,optics.y,rough,scale,
                              combine?abs(areaWeight):0.,diffusePart);
    }
    filterRay(0.);
    for(int i=0;i<sparkCount;i++){
        vec3 ln;float dist,spread;int inst;
        vec3 flux=sparkSample(i,root,ln,dist,spread);
#ifdef TRANSLUCENCY
        if(translucent){
            vec3 ray;float lengthToLight,width;
            vec3 light=sparkSample(i,p,ray,lengthToLight,width);
            vec3 back=transmittedLight(p,front,ray,lengthToLight,light,medium.xyz,throughWeight);
            direct+=back;
            diffusePart+=back;
        }
#endif
        if(dot(N,ln)<=0.||intersectAll(root,ln,true,dist,inst)>=0)continue;
        flux*=lightThrough(root,ln,dist);
        direct+=directEmitter(flux,ln,N,V,diffuse,F0,min(1.,alpha2+.39*spread),nv,T,optics.y,rough,1.,0.,diffusePart);
    }
    vec3 bounce=indirect(root,Ng,L,pixelSeed);
#ifdef INSERTS
    if(kind==DRINK)diffuse+=vesselBounce;
#endif
    vec3 outLight=direct+cavity*(bounce*diffuse+envF*specEnv*(1.-.31*rough))+emit*a+behind;
    vec3 clearLight=vec3(0.);
    float coatShare=0.;
    if(optics.z>0.){
        coatShare=optics.z*(.027+.973*pow5(1.-nv));
        clearLight=coatReflection(p+Ng*.00014,R);
        outLight=mix(outLight,clearLight,coatShare);
    }
#ifdef GLTF_VARNISH
    vec3 tx=dFdx(topN),ty=dFdy(topN);
    float topVariance=min(.057,(dot(tx,tx)+dot(ty,ty))*.19);
    if(top.x>0.){
        float topView=clamp(dot(topN,V),.0004,1.);
        coatShare=top.x*(.04+.96*pow5(1.-topView));
        clearLight=topCoat(root,Ng,topN,V,L,topView,top.y,topVariance,pixelSeed,occlusion);
        outLight=mix(outLight,clearLight,coatShare);
    }
#endif
    outDiffusion=vec4(0.);
    if(optics.x>0.){
        float radius=min(128.,optics.x*pixelsPerMm*gl_FragCoord.w);
        vec3 subsurface=diffusePart+cavity*bounce*diffuse;
#ifdef GLTF_VARNISH
        if(top.x>0.)subsurface*=1.-coatShare;
#endif
#ifdef SPECTRAL_DIFFUSION
        if(hasProfile){
            // Preserve full metric depth even when sub-millimetre material
            // radii fall well below half float precision in camera space.
            outSupport=vec4(encodeSurface(Ng),1./gl_FragCoord.w,float(1+selfIndex*128+kind-32));
            radius=-1.;
        }
#endif
        outDiffusion=vec4(clamp(subsurface,0.,260.),radius);
    }
    outColor=vec4(clamp(outLight,vec3(0.),vec3(260.)),1.);
#ifdef FILM_SIGNALS
    // At peaks apportion the renderer's clamp to the same component colours.
    // The remaining direct layer includes direct specular. Diffusion is a later signed change.
    vec3 scaleLight=min(vec3(1.),vec3(260.)/max(outLight,vec3(.001)));
    vec3 gain=(1.-coatShare)*scaleLight;
    filmBounce=vec4(gain*cavity*bounce*diffuse,1.);
    filmReflection=vec4(gain*cavity*envF*specEnv*(1.-.31*rough)+scaleLight*coatShare*clearLight,1.);
    filmEmit=vec4(gain*(emit*a+behind),1.);
#endif
}
