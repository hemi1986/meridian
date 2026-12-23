// Shared by the camera beam and an optional specular continuation.
// Each pass integrates only its own interval, clipped to one world-space box.
uniform vec3 lowAir,highAir,mistProfile;
uniform float extinction,anisotropy;
float fogSeed(vec3 v){
    vec3 a=fract(v*vec3(.1077,.1137,.0983));
    a+=dot(a,a.yzx+31.617);
    return fract((a.x+a.y)*a.z);
}
float fogLayer(vec3 q){
    vec3 k=floor(q),a=fract(q);
    a=a*a*(3.-2.*a);
    vec3 x=vec3(1.,0.,0.),y=x.zxy,z=x.yzx;
    return mix(mix(mix(fogSeed(k),fogSeed(k+x),a.x),
                   mix(fogSeed(k+y),fogSeed(k+x+y),a.x),a.y),
               mix(mix(fogSeed(k+z),fogSeed(k+x+z),a.x),
                   mix(fogSeed(k+y+z),fogSeed(k+x+y+z),a.x),a.y),a.z);
}
float banks(vec3 q){
    q.xz-=airFlow.xy*(fieldTime*.23);
    float level=max(0.,q.y-mistProfile.y)/max(.21,mistProfile.z);
    q*=vec3(.149,.74,.227);
    float billow=fogLayer(q);
    float wisps=fogLayer(q*2.7+.92*billow+vec3(0.,fieldTime*.14,.0));
    return exp(-level)*smoothstep(.28,.77,billow*.71+wisps*.37);
}
vec2 volume(vec3 o,vec3 d){
    vec3 inv=1./(d+vec3(1.e-12));
    vec3 a=(lowAir-o)*inv,b=(highAir-o)*inv;
    vec3 back=max(a,b),front=min(a,b);
    return vec2(max(max(front.x,front.y),front.z),min(min(back.x,back.y),back.z));
}
float airSigma(vec3 eye,vec3 ray,float start,float end){
    float sigma=extinction;
    if(mistProfile.x>0.){
        float amount=0.;
        for(int i=0;i<8;i++){
            float s=mix(start,end,(float(i)+.5)/8.);
            amount+=banks(eye+ray*s);
        }
        sigma*=mix(1.,.51+amount*.378,mistProfile.x);
    }
    return sigma;
}
