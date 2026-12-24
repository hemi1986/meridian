// Binary glTF coverage. The prepass, colour pass and secondary rays all
// evaluate the same UV interpolation, texture, vertex alpha and cutoff.
uniform bool hasMasks;
// glTF layers occupy exactly 32..159. Higher IDs are procedural finishes.
bool imported(int material){return material>=32 && material<160;}
layout(binding=15) uniform sampler2DArray maskAtlas;
layout(std430,binding=6) readonly buffer Cutouts {
    vec4 maskSpec[128]; // texture layer, threshold and two addressing modes
    int maskedTriangles[];
};
layout(std430,binding=7) readonly buffer MaskUV {vec4 maskCorners[];};

float maskCoord(float x, float mode){
    return mode==0.?x:mode==1.?clamp(x,.00003,.99997):1.-abs(mod(x,2.)-1.);
}
bool removed(int index,vec2 point,float opacity){
    vec4 m=maskSpec[index];
    if(m.x<0.)return false;
    vec3 uvw=vec3(maskCoord(point.x,m.z),maskCoord(point.y,m.w),m.x);
    return textureLod(maskAtlas,uvw,0.).r*opacity<m.y;
}
#ifdef OPTICAL_PATH
bool traceInterfaces=false;
#endif
bool opticalKind(int kind){return kind>=223 && kind<=225;}
bool hole(int face,vec2 bary){
    int id=maskedTriangles[face];
    if(id<-1){
#ifdef OPTICAL_PATH
        if(traceInterfaces)return false;
#endif
        return maskCorners[-2-id].w<0.;
    }
    if(id<0)return false;
    vec4 a=maskCorners[id];
    vec3 s=a.xyz*(1.-bary.x-bary.y)+bary.x*maskCorners[id+1].xyz+bary.y*maskCorners[id+2].xyz;
    return removed(int(a.w),s.xy,s.z);
}
