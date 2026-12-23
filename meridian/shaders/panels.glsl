// One-sided rectangular emitters. Radiance returned here includes the
// reciprocal sampling density and the 1/pi used by the surface BRDF.
struct Card {vec4 anchor;vec4 u;vec4 v;vec4 emission;};
layout(std430,binding=5) readonly buffer PanelBuffer {Card cards[];};
uniform int cardCount;
float specularScale(Card c){return clamp(1.+c.emission.w,0.,1.);}

// Optional elliptical barn doors in the lamp's own frame. Zero means
// unrestricted Lambertian emission. Angle convention is receiver to light.
float beamProfile(Card c,vec3 l){
    if(c.u.w==0.)return 1.;
    vec3 n=normalize(cross(c.u.xyz,c.v.xyz));
    float z=dot(l,n);
    if(z<=0.)return 0.;
    vec2 uv=vec2(dot(l,normalize(c.u.xyz))*c.u.w,dot(l,normalize(c.v.xyz))*c.v.w)/z;
    float r2=dot(uv,uv);
    return (1.-smoothstep(.42,1.,r2))/(1.+.8*r2);
}

// Positive areaWeight means a uniform solid-angle draw, negative a uniform
// area draw. Magnitude is the reciprocal directional density divided by pi.
vec3 cardDraw(vec3 p,int i,vec2 xi,out vec3 toLamp,out float dist,out float areaWeight){
    areaWeight=0.;
    Card c=cards[i];
    vec3 delta=c.anchor.xyz-p;
    vec3 into=normalize(cross(c.u.xyz,c.v.xyz));
    float d=dot(delta,into);
    if(d<=0.){
        dist=0.;toLamp=vec3(0.);return vec3(0.);
    }
    float u2=dot(c.u.xyz,c.u.xyz),v2=dot(c.v.xyz,c.v.xyz);
    float r2=dot(delta,delta);
    // Very close to a large emitter, uniform samples on its area can be
    // arbitrarily bright. Instead invert the solid angle distribution
    // d / (d*d + x*x + y*y)^(3/2) in the local frame of the rectangle.
    // At distance, use the cheap, well-conditioned area estimate below.
    if(r2<9.*max(u2,v2) && d*d>r2*.000004 && d>.00002){
        vec2 span=sqrt(vec2(u2,v2));
        vec3 U=c.u.xyz/span.x,V=c.v.xyz/span.y;
        vec2 ends=vec2(-.5,.5);
        vec2 X=dot(delta,U)+span.x*ends;
        vec2 Y=dot(delta,V)+span.y*ends;
        vec2 s=X*inversesqrt(X*X+d*d);
        vec2 q=Y*inversesqrt(Y*Y+d*d);
        // The signed solid angle from x=0 to x=X is the difference
        // between the two primitives asin(s*q) along the Y edges.
        vec2 phi=asin(clamp(s*q.y,-1.,1.))-asin(clamp(s*q.x,-1.,1.));
        float omega=phi.y-phi.x;
        if(omega>.007 && omega<6.272){
            float a=mix(phi.x,phi.y,xi.x);
            float k=sin(a),b=q.y-q.x*cos(a);
            float x=d*k*inversesqrt(max(1e-20,b*b-(1.-q.x*q.x)*k*k));
            x=clamp(x,X.x,X.y);
            float m=x*x+d*d;
            vec2 cdf=Y*inversesqrt(Y*Y+m);
            float t=mix(cdf.x,cdf.y,xi.y);
            float y=clamp(t*sqrt(m/max(1e-12,1.-t*t)),Y.x,Y.y);
            vec3 dir=U*x+V*y+into*d;
            dist=length(dir);
            toLamp=dir/dist;
            areaWeight=omega*.31830988618;
            return c.emission.rgb*(beamProfile(c,toLamp)*omega*.31830988618);
        }
    }
    vec3 dir=delta+c.u.xyz*(xi.x-.5)+c.v.xyz*(xi.y-.5);
    float d2=max(1e-9,dot(dir,dir));
    dist=sqrt(d2);
    toLamp=dir/dist;
    areaWeight=-c.anchor.w*d/(d2*dist);
    return c.emission.rgb*(beamProfile(c,toLamp)*c.anchor.w*d/(d2*dist));
}
vec3 cardSample(vec3 p,int i,vec2 xi,out vec3 toLamp,out float dist){
    float unused;
    return cardDraw(p,i,xi,toLamp,dist,unused);
}
