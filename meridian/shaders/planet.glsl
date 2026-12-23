// All dimensions here are in planet radii. The foreground stays in metres.
// Solar irradiance, axis and cloud illumination are shared by all cameras.
#include "bolts.glsl"
uniform vec3 sun, sunlight, fillDir, ambient, fill, skyColor;
uniform float edge;
uniform bool hasPlanet;
uniform float observer, longitude, axial, cloudBias;
uniform sampler2D continents, weather, randomMap;
uniform vec3 gradient;
uniform vec3 airFlow;
uniform float fieldTime,cloudCover;
const float pi=3.14159265359;
const float invPi=.31830988618;
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}
vec2 globe(vec3 n){
    n.xy=rot(axial)*n.xy;
    return vec2(.5+atan(n.x,n.z)*(.5*invPi)+longitude,.5-asin(clamp(n.y,-1.,1.))*invPi);
}
vec3 cloudSky(vec3 d){
    if(cloudCover<=0.)return skyColor;
    vec2 k=d.xz/(.25+max(.0,d.y))-.0019*fieldTime*airFlow.xy;
    vec4 a=textureLod(randomMap,k*.089+.227,1.);
    vec4 b=textureLod(randomMap,k*.283+a.xy*.093,1.38);
    vec4 c=textureLod(randomMap,k*.63+b.xy*.094,1.72);
    float v=.56*a.x+.27*b.x+.17*c.z;
    float shade=.59+.71*smoothstep(.22,.74,v);
    return skyColor*mix(1.,shade,cloudCover);
}
vec3 sky(vec3 d){
    float cosS=dot(d,sun);
    float disc=smoothstep(.999987,.999991,cosS);
    float veil=.000043/max(1.000012-cosS,.000012);
    return cloudSky(d)+sunlight*(disc*960.+veil)*(1.-cloudCover)+gradient*pow(.5+d.y*.5,2.);
}
vec3 atmosphere(vec3 rim,float density,float mu,float daylight){
    vec3 b=vec3(.148,.406,1.);
    float scatter=.81+.28*mu*mu;
    vec3 oceanLight=vec3(.076,.263,.733)*scatter;
    vec3 through=exp(-density*b);
    vec3 diff=pow(max(vec3(.006),1.-through),vec3(.89));
    vec3 tint=mix(vec3(.941,.294,.051),vec3(.658,.931,1.3),smoothstep(.0,.13,daylight));
    return (diff*tint+oceanLight*.066*min(1.,density))*smoothstep(-.094,.193,daylight);
}
float noise1(vec2 p,float mip){return textureLod(randomMap,p,mip).x;}
float cloud(vec2 q,float l,float rough){
    vec2 shift=textureLod(randomMap,q*15.3,l*.55).yz-.5;
    float density=textureLod(weather,q+shift*.00039,l).x;
    float broad=textureLod(weather,q,3.8+l*.28).x;
    float micro=noise1(q*76.,l+.12);
    float layer=noise1(q*227.+shift*.16,l+.45);
    float x=density*1.25-broad*.14+.084*(layer-.5)+.19*(micro-.5)+cloudBias;
    return smoothstep(.079,.95,x)*(.95+.05*layer);
}
vec3 earth(vec3 ray,float lod){
    vec3 bg=sky(ray);
    if(!hasPlanet)return bg;
    float b=dot(ray,fillDir);
    if(b<=0.)return bg;
    vec3 nearest=observer*(ray*b-fillDir);
    float r2=dot(nearest,nearest);
    if(r2>1.067)return bg;
    float mu=dot(ray,sun);
    vec3 limbDir=normalize(nearest+vec3(1e-8));
    float tangential=dot(limbDir,sun);
    float height=max(0.,sqrt(r2)-1.);
    float airDepth=8.*exp(-height*635.);
    if(r2>=1.){
        float alpha=1.-exp(-airDepth*.403);
        vec3 halo=atmosphere(limbDir,airDepth,mu,tangential);
        halo+=vec3(.015,.096,.244)*exp(-height*170.)*smoothstep(-.05,.41,tangential);
        return (bg*(1.-alpha)+halo)*(1.-smoothstep(1.042,1.067,r2))+bg*smoothstep(1.042,1.067,r2);
    }
    float incidence=sqrt(1.-r2);
    vec3 n=nearest-incidence*ray;
    vec2 uv=globe(n);
    float nl=dot(n,sun);
    float bright=smoothstep(-.063,.163,nl);
    float mip=clamp(lod-.53*log2(max(.013,incidence)),0.,9.);
    vec3 terrain=textureLod(continents,uv,mip).rgb;
    float water=smoothstep(.011,.071,terrain.b-terrain.r)*(1.-smoothstep(.064,.2,terrain.g));
    vec3 land=pow(terrain,vec3(2.12))*vec3(1.02,1.035,1.01);
    land=mix(land,vec3(.0045,.0201,.0414)+land*.17,water);
    // Upper deck at 8.6 km. Trace the solar line from the ground for displaced shadows.
    vec3 top=normalize(nearest-ray*sqrt(1.00271-r2));
    vec2 deck=globe(top);
    vec2 sunward=globe(normalize(n+sun*(.00135/max(.096,nl))));
    float shadow=cloud(sunward,mip+.29,0.);
    float cl=cloud(deck,mip,0.);
    float high=textureLod(weather,deck*.996+vec2(.026,.174),mip+1.23).x;
    vec3 scatter=vec3(.018,.056,.112);
    float caustic=pow(max(0.,dot(reflect(ray,n),sun)),143.);
    vec3 ground=land*max(.025,nl)*(1.-shadow*.83);
    ground+=water*caustic*vec3(.231,.205,.152)*(.93-shadow*.85);
    vec3 ice=mix(vec3(.22,.255,.31),vec3(.88,.897,.945),
                 clamp(.184+cl*.97+.65*(cl-shadow),0.,1.));
    float cloudLit=smoothstep(-.136,.178,nl);
    vec3 lighting=sunlight*.706*mix(vec3(1.12,.472,.19),vec3(1.),smoothstep(.013,.218,nl));
    vec3 base=mix(ground*lighting,ice*lighting*max(.036,nl)*cloudLit,cl);
    base+=high*high*max(.0,nl)*.111;
    base*=bright;
    float optical=.132/(incidence+.0166);
    vec3 trans=exp(-vec3(.148,.406,1.)*optical);
    vec3 air=atmosphere(n,optical,mu,nl);
    vec3 lit=base*trans+air+scatter*(.112+.08*water)*bright;
    return .895*mix(lit,vec3(dot(lit,vec3(.2126,.7152,.0722))),.090);
}
vec3 reflectedSky(vec3 ray,float roughness){
    if(!hasPlanet)return cloudSky(ray)+gradient*pow(.5+ray.y*.5,2.)+fill*.45;
    float c=dot(ray,fillDir);
    float w=.003+.44*roughness*roughness;
    if(c<edge-w)return skyColor;
    float amount=smoothstep(edge-w,edge+w,c);
    float dist=observer*c;
    vec3 n=normalize(ray*(dist-sqrt(max(.0,dist*dist-observer*observer+1.)))-observer*fillDir);
    vec2 uv=globe(n);
    float day=smoothstep(-.08,.44,dot(sun,n));
    float cl=textureLod(weather,uv,1.9+roughness*12.).x;
    vec3 planet=mix(vec3(.046,.125,.31),vec3(.922,.969,1.),cl*cl*1.4);
    return mix(skyColor,planet*day,amount);
}
