// The stationary waterline is sliced from actual world triangles. Only
// normals change in the last few millimetres. Depth stays with the long waves.
#ifdef LAKE_WATER
struct RimPair {vec4 a; vec4 b;};
layout(std430,binding=6) readonly buffer WetEdges {RimPair lines[];};
uniform int rimCount;

vec2 wallOffset(vec3 point){
    vec2 delta=vec2(0.);
    float d2=.24*.24;
    for(int i=0;i<rimCount;){
        RimPair bounds=lines[i];
        vec3 diff=point-clamp(point,bounds.a.xyz,bounds.b.xyz);
        if(dot(diff.xz,diff.xz)>d2||abs(diff.y)>.00025){
            i+=int(bounds.a.w);
            continue;
        }
        int count=int(bounds.b.w);
        i++;
        for(int j=0;j<count;j++){
            RimPair e=lines[i++];
            if(abs(e.a.y-point.y)>.00025)continue;
            vec2 a=point.xz-e.a.xz,b=e.b.xz-e.a.xz;
            vec2 v=a-b*clamp(dot(a,b)/max(dot(b,b),1.e-14),0.,1.);
            if(dot(v,v)<d2){d2=dot(v,v);delta=v;}
        }
    }
    return delta;
}

void alongEdge(vec3 point,vec2 dx,vec2 dy,float t,vec2 settings,inout vec2 slope,inout vec3 tint){
    if(rimCount==0||min(length(dx),length(dy))>.075)return;
    vec2 delta=wallOffset(point);
    float d=length(delta);
    if(d<1.e-7)return;
    vec2 n=delta/d;
    float px=max(1.e-6,abs(dot(n,dx))+abs(dot(n,dy)));
    // Project the capillary length of fresh water through the footprint.
    // Integrate an exponential slope over the visible interval.
    const float cap=.00273;
    float lo=max(0.,d-.5*px);
    float hi=d+.5*px;
    float meniscus=cap*(exp(-lo/cap)-exp(-hi/cap))/(hi-lo);
    float coverage=1.-smoothstep(.047,.23,px);
    float reach=1.-smoothstep(.011,.224,d);
    float reflection=1.-smoothstep(.0,.032,d);
    slope-=n*(reflection*dot(slope,n)*coverage);
    float phase=dot(point.xz-delta,vec2(2.42,-3.18))+settings.y;
    float scatter=sin(61.63*d-24.93*t+phase)+.47*sin(97.83*d-32.05*t-.32*phase);
    slope+=coverage*n*(settings.x*.036*scatter*reach*exp(-154.*px*px)-.57*meniscus);
    tint*=1.-coverage*(.16*reflection+.29*meniscus);
}
#endif
