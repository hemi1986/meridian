#version 430
// A depth-gated estimate of lateral diffusion on visible opaque surfaces.
// Radius in the auxiliary target is already projected to pixels. Direct
// reflections stay sharp. The operator adds only the change in diffuse energy.
uniform sampler2D irradiance;
uniform float angle;
out vec4 outColor;
#ifdef SPECTRAL_DIFFUSION
#include "diffusion.glsl"
#endif
void main(){
    ivec2 at=ivec2(gl_FragCoord.xy);
    vec4 center=texelFetch(irradiance,at,0);
#ifdef SPECTRAL_DIFFUSION
    if(center.a<0.){
        outColor=vec4(metricDiffusion(at,center.rgb),0.);
        return;
    }
#endif
    if(center.a<.14)discard;
    ivec2 end=textureSize(irradiance,0)-1;
    vec3 sum=vec3(0.),weights=vec3(0.);
    float radius=min(center.a,72.);
    // Paired samples, a denser kernel at the origin and rotation over the shutter.
    // Red light tends to travel further under the surface than blue.
    for(int i=0;i<14;i++){
        float f=(float(i)+.5)/14.;
        float r=3.82*f*f;
        float a=angle+float(i)*2.39996323;
        ivec2 delta=ivec2(round(radius*r*vec2(cos(a),sin(a))));
        vec3 kernel=(exp(-r*vec3(1.,2.22,4.2))+.615*exp(-r*vec3(3.6,6.1,10.)))*f;
        for(int side=-1;side<=1;side+=2){
            vec4 value=texelFetch(irradiance,clamp(at+side*delta,ivec2(0),end),0);
            if(value.w<=0.)continue;
            float dz=abs(value.w-center.w)/max(.0001,center.w);
            vec3 w=kernel*(1.-smoothstep(.008,.045,dz));
            sum+=value.rgb*w;
            weights+=w;
        }
    }
    vec3 diffused=sum/max(weights,vec3(.00001));
    outColor=vec4((diffused-center.rgb)*vec3(.76,.59,.47),0.);
}
