// An independent dielectric layer over the whole GLB response. The
// radiance returned here has unit Fresnel. The caller mixes the two
// complete responses using view Fresnel times the authored coverage.
#include "ggx_cap.glsl"

vec3 topCoat(vec3 root,vec3 geom,vec3 normal,vec3 V,vec3 L,float nv,float roughness,
             float variance,uint key,float ao){
    float a2=min(1.,sq(sq(max(roughness,.079)))+variance);
    float nl=max(0.,dot(normal,L));
    vec3 incoming=vec3(0.);
    if(nl>.001 && dot(geom,L)>-.001){
        float shadow=visible(root,L);
        if(shadow>0.){
            float nh=sat(dot(normal,normalize(L+V)));
            float d=a2/sq(nh*nh*(a2-1.)+1.);
            float v=.5/max(1.e-6,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));
            incoming+=sunlight*lightThrough(root,L,1.e8)*(shadow*nl*d*v);
        }
    }
    // Sample one visible microfacet for panels and the environment. The
    // top interface does not inherit the pigment's tangent-space bumps.
    seed=hash(key+1961781u);
    Glint f=microfacet(normal,V,vec3(1.),nv,a2,fract(stratum+vec2(rand(),rand())));
    if(dot(f.dir,geom)>0.&&dot(f.dir,normal)>0.){
        vec3 radiance=reflectMode>0 ? pathRadiance(root,f.dir,roughness,1.) : reflectedSky(f.dir,roughness)*ao;
        incoming+=f.throughput*(radiance+coatReflection(root,f.dir));
    }
    return incoming;
}
