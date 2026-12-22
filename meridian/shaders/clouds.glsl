// Optical depth along a finite ray to a real light. These are world-space
// bounds, updated per shutter sample, even for parcels behind the camera.
#ifdef MEDIUM_SHADOWS
uniform int cloudCount;
layout(std430,binding=2) readonly buffer CloudBounds {Node cloudNodes[];};
struct Puff { vec4 sphere; vec4 pigment; };
layout(std430,binding=3) readonly buffer CloudField {Puff puffs[];};

float puffIntegral(float x,float h2){
    float xx=x*x;
    return x*(h2*h2+xx*(xx*.2-(2./3.)*h2));
}

float lightThrough(vec3 o,vec3 d,float distanceToLight){
    if(cloudCount==0 || distanceToLight<=0.)return 1.;
    vec3 inv=1./(d+vec3(1.e-12));
    int at=0;
    float tau=0.;
    while(at<cloudCount){
        Node n=cloudNodes[at];
        bool hit=inBox(o,inv,n.lo.xyz,n.hi.xyz,distanceToLight);
        int end=int(n.hi.w);
        if(end>0){
            at=hit?at+1:end;
            continue;
        }
        at++;
        if(!hit)continue;
        int first=int(n.lo.w);
        for(int j=first;j<first-end;++j){
            vec4 puff=puffs[j].sphere;
            vec3 c=puff.xyz-o;
            float t=dot(c,d);
            vec3 delta=(d*t-c)/puff.w;
            float h2=1.-dot(delta,delta);
            if(h2<=0.)continue;
            float h=sqrt(h2);
            float a=max(-h,-t/puff.w);
            float b=min(h,(distanceToLight-t)/puff.w);
            if(a<b)tau+=(puffIntegral(b,h2)-puffIntegral(a,h2))*.9375*puffs[j].pigment.a;
        }
        if(tau>12.)return 0.;
    }
    return exp(-max(0.,tau));
}
#else
float lightThrough(vec3 o,vec3 d,float distanceToLight){return 1.;}
#endif
