#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "panels.glsl"
#include "rainfield.glsl"

uniform mat4 viewProjection;
uniform vec3 eye,ambient,fill,sun,sunlight;
uniform vec2 rainSpan,wind,screen,optics;
uniform uint dropSeed;
uniform float time,seconds,dropGain,fallSpeed;
uniform bool spray;
uniform float contactHz;
in vec4 contactAge, motionSpeed, tyre;
out vec2 st;
flat out vec3 energy;

vec3 incident(vec3 x,vec3 v){
    // Backlit drops redirect far more of a lamp's energy than frontlit
    // drops. Test the strongest source for occlusion in the actual set.
    vec3 incoming=ambient*1.5+fill*.53+sunlight*(.28+pow(max(0.,dot(v,sun)),6.));
    vec3 best=vec3(0.),toward=vec3(0.);
    float gain=0.,distanceTo=0.;
    for(int k=0;k<cardCount;k++){
        Card c=cards[k];
        vec3 delta=c.anchor.xyz-x;
        float d2=max(dot(delta,delta),.001),d=sqrt(d2);
        vec3 direction=delta/d;
        float cosine=max(0.,dot(direction,normalize(cross(c.u.xyz,c.v.xyz))));
        float back=max(0.,dot(direction,v));
        float scatter=.38+1.57*back*back+3.1*pow(back,12.);
        vec3 lamp=c.emission.rgb*beamProfile(c,direction)*cosine*scatter*c.anchor.w/(d2+c.anchor.w);
        float flux=dot(lamp,Luma);
        if(flux>gain){
            gain=flux;
            incoming+=best*.46;
            toward=direction;
            distanceTo=d-.001;
            best=lamp;
        }else incoming+=lamp*.46;
    }
    int obj;
    if(gain>0. && intersectAll(x,toward,true,distanceTo,obj)<0)incoming+=best;
    return incoming;
}

void streak(vec3 x,vec3 velocity,float size,float gain,int vertex);

void wake(){
    uint k=uint(gl_VertexID/6);
    seed=hash(dropSeed+uint(tyre.w)*276749u+k*175691u);
    float dt=rand()/contactHz;
    float age=contactAge.w-dt;
    float speed=motionSpeed.w;
    float flow=smoothstep(.15,4.6,speed);
    if(age<0. || rand()>.13+.87*sqrt(flow))return;
    vec3 travel=motionSpeed.xyz/speed;
    vec3 side=vec3(-travel.z,0.,travel.x)*(rand()<.5?-1.:1.);
    float radius=tyre.x;
    float spread=rand();
    float size=rand();
    // Two thin fans leave the trailing edges of the contact patch. Larger
    // drops stay close to the tread, fine spray spreads farther out.
    vec3 p=contactAge.xyz+motionSpeed.xyz*dt+side*tyre.y*(.36+.145*rand());
    p-=travel*radius*(.045+rand()*.355);
    p.y+=.004+.028*radius*rand();
    vec3 v=side*(.043+.485*spread)+travel*(.132-.597*rand());
    v.y=.065+.55*pow(rand(),2.13)*(1.-.37*size);
    v*=min(5.1,speed);
    vec3 g=vec3(wind.x*.7,-9.81,wind.y*.7);
    vec3 x=p+(v+.5*g*age)*age;
    if(x.y<contactAge.y+.002)return;
    const int indices[6]=int[6](0,1,2,2,1,3);
    float strength=tyre.z*sqrt(flow)*(1.-smoothstep(.234,.38,age));
    streak(x,v+g*age,size*.62,strength,indices[gl_VertexID%6]);
}

void main(){
    gl_Position=vec4(0.,0.,-2.,1.);
    if(spray){wake();return;}
    uint i=uint(gl_InstanceID);
    seed=hash(i+dropSeed);
    float size=rand();
    float speed=fallSpeed*(.82+.27*size);
    vec3 velocity=vec3(wind.x,-fallSpeed,wind.y)*(speed/fallSpeed);
    float lifetime=volumeSize.y/speed+.105;
    float phase=time/lifetime+rand();
    float age=fract(phase)*lifetime;
    seed=hash(seed+uint(floor(phase))*547189u);
    vec3 x=volumeCenter+vec3((rand()-.5)*rainSpan.x,0.,(rand()-.5)*rainSpan.y);
    x+=velocity*(age-.5*volumeSize.y/speed);
    vec3 halfSize=.5*volumeSize;
    if(any(greaterThan(abs(x.xz-volumeCenter.xz),halfSize.xz)))return;
    float hit=roofHeight(x);
    if(hit>volumeCenter.y+halfSize.y)return;
    // The rebound starts at the same XY footprint as the falling drop.
    float since=(hit-x.y)/speed;
    bool bounce=since>0.;
    if(bounce){
        if(since>.102 || hit<volumeCenter.y-halfSize.y+.001)return;
        x-=velocity*since;
        float angle=rand()*TAU;
        velocity=vec3(cos(angle)*.65,.23+.57*rand(),sin(angle)*.65);
        x+=velocity*since-vec3(0.,4.905*since*since,0.);
        velocity.y-=9.81*since;
        if(x.y<hit)return;
    }
    streak(x,velocity,size*(bounce?.71:1.),bounce?1.-smoothstep(.043,.106,since):1.,gl_VertexID);
}

void streak(vec3 x,vec3 velocity,float size,float gain,int vertex){
    vec4 center=viewProjection*vec4(x,1.);
    if(center.w<=.065 || any(greaterThan(abs(center.xy),vec2(center.w*1.25))))return;
    vec4 delta=viewProjection*vec4(velocity*.5*seconds,0.);
    vec2 motion=.5*screen*(delta.xy-center.xy*(delta.w/center.w))/center.w;
    float blur=length(motion);
    vec2 along=blur>.001?motion/blur:vec2(0.,1.);
    vec2 across=vec2(-along.y,along.x);
    vec3 view=x-eye;
    // Preserve coverage for a projected diameter smaller than one pixel.
    float px=.5*screen.y*length(vec3(viewProjection[0].y,viewProjection[1].y,viewProjection[2].y));
    float circle=px*optics.x*abs(1./center.w-optics.y);
    float radius=(.00056+size*size*.0013)*px/center.w;
    float width=clamp(sqrt(.86+radius*radius+circle*circle*.98),.82,21.);
    float fade=smoothstep(.15,.83,center.w)*gain;
    float weight=min(1.,radius/width)*min(1.,(radius+.10)/(blur+width));
    float brightness=(.57+3.1*size*size)*fade*weight;
    if(spray)brightness*=.085+.26*(1.-size);
    if(brightness<.0004)return;
    energy=incident(x,normalize(view))*dropGain*brightness;
    st=vec2(vertex&1,vertex>>1)*2.-1.;
    gl_Position=center+st.y*delta;
    gl_Position.xy+=2.*width*(st.x*across+st.y*along)*gl_Position.w/screen;
}
