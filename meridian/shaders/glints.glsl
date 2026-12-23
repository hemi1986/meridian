// Two independent proposals for one GGX integral. Sample a visible
// microfacet once per pixel sample, and reuse that direction across cards.
// The diffuse, filament and water-film integrals keep their own estimators.
#include "ggx_cap.glsl"
vec3 cardGlint(Card c,vec3 root,Glint lobe,float areaWeight){
    vec3 delta=c.anchor.xyz-root;
    vec3 n=normalize(cross(c.u.xyz,c.v.xyz));
    float dn=dot(lobe.dir,n);
    if(dn<=.00001)return vec3(0.);
    float t=dot(delta,n)/dn;
    vec3 q=lobe.dir*t-delta;
    if(t<=0.||abs(dot(q,c.u.xyz))>.5*dot(c.u.xyz,c.u.xyz)||
       abs(dot(q,c.v.xyz))>.5*dot(c.v.xyz,c.v.xyz))return vec3(0.);
    // Uniform area sampling needs its Jacobian at the *new* direction.
    float invLight=areaWeight>0.?areaWeight:c.anchor.w*dn/max(1.e-9,t*t);
    float ratio=lobe.pdfPi*invLight;
    float weight=1./(1.+sq(1./max(1.e-16,ratio)));
    int inst;
    if(intersectAll(root,lobe.dir,true,t,inst)>=0)return vec3(0.);
    return lobe.throughput*c.emission.rgb*(beamProfile(c,lobe.dir)*weight*lightThrough(root,lobe.dir,t));
}
