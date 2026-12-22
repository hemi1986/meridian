#version 430
#include "rays.glsl"
#include "instances.glsl"
#include "panels.glsl"
#include "sparks.glsl"
#include "clouds.glsl"

// One sphere per instance. The two triangles only bound the fragment work.
// Shadow rays follow the same world BVH, masks and panels as the set.
in vec4 sphere;
in vec4 pigment;
in vec4 turbulence;
in vec4 behavior;
uniform vec3 axisX,axisY,axisZ,eye,sun,sunlight,ambient,fill;
uniform vec2 pixel,solarSample,stratum;
uniform float pixelWidth;
flat out vec4 sphereView;
flat out vec4 scatter;
flat out vec3 offset;
flat out vec4 medium;
const vec2 corners[6]=vec2[6](vec2(-1,-1),vec2(1,-1),vec2(1,1),
                             vec2(-1,-1),vec2(1,1),vec2(-1,1));

float phaseHG(float mu,float g){
    float d=1.+g*g-2.*g*clamp(mu,-1.,1.);
    return (1.-g*g)/(d*sqrt(d));
}
vec3 radiance(vec3 P,vec3 V){
    vec3 u=normalize(cross(sun,abs(sun.z)>.96?vec3(1.,0.,0.):vec3(0.,0.,1.)));
    vec3 L=normalize(sun+solarSample.x*u+solarSample.y*cross(sun,u));
    float g=turbulence.w;
    vec3 value=ambient+fill*.18;
    value+=.25*sunlight*visible(P,L)*lightThrough(P,L,1.e8)*phaseHG(dot(V,L),g);
    for(int i=0;i<cardCount;++i){
        vec3 D;float dist;
        vec3 light=cardSample(P,i,stratum,D,dist);
        int hit;
        if(dist>.0002 && intersectAll(P,D,true,dist,hit)<0){
            value+=.25*light*lightThrough(P,D,dist)*phaseHG(dot(V,D),g);
        }
    }
    for(int i=0;i<sparkCount;i++){
        vec3 L;float d,spread;int hit;
        vec3 flux=sparkSample(i,P,L,d,spread);
        if(intersectAll(P,L,true,d,hit)<0)value+=.25*flux*lightThrough(P,L,d)*phaseHG(dot(V,L),g);
    }
    return value;
}
void main(){
    vec3 v=sphere.xyz-eye;
    float z=dot(v,axisZ);
    float r=max(sphere.w,z*pixelWidth*.74);
    vec2 quad=corners[gl_VertexID];
    if(z>r+.00001){
        vec2 invTan=inversesqrt(vec2(dot(axisX,axisX),dot(axisY,axisY)));
        vec2 center=vec2(dot(v,axisX),dot(v,axisY))*invTan*invTan/z;
        // Project a conservative bound even at the edges of a wide lens.
        vec2 extent=r*(invTan+abs(center))/(z-r);
        quad=center-pixel+quad*extent;
    }
    gl_Position=vec4(clamp(quad,vec2(-1.001),vec2(1.001)),0.,1.);
    sphereView=vec4(v,r);
    offset=turbulence.xyz;
    medium=behavior;
    float area=sphere.w/r;
    vec3 light=behavior.z>0.?vec3(behavior.z):radiance(sphere.xyz,v/max(length(v),1e-8));
    scatter=vec4(pigment.rgb*light,pigment.a*area*area);
}
