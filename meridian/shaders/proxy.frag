#version 430
// A quick look at timing, colour blocking, silhouettes and direct sun.
// Alpha tests apply to the shadow map and motion channels as well.
in vec2 uv;
in vec3 world, n, tint;
in vec4 later;
in float opacity;
flat in int kind;
uniform sampler2D typeMap, plate;
uniform sampler2DArray colors, masks;
uniform sampler2DShadow shadows;
uniform mat4 lightSpace;
#include "display.glsl"
#include "panels.glsl"
uniform vec3 sun, sunlight, fill, ambient, eye;
uniform float luminosity;
uniform vec3 lowAir, highAir, airTint;
uniform float anisotropy;
uniform float gain, tag, fog;
uniform vec2 size;
uniform bool isPlate;
uniform vec4 imageData[128];  // cutoff (negative if opaque), wrap X/Y, mask layer
layout(location=0) out vec4 beauty;
layout(location=1) out vec4 motion;
layout(location=2) out vec4 surface;

float wrap(float u,float mode){
    return mode==0.?u:mode==1.?clamp(u,0.,1.):1.-abs(mod(u,2.)-1.);
}
float direct(vec3 N){
    vec3 q=(lightSpace*vec4(world,1)).xyz*.5+.5;
    if(any(greaterThan(abs(q-.5),vec3(.5))))return 1.;
    vec2 px=1./vec2(textureSize(shadows,0));
    // Normal in light clip space gives the maximum depth change across
    // the 2x2 filtered texel footprint, even with a non-square frustum.
    vec3 slope=abs(transpose(inverse(mat3(lightSpace)))*N);
    q.z-=px.x*(.12+1.32*min(18.,(slope.x+slope.y)/max(1.e-7,slope.z)));
    return .25*(texture(shadows,q+vec3(px*.51,0))+
                texture(shadows,q-vec3(px*.51,0))+
                texture(shadows,q+vec3(px*vec2(.51,-.51),0))+
                texture(shadows,q+vec3(px*vec2(-.51,.51),0)));
}
// A few stable shadow-map queries approximate the same finite air column
// as the film renderer. Neither this integration nor lighting touches guides.
vec3 air(vec3 color,vec3 ray){
    if(fog==0.)return color;
    vec3 a=(lowAir-eye)/(ray+vec3(1.e-10));
    vec3 b=(highAir-eye)/(ray+vec3(1.e-10));
    vec3 lo=min(a,b),hi=max(a,b);
    float start=max(0.,max(lo.x,max(lo.y,lo.z)));
    float stop=min(distance(eye,world),min(hi.x,min(hi.y,hi.z)));
    if(start>=stop)return color;
    float g=anisotropy;
    float phase=.25*(1.-g*g)/pow(max(.0001,1.+g*g-2.*g*dot(ray,sun)),1.5);
    float shaft=0.;
    const int steps=12;
    for(int i=0;i<steps;i++){
        vec3 p=eye+ray*mix(start,stop,(float(i)+.5)/float(steps));
        vec3 q=(lightSpace*vec4(p,1.)).xyz*.5+.5;
        shaft+=textureLod(shadows,q,0.)/float(steps);
    }
    vec3 lit=airTint*(sunlight*phase*shaft+ambient+fill*.15);
    return mix(color,lit,1.-exp(-fog*(stop-start)));
}

vec3 practicals(vec3 N,vec3 albedo){
    vec3 light=vec3(0);
    for(int i=0;i<cardCount;i++){
        Card c=cards[i];
        vec3 l=c.anchor.xyz-world;
        float d2=max(.00001,dot(l,l));
        vec3 L=l*inversesqrt(d2);
        float f=max(0.,dot(N,L))*max(0.,dot(L,normalize(cross(c.u.xyz,c.v.xyz))));
        light+=albedo*c.emission.rgb*beamProfile(c,L)*f*c.anchor.w/(d2+c.anchor.w);
    }
    return light;
}

void main(){
    if(kind==6&&texture(typeMap,uv).r<.41)discard;
    vec3 paint=max(tint,vec3(0));
    vec4 platePixel=vec4(0);
    if(isPlate){
        platePixel=textureLod(plate,uv,0.);
        if(platePixel.a<.5)discard;
    }else if(kind>=32&&kind<160){
        int i=kind-32;
        vec4 m=imageData[i];
        vec2 st=vec2(wrap(uv.x,m.y),wrap(uv.y,m.z));
        if(m.x>=0.&&textureLod(masks,vec3(st,m.w),0.).r*opacity<m.x)discard;
        paint*=texture(colors,vec3(st,i)).rgb;
    }
#ifdef SHADOW
    return;
#else
    vec3 v=normalize(eye-world);
    vec3 N=normalize(n);
    if(dot(N,v)<0.)N=-N;
    vec3 albedo=pow(paint,vec3(2.2));
    float l=max(0.,dot(N,sun));
    vec3 bounce=ambient+fill*mix(.19,.89,N.y*.5+.5)+vec3(.029,.021,.015);
    float vis=direct(N);
    float gloss=pow(max(0.,dot(N,normalize(v+sun))),36.);
    vec3 lit=albedo*(sunlight*l*vis+bounce)+sunlight*.18*gloss*vis*l;
    if(kind==29)lit+=vec3(.558,.734,.285)*.38*sqrt(albedo)*sunlight*max(0.,-dot(N,sun))*vis;
    lit+=practicals(N,albedo);
    if(kind==31)lit+=luminosity*albedo*(.78+18.6*max(0.,dot(N,v)));
    if(kind==5||kind==13||kind==14||kind==26||kind==169)lit+=luminosity*albedo*(kind==5?8.7:1.75);
    if(kind==177||kind==178){
        vec2 cell=world.xz/vec2(.43,.612);
        cell.y+=.5*mod(floor(cell.x),2.);
        vec2 gap=(.5-abs(fract(cell)-.5))/max(vec2(.001),fwidth(cell));
        lit*=.76+.24*smoothstep(.04,.66,min(gap.x,gap.y));
    }
    if(isPlate)lit=platePixel.rgb;
    vec2 shift=gl_FragCoord.xy/size-.5;
    lit=air(lit,-v)*gain*(1.-.4*dot(shift,shift));
    beauty=vec4(develop(max(lit,vec3(0))),1);
    // Interpolate the next homogeneous point with today's perspective weights.
    // Dividing in the vertex shader would be incorrect on a receding surface.
    float z=later.w;
    vec2 delta=(later.xy/max(z,.00001)*.5+.5)*size-gl_FragCoord.xy;
    motion=vec4(1./gl_FragCoord.w,delta.x,-delta.y,tag);
    surface=vec4(N,isPlate?0.:z);
#endif
}
