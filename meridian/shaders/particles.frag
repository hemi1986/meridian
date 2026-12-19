#version 430
uniform vec3 axisX,axisY,axisZ;
uniform vec2 pixel,zDecode;
uniform sampler2D opaqueDepth;
flat in vec4 sphereView;
flat in vec4 scatter;
flat in vec3 offset;
flat in vec4 medium;
out vec4 outColor;

float random3(vec3 p){
    p=fract(p*vec3(.1031,.1030,.0973));
    p+=dot(p,p.yxz+33.33);
    return fract((p.x+p.y)*p.z);
}
float noise3(vec3 p){
    vec3 i=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    vec3 s=vec3(0,1,0);
    float a=mix(random3(i),random3(i+s.yxx),f.x);
    float b=mix(random3(i+s.xyx),random3(i+s.yyx),f.x);
    float c=mix(random3(i+s.xxy),random3(i+s.yxy),f.x);
    float d=mix(random3(i+s.xyy),random3(i+1.),f.x);
    return mix(mix(a,b,f.y),mix(c,d,f.y),f.z);
}
// Integral of (1 - dot(p,p))² on the clipped interval in unit sphere space.
float primitive(float x,float h2){
    float xx=x*x;
    return x*(h2*h2+xx*(xx*.2-(2./3.)*h2));
}

void main(){
    vec2 uv=gl_FragCoord.xy/vec2(textureSize(opaqueDepth,0));
    vec2 ndc=2.*uv-1.+pixel;
    vec3 direction=normalize(axisZ+ndc.x*axisX+ndc.y*axisY);
    vec3 center=sphereView.xyz;
    float r=sphereView.w;
    float t=dot(center,direction);
    vec3 delta=(direction*t-center)/r;
    float h2=1.-dot(delta,delta);
    if(h2<=0.)discard;
    float h=sqrt(h2);
    float depth=texelFetch(opaqueDepth,ivec2(gl_FragCoord.xy),0).r;
    float z=depth>=1.?1600.:zDecode.y/(2.*depth-1.+zDecode.x);
    float lo=max(-h,-t/r);
    float hi=min(h,(z/dot(direction,axisZ)-t)/r);
    if(hi<=lo)discard;
    float tau=(primitive(hi,h2)-primitive(lo,h2))*.9375*scatter.w;
    if(medium.x>0.){
        // Evaluate advected detail in the parcel's 3D frame, never in screen space.
        vec3 p=delta+direction*(.5*(lo+hi));
        float a=medium.w+medium.y*2.;
        mat2 spin=mat2(cos(a),sin(a),-sin(a),cos(a));
        p.xz=spin*p.xz;
        p=p*2.7+offset+vec3(0.,-medium.y*2.4,0.);
        float n=noise3(p)*.57+noise3(p*2.12+9.1)*.29+noise3(p*4.64+4.3)*.14;
        tau*=max(.05,.96+2.55*(n-.5));
    }
    float alpha=1.-exp(-max(tau,0.));
    outColor=vec4(scatter.rgb*alpha,medium.z>0.?0.:alpha);
}
