#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "planet.glsl"
#include "panels.glsl"
#include "reflections.glsl"
uniform float beads, seconds;

uniform vec3 eye;
uniform mat4 model;
uniform float corner, reflectance, roughness, residue;
uniform int reflectMode;
uniform vec2 extent, stratum;
uniform ivec2 wired;
in vec3 p;
in vec2 q;
out vec4 outColor;
#ifdef GLASS_SLAB
#include "slab.glsl"
#endif

// Safety glazing. Integrate the wire against the projected pixel interval.
// The unresolved grid tends towards its true coverage instead of sparkling.
float wireIntegral(float x,float duty){
    return floor(x)*duty+min(fract(x),duty);
}
float strand(float phase){
    const float duty=.036;
    float width=max(.0001,fwidth(phase));
    return (wireIntegral(phase+.5*width,duty)-wireIntegral(phase-.5*width,duty))/width;
}

// A water cap shifts the local surface normal, so its highlights travel
// with the glass rather than remaining at a fixed depth on the sensor.
vec3 beadField(vec2 coord,float px,float pitch,float seedOffset){
    vec2 grid=coord/pitch;
    vec4 r=textureLod(randomMap, floor(grid)*vec2(.73,.873)+seedOffset,0.);
    vec2 d=(fract(grid)-.5)-(r.xy-.5)*.49;
    float rad=.036+.147*r.z;
    d.y*=.87;
    float len=length(d);
    float aa=.5*px/pitch;
    float w=(1.-smoothstep(rad-aa,rad+aa+.0001,len))*smoothstep(.0,.48,beads-r.w*.77);
    return vec3(d/max(rad,.002)*w,w);
}
vec3 dripField(vec2 coord,float px){
    vec2 st=coord*vec2(13.78,4.7);
    float col=floor(st.x);
    vec4 speed=textureLod(randomMap,vec2(.091,col*.749),0.);
    st.y+=seconds*(.18+.53*speed.y)+speed.x*8.;
    vec2 pt=fract(st)-.5;
    float phase=(coord.y+.128*speed.x)*32.;
    pt.x+=.56*(speed.w-.5)+.049*sin(phase)+.013*sin(phase*4.6);
    float aa=.34*px*14.;
    float d=length(pt*vec2(1.,1.61));
    float core=1.-smoothstep(.042-aa,.051+aa,d);
    float strip=(1.-smoothstep(.003,.017+aa,abs(pt.x)))*smoothstep(.012,.06,pt.y)*(1.-smoothstep(.07,.49,pt.y));
    return vec3(pt.x*(core*14.+strip*16.),pt.y*14.*core,core+.39*strip)*beads;
}
void main(){
    vec2 d=abs(q)-extent+corner;
    float edgeDistance=length(max(d,0.))+min(max(d.x,d.y),0.)-corner;
    vec4 veil=texture(randomMap,q*.69);
    vec4 fleck=texture(randomMap,q*1.91);
#ifdef GLASS_SLAB
    float frontZ=1./gl_FragCoord.w;
    vec2 slope=vec2(dFdx(frontZ),dFdy(frontZ));
#endif
    if(edgeDistance>0.)discard;
    vec3 N=model[2].xyz;
    vec3 V=normalize(eye-p);
    if(dot(N,V)<0.)N=-N;
#ifdef GLASS_SLAB
    vec3 axis=N;
#endif
    // A film left by cleaning is strongest along the gasket. Avoid painting
    // reflections onto the backdrop. The rays stay attached to this surface.
    float film=residue*(.26+exp(103.*edgeDistance)*.74);
    float haze=film*(.019+.041*veil.x+.12*pow(max(fleck.y,0.),7.));
    N=normalize(N+mat3(model)*vec3((veil.yz-.5)*film*.010,0.));
    float wire=0.,scale=0.,dust=0.;
    if(wired.x>0){
        vec2 pitch=2.*extent/vec2(wired);
        vec2 cells=(q+extent)/pitch;
        vec2 st=fract(cells);
        vec2 gap=min(st,1.-st)*pitch;
        vec2 cell=floor(cells);
        vec4 change=textureLod(randomMap,cell*.1341+model[3].xz*.012,0.);
        vec4 run=texture(randomMap,q*vec2(.539,.049)+change.w*.042);
        vec4 deposit=texture(randomMap,q*.157+model[3].xz*.13);
        vec2 mesh=vec2(q.x+q.y,q.y-q.x)*.7071/.0127+veil.yz*.027;
        wire=1.-(1.-strand(mesh.x))*(1.-strand(mesh.y));
        float side=min(gap.x,gap.y);
        float putty=1.-smoothstep(.017,.077,side+.013*(run.x-.5));
        float calcium=1.-smoothstep(.0,.207,pitch.y*st.y+.055*(deposit.x-.5));
        float vertical=smoothstep(.48,.91,run.w+.13*fleck.w+.16*(deposit.w-.5));
        scale=clamp(.17+.49*change.x+.19*change.w+.16*(deposit.w-.5),0.,1.);
        dust=clamp(.24*vertical+.54*calcium+.38*putty+.31*deposit.w+.18*fleck.x,0.,1.);
        haze=clamp(haze+.22+.33*scale+residue*(.41*dust-.121),0.,.93);
        // Rolled sheet varies on a much longer scale than the granular finish.
        N=normalize(N+mat3(model)*vec3((deposit.yz-.5)*.064+(veil.yz-.5)*.027,0.));
    }
    vec3 drop=vec3(0.);
    if(beads>0.){
        float px=max(1e-6,max(length(dFdx(q)),length(dFdy(q))));
        vec2 st=q+extent*.315;
        drop=beadField(st,px,.0211,.71)+beadField(st,px,.00821,.31)
              +beadField(st,px,.00387,.033)+dripField(st,px);
        drop*=1.-smoothstep(.003,.021,px);
        float coverage=clamp(drop.z,0.,1.);
        haze=mix(haze,min(.63,.105+dot(drop.xy,drop.xy)),coverage);
        N=normalize(N+mat3(model)*vec3(drop.xy*1.3,0.));
    }
    float cosine=clamp(dot(N,V),0.,1.);
    float f=mix(reflectance,1.,pow(1.-cosine,5.));
    vec3 reflected=reflect(-V,N);
    seed=hash(uint(gl_FragCoord.x)*59077u+uint(gl_FragCoord.y)*71993u);
    vec2 xi=fract(stratum+vec2(rand(),rand()));
    float radius=roughness*roughness+.012*haze;
    vec3 ray=cosineDir(reflected,xi.x*radius*radius,TAU*xi.y);
    vec3 value=reflectMode!=0 ? pathRadiance(p+N*.0009,ray,roughness,.08):reflectedSky(ray,roughness);
    if(drop.z>.01){
        for(int i=0;i<cardCount;i++){
            Card c=cards[i];
            vec3 delta=c.anchor.xyz-p;
            float dist=max(.01,length(delta));
            vec3 l=delta/dist;
            float aperture=clamp(.004+c.anchor.w/(dist*dist),.001,.26);
            float highlight=smoothstep(1.-aperture,1.,dot(ray,l));
            float irradiance=max(.0,dot(l,normalize(cross(c.u.xyz,c.v.xyz))));
            int obj;
            if(highlight>0. && intersectAll(p,l,true,dist,obj)<0)
                value+=c.emission.rgb*(specularScale(c)*beamProfile(c,l)*highlight*irradiance*min(1.,drop.z)*.46);
        }
    }
    vec3 scatter=ambient+sunlight*max(dot(sun,N),0.)*.19;
    if(wired.x>0){
        float incoming=max(0.,-dot(sun,N));
        vec3 daylight=skyColor+fill+ambient+sunlight*(.087+.52*incoming);
        scatter=daylight*(1.9-.76*scale)*(1.-residue*.88*dust);
        scatter*=mix(vec3(.82,.93,.95),vec3(1.,.872,.674),dust*residue);
        value*=1.-.39*wire;
    }
    // Fresnel reflection and straight-through transmission in linear light.
    outColor=vec4(f*value+(1.-f)*haze*scatter,f+(1.-f)*haze);
#ifdef GLASS_SLAB
    if(thickness>0.)outColor=vec4(throughSlab(V,axis,value,scatter,haze,slope),1.);
#endif
    if(wired.x>0)outColor=mix(outColor,vec4(.032,.026,.018,1.),.86*wire);
}
