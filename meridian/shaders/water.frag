#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "planet.glsl"
#include "panels.glsl"
#include "reflections.glsl"

uniform vec3 eye;
uniform float age,flight,duration,speed;
uniform vec2 solarSample, stratum;
uniform int reflectMode,part;
uniform vec2 downhill;
in vec3 p,n;
in vec2 meter;
in float thickness,moisture;
out vec4 outColor;

vec3 through(vec3 root,vec3 ray,float roughness){
    if(reflectMode==0)return reflectedSky(ray,roughness);
    return pathRadiance(root,ray,roughness,.67);
}
vec3 specularPanels(vec3 root, vec3 ray){
    vec3 incoming=vec3(0.);
    for(int i=0;i<cardCount;i++){
        Card c=cards[i];
        vec3 delta=c.anchor.xyz-root;
        vec3 N=normalize(cross(c.u.xyz,c.v.xyz));
        float dn=dot(ray,N);
        if(dn<=.00001)continue;
        float t=dot(delta,N)/dn;
        vec3 q=ray*t-delta;
        if(t<=0.||abs(dot(q,c.u.xyz))>.5*dot(c.u.xyz,c.u.xyz)||
            abs(dot(q,c.v.xyz))>.5*dot(c.v.xyz,c.v.xyz))continue;
        int inst;
        if(intersectAll(root,ray,true,t,inst)<0)incoming+=c.emission.rgb*beamProfile(c,ray)*specularScale(c);
    }
    return incoming;
}
void main(){
    if(moisture<.004|| (part!=0&&thickness<.000045))discard;
    vec3 V=normalize(eye-p);
    vec3 N=normalize(n);
    if(dot(V,N)<=0. && part!=0)discard;
    float film=1.;
    if(part==0){
        // Wetting front, capillary ripples around the impact point and
        // small downstream disturbances below the hydraulic cell spacing.
        vec4 grit=texture(randomMap,p.xz*4.52);
        film=smoothstep(.00017,.00087,thickness+.00053*(grit.w-.51));
        if(film<=.002){
            outColor=vec4(.003*moisture*ambient,.285*moisture);return;
        }
        float r=length(meter);
        float lag=age-flight-r/.304;
        float rings=smoothstep(0.,.11,lag)*(1.-smoothstep(duration,duration+.21,lag));
        vec2 shift=vec2(.00039*sin(43.*age),.00068*sin(61.*age));
        float detail=1.-smoothstep(.002,.009,max(length(dFdx(meter)),length(dFdy(meter))));
        vec2 direction=(meter+shift)/max(.001,r);
        float dist=r+.015*(grit.x-.5);
        float crest=sin(237.*dist-72.*age+1.6*grit.y)+.41*sin(398.*dist-135.*age);
        vec2 rip=direction*crest*(.258*exp(-r*8.2))*rings;
        float current=sin((meter.y-.172*age)*135.+31.*meter.x+8.*grit.x);
        rip+=.011*vec2(current,.45*current)*exp(-abs(meter.x)*7.)*(1.-smoothstep(duration,duration+2.,lag));
        vec2 micro=mat2(vec2(downhill.y,-downhill.x),downhill)*rip*detail;
        N=normalize(N+vec3(micro.x,0.,micro.y));
    }
    if(part==1){
        float u=age-2.*meter.y/(sqrt(speed*speed+19.62*meter.y)+speed);
        float a=meter.x;
        float tear=.046+.31*smoothstep(.04,.44,meter.y);
        vec4 ridges=texture(randomMap,vec2(cos(meter.x)*.39,u*13.7));
        N=normalize(N+tear*vec3(ridges.y-.5,1.3*sin(363.*u+3.*a)+ridges.x*2.-1.,ridges.z-.5));
        float vein=sin(a*8.+4.*cos(41.*u+2.*a)+.62*sin(109.*u));
        N=normalize(N+vec3(N.z*.17*vein,.064*vein,-N.x*.17*vein));
    }
    float nv=clamp(dot(N,V),.0001,1.);
    float F=.0204+.9796*pow(1.-nv,5.);
    float rough=part==0?mix(.24,.052,film):.068;
    vec3 R=reflect(-V,N);
    seed=hash(uint(gl_FragCoord.x)*59077u+uint(gl_FragCoord.y)*71993u);
    vec2 sample2=fract(stratum+vec2(rand(),rand()));
    vec3 ray=cosineDir(R,sample2.x*pow(rough,4.),TAU*sample2.y);
    vec3 root=p+N*.00031;
    vec3 reflected=through(root,ray,rough)+specularPanels(root,ray);
    vec3 right=normalize(cross(sun,abs(sun.z)>.96?vec3(1.,0.,0.):vec3(0.,1.,0.)));
    vec3 L=normalize(sun+solarSample.x*right+solarSample.y*cross(sun,right));
    float lobe=clamp(dot(R,L),.0,1.);
    float sunGlint=0.;
    if(lobe>.954&&dot(L,N)>0.)sunGlint=visible(root,L)*min(440.,.0018/pow(1.002-lobe,2.));
    vec3 radiance=(reflected+sunlight*sunGlint)*F;
    if(part==0){
        float ageAfter=age-flight;
        vec4 bubble=texture(randomMap,meter*21.+ageAfter*vec2(.74,-.41));
        float r=length(meter);
        float foam=(1.-smoothstep(.008,.069,r+.019*(bubble.x-.5)))*(.44+.24*sin(ageAfter*41.)+.59*bubble.y);
        foam*=smoothstep(0.,.12,ageAfter)*(1.-smoothstep(duration,duration+.22,ageAfter));
        float absorb=mix(.285*moisture,.43,film);
        float cover=mix(absorb,F+(1.-F)*absorb,film);
        float froth=foam*(.16+.54*smoothstep(.41,.70,bubble.z));
        vec3 body=(vec3(.004,.006,.007)+(ambient+skyColor*1.6)*froth)*(1.-F)*film;
        outColor=vec4(radiance*film+body,cover);
    }else if(part==3){
        float froth=.055+.23*pow(.5+.5*cos(24.*meter.x-5.*meter.y+age*38.),3.);
        vec3 mist=(skyColor+fill+ambient)*froth;
        outColor=vec4(.61*(radiance+mist),.61);
    }else{
        // Refract the view ray at entry and approximate the second interface
        // by a round column (jet) or sphere (splashes).
        vec3 inside=refract(-V,N,1./1.333);
        vec3 planar=part==1?vec3(inside.x,0.,inside.z):inside;
        vec3 rad=part==1?normalize(vec3(N.x,0.,N.z)):N;
        vec3 exitN=normalize(rad-2.*dot(rad,planar)*planar/max(.000001,dot(planar,planar)));
        // The rear wall of the aerated jet is not parallel to its entry face.
        // Use the opposite generatrix, advected with the parcel's falling speed.
        float ridges=0.;
        if(part==1){
            float u=age-2.*meter.y/(sqrt(speed*speed+19.62*meter.y)+speed);
            float a=atan(exitN.z,exitN.x);
            ridges=sin(a*15.+sin(a*4.+.98*cos(41.*u))+u*39.);
            float breakUp=smoothstep(.03,.41,meter.y);
            float slope=.18*cos(a*3.+75.*u)+breakUp*(.69*sin(230.*u+4.*a)+.45*ridges+.37*sin(115.*u));
            exitN=normalize(exitN+vec3(exitN.z*.185*ridges,slope,-exitN.x*.185*ridges));
        }
        vec3 bent=refract(inside,-exitN,1.333);
        if(dot(bent,bent)<.1){
            vec3 bounce=reflect(inside,exitN);
            vec3 nextN=normalize(exitN-2.*dot(exitN,bounce)*bounce);
            bent=refract(bounce,-nextN,1.333);
            if(dot(bent,bent)<.1)bent=bounce;
        }
        vec3 transmitted=through(p+inside*thickness,bent,.057);
        transmitted+=specularPanels(p,bent);
        vec3 light=skyColor+ambient+fill;
        // Aeration and the unresolved secondary glint on small rounded drops.
        float aeration=part==1?.008+.047*smoothstep(.06,.59,meter.y)*(.63+.27*ridges):.023;
        float sheen=part==2?.02+.95*smoothstep(.57,.98,N.y):.24*pow(1.-nv,1.8);
        if(part==1){
            float ridged=sin(21.*meter.x+sin(meter.y*83.-age*217.)*3.+meter.y*6.);
            sheen+=.14*smoothstep(.3,.565,meter.y)*pow(.5+.5*ridged,6.);
        }
        vec3 body=(1.-F)*(.96*transmitted+light*(aeration+sheen));
        body+=light*.41*pow(max(0.,bent.y),5.);
        outColor=vec4(clamp(radiance+body,vec3(0.),vec3(260.)),1.);
    }
}
