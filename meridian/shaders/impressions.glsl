#ifdef IMPRESSIONS
// Contact histories are immutable. Read only events at or before shutter time.
layout(std430,binding=10) readonly buffer WetContact {uint pressHistory[];};
flat in uint pressBits;
uniform int pressCount;
uniform ivec3 pressGrid[8];
uniform vec4 pressOrigin[8],pressAxis[8],pressNormal[8];
uniform vec2 pressTime[8];
uniform float pressPlane;

float moisture(int i,ivec2 at){
    ivec3 grid=pressGrid[i];
    float clock=pressTime[i].x;
    if(any(lessThan(at,ivec2(0)))||any(greaterThanEqual(at,ivec2(grid.y)))||clock<0.)return 0.;
    int slot=grid.x+(at.x+at.y*grid.y)*grid.z;
    int tick=int(min(floor(clock),float(grid.z*32-1)));
    for(int k=tick>>5;k>=0;k--){
        uint history=pressHistory[slot+k];
        if(k==(tick>>5))history&=0xffffffffu >> uint(31-(tick&31));
        if(history!=0u){
            int last=k*32+findMSB(history);
            return exp2(-max(0.,clock-float(last+1))*pressTime[i].y);
        }
    }
    return 0.;
}

float coverageAt(int i,vec2 cell){
    ivec2 ij=ivec2(floor(cell));
    vec2 f=fract(cell);
    return mix(mix(moisture(i,ij),moisture(i,ij+ivec2(1,0)),f.x),
               mix(moisture(i,ij+ivec2(0,1)),moisture(i,ij+ivec2(1,1)),f.x),f.y);
}

float deposited(vec3 at,vec3 ng,vec3 dx,vec3 dy){
    if(pressBits==0u)return 0.;
    float amount=0.;
    for(int i=0;i<pressCount;i++){
        if((pressBits&(1u<<i))==0u||pressTime[i].x<0.)continue;
        vec3 n=pressNormal[i].xyz,d=at-pressOrigin[i].xyz;
        if(abs(dot(d,n))>pressPlane || dot(n,ng)<.93)continue;
        vec3 axis=pressAxis[i].xyz;
        mat3x2 transform=transpose(mat2x3(axis,cross(n,axis)))*pressOrigin[i].w;
        vec2 uv=transform*d+.5;
        if(any(lessThan(uv,vec2(0)))||any(greaterThan(uv,vec2(1))))continue;
        float width=float(pressGrid[i].y);
        vec2 loc=uv*width-.5;
        vec2 u=(transform*dx)*width,v=(transform*dy)*width;
        float value;
        if(max(dot(u,u),dot(v,v))>1.){
            // Four stratified taps for grazing or minified views.
            vec2 a=.375*u+.125*v,b=.125*u-.375*v;
            value=.25*(coverageAt(i,loc-a)+coverageAt(i,loc+a)+coverageAt(i,loc-b)+coverageAt(i,loc+b));
        }else value=coverageAt(i,loc);
        amount=max(amount,value*pressAxis[i].w);
    }
    return amount;
}
#endif
