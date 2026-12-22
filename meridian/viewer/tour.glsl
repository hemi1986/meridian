// @stage common
precision highp float;
precision highp int;
precision highp sampler2D;

uniform mat4 viewProjection, rainProjection;
uniform vec3 eye, sky;
uniform vec2 pixel;
uniform float time, surface, exposure;
uniform bool mirror;
uniform int cardCount;
uniform vec4 panels[64];

float hash(vec2 p){
    vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float noise(vec2 p){
    vec2 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),
               mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.)),f.x),f.y);
}
vec3 film(vec3 x){
    x=max(vec3(0.),x*exposure);
    return pow(clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.),vec3(.45455));
}

// @stage depthVertex
layout(location=0) in vec3 position;
uniform mat4 model;
void main(){
    gl_Position=rainProjection*model*vec4(position,1.);
}
// @stage depthFragment
void main(){}

// @stage surfaceVertex
layout(location=0) in vec3 position;
layout(location=1) in vec4 normal;
layout(location=2) in vec4 color;
layout(location=3) in vec4 mainLight;
layout(location=4) in vec4 level1;
layout(location=5) in vec4 level2;
layout(location=6) in vec4 level3;
layout(location=7) in vec4 level4;
layout(location=8) in vec2 coordinates;
out vec2 uv;
uniform mat4 model;
uniform vec4 power;
uniform bool baked;
uniform vec3 ambient;
out vec3 P,N,base,point;
out vec4 GI;
flat out int kind;
flat out float gain;
vec3 linearLight(vec3 u){return (exp2(10.*u)-1.)/16.;}
void main(){
    P=(model*vec4(position,1.)).xyz;
    point=position;
    uv=coordinates;
    N=mat3(model)*(normal.xyz*2.-1.);
    kind=int(normal.w*255.+.5);
    base=color.rgb*color.rgb;
    int circuit=int(color.a*255.+.5);
    gain=circuit>0?power[clamp(circuit-1,0,3)]:1.;
    if(baked){
        vec3 light=linearLight(mainLight.rgb);
        light+=linearLight(level1.rgb)*power.x+linearLight(level2.rgb)*power.y;
        light+=linearLight(level3.rgb)*power.z+linearLight(level4.rgb)*power.w;
        GI=vec4(light,mainLight.a);
    }else GI=vec4(ambient,.8);
    vec3 proj=P;
    if(mirror)proj.y=2.*surface-proj.y;
    gl_Position=viewProjection*vec4(proj,1.);
    if(kind==6||kind==16)gl_Position.z-=.0000008*gl_Position.w;
}

// @stage surfaceFragment
in vec3 P,N,base,point;
in vec2 uv;
uniform sampler2D typeMap, labels;
in vec4 GI;
flat in int kind;
flat in float gain;
uniform vec3 sun, sunlight;
uniform float haze, wet;
uniform sampler2D reflected;
uniform bool hasMirror;
out vec4 outColor;
void main(){
    if(mirror && (P.y<surface+.025 || kind==181 || kind==182))discard;
    vec3 V=normalize(eye-P), n=normalize(N);
    if(dot(V,n)<0.)n=-n;
    vec2 q=vec2(dot(point,vec3(.76,.44,-.58)),dot(point,vec3(-.25,.78,.51)));
    float wear=noise(2.4*q),grime=noise(27.5*q),grit=noise(q*271.);
    vec3 a=base*max(.18,1.+.22*(grit-.5)+.22*(wear-.5)+.16*(grime-.5));
    if(kind==6){
        float mark=texture(typeMap,uv).r;
        if(mark<.405)discard;
    }else if(kind==16)a*=pow(texture(labels,uv).rgb,vec3(2.2));
    float gloss=.25,metal=.035,emit=0.;
    bool road=kind==181||kind==182;
    bool water=kind==182;
    if(kind==4||kind==21){gloss=.91;metal=.22;a*=.72;}
    if(kind==1||kind==23||kind==24||kind==25||kind==162||kind==163||kind==164||kind==173){
        metal=kind==25?.85:.57;
        gloss=kind==25?.85:.46;
        a*=.78+.17*grime;
    }
    if(kind==161||kind==165||kind==180||kind==183){gloss=kind==183?.72:.46;metal=.10;}
    if(kind==184||kind==185||kind==189){gloss=kind==189?.51:.83;metal=.047;a*=.91+.14*grime;}
    if(kind==186){gloss=.87;metal=.9;a*=.79+.24*grime;}
    if(kind==187){gloss=.39;metal=.007;a*=.78+.29*grime;}
    if(kind==192){gloss=.23;a*=.86+.25*wear;}
    if(kind==188||kind==190||kind==191){gloss=kind==191?.4:.17;a*=.81+.27*wear;}
    if(kind==166||kind==167||kind==172||kind==30){metal=.008;gloss=.06;a*=.71+.46*wear;}
    if(kind==31){
        emit=gain*(.78+18.6*max(0.,dot(n,V)));
        gloss=.894;
        if(gain<.001)a=mix(vec3(.4,.4,.36),a,.28);
    }
    if(kind==5||kind==11||kind==13||kind==14||kind==169){
        emit=gain*(kind==14?29.:kind==5?8.7:2.);
        if(gain<.001)a*=.18;
    }
    float basin=0.;
    vec2 ripple=vec2(0.);
    if(road){
        vec2 st=point.xz;
        basin=water?1.:wet*(.21+.53*smoothstep(.35,.76,noise(st*.39)+.13*(grime-.5)));
        float speed=time*1.12;
        ripple=vec2(noise(st*9.+speed),noise(st*13.-speed))-.5;
        ripple+=.54*(vec2(grime,grit)-.5);
        n=normalize(n+vec3(ripple.x,0.,ripple.y)*mix(.25,.041,basin));
        a*=mix(.67,.14,basin);
        gloss=.29+.5*basin;metal=.012;
    }
    float ndv=max(.0,dot(n,V));
    float fr=pow(1.-ndv,5.);
    float visibility=.4+.6*GI.a;
    vec3 direct=sunlight*max(.0,dot(n,sun))*visibility;
    vec3 spec=vec3(0.);
    float exponent=mix(6.,190.,gloss*gloss);
    vec3 F=mix(vec3(.032),a,metal);
    F=mix(F,vec3(.85),fr);
    for(int i=0;i<16;++i){
        if(i>=cardCount)break;
        vec4 anchor=panels[4*i],u=panels[4*i+1],v=panels[4*i+2],emission=panels[4*i+3];
        vec3 delta=anchor.xyz-P,forward=normalize(cross(u.xyz,v.xyz));
        float distance2=dot(delta,delta)+.0001;
        vec3 L=delta*inversesqrt(distance2);
        float outward=dot(L,forward);
        float cosine=dot(L,n);
        if(cosine<=0.||outward<=0.)continue;
        float falloff=anchor.w*outward*max(cosine,0.)/(distance2+anchor.w*.74);
        if(u.w>0.){
            vec2 uv=vec2(dot(L,normalize(u.xyz))*u.w,dot(L,normalize(v.xyz))*v.w)/outward;
            float r2=dot(uv,uv);
            falloff*=(1.-smoothstep(.42,1.,r2))/(1.+.8*r2);
        }
        vec3 irradiance=emission.rgb*falloff;
        direct+=irradiance;
        float hot=pow(max(0.,dot(n,normalize(L+V))),exponent);
        spec+=irradiance*F*((exponent+2.)*.13)*hot*(1.+emission.a);
    }
    vec3 light=vec3(.002)+.83*GI.rgb+.9*direct*visibility;
    vec3 radiance=a*light*(1.-metal*.65)+spec*visibility+emit*a;
    radiance+=F*(.65*GI.rgb+vec3(.025,.037,.055))*gloss;
    float air=1.-exp(-haze*length(P-eye));
    radiance=mix(radiance,sky*sky+vec3(.006,.011,.021),air*.84);
    vec3 col=film(radiance);
    if(emit>0. && base.r>base.g*2.7 && (kind==5||kind==31))col.gb*=vec2(.55,.53);
    if(road && !mirror && hasMirror){
        vec2 uv=gl_FragCoord.xy*pixel;
        float roughness=mix(.025,.003,basin);
        vec2 ofs=vec2(.014,.081)*ripple*(1.22-.61*basin);
        uv=clamp(uv+ofs,vec2(.002),vec2(.998));
        vec3 refl=textureLod(reflected,uv,water?.19:1.04).rgb*.47;
        refl+=textureLod(reflected,uv+vec2(0.,roughness),1.).rgb*.28;
        refl+=textureLod(reflected,uv-vec2(0.,roughness),1.).rgb*.25;
        float weight=mix(.035,.86,basin)*(.37+.63*fr);
        col=mix(col,refl,weight);
    }
    outColor=vec4(col,1.);
}

// @stage rainVertex
uniform vec3 cloud,span,velocity;
uniform float season;
out vec3 drop;
out float strength;
void main(){
    float i=float(gl_InstanceID);
    vec3 distribution=vec3(hash(vec2(i,season)),hash(vec2(i+3.,season+17.)),hash(vec2(i+4.,season+211.)));
    float speed=.89+.22*hash(vec2(i+111.,season+2.));
    float edge=float((gl_VertexID+1)/2%2)*2.-1.;
    float along=float(gl_VertexID/2);
    vec3 pos=cloud+span*(fract(distribution+time*velocity*speed/span)-.5);
    drop=pos-velocity*speed*.021*along;
    gl_Position=viewProjection*vec4(drop,1.);
    gl_Position.x+=edge*pixel.x*gl_Position.w;
    strength=(.31+.69*hash(vec2(i,season+23.)))*(1.-.73*along);
}
// @stage rainFragment
uniform sampler2D shelter;
in vec3 drop;
in float strength;
out vec4 outColor;
void main(){
    vec3 proj=(rainProjection*vec4(drop,1.)).xyz*.5+.5;
    if(texture(shelter,proj.xy).r+.000015<proj.z)discard;
    vec3 tint=vec3(.055,.078,.115);
    for(int i=0;i<16;++i){
        if(i>=cardCount)break;
        vec4 lamp=panels[4*i],bulb=panels[4*i+3];
        vec3 d=lamp.xyz-drop;
        tint+=.27*lamp.w*bulb.rgb/(1.+dot(d,d));
    }
    float atten=smoothstep(.38,2.,distance(eye,drop))/(1.+.022*distance(eye,drop));
    outColor=vec4(film(tint),.155*strength*atten);
}

// @stage postVertex
out vec2 uv;
void main(){
    uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position=vec4(uv*2.-1.,0.,1.);
}
// @stage postFragment
in vec2 uv;
uniform sampler2D image;
uniform float bloom;
out vec4 outColor;
void main(){
    vec3 c=texture(image,uv).rgb;
    vec3 l=texture(image,uv-vec2(pixel.x,0.)).rgb,r=texture(image,uv+vec2(pixel.x,0.)).rgb;
    vec3 a=texture(image,uv+vec2(0.,pixel.y)).rgb,b=texture(image,uv-vec2(0.,pixel.y)).rgb;
    float edge=max(length(a-b),length(l-r));
    c=mix(c,(l+r+a+b)*.25,.39*smoothstep(.1,.45,edge));
    vec3 nearGlow=textureLod(image,uv,1.9).rgb;
    vec3 midGlow=textureLod(image,uv,3.4).rgb;
    vec3 glow=max(nearGlow-.47,0.)+.9*max(midGlow-.31,0.);
    vec2 d=uv-.5;
    c+=glow*bloom*1.72;
    float ember=max(0.,midGlow.r-midGlow.g*1.4);
    c+=vec3(.85,.055,.01)*ember*bloom*2.5;
    c+=bloom*.72*max(textureLod(image,uv,5.25).rgb-.2,0.);
    c*=1.-.48*dot(d,d);
    c+=(hash(gl_FragCoord.xy)-.5)*.009;
    outColor=vec4(c,1.);
}
