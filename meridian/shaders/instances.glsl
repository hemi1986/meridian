// Roots contain world-space AABBs and [first, end). Inverse matrices map a ray without re-normalization.
struct Instance {mat4 inv;vec4 lower;vec4 upper;};
layout(std430,binding=4) readonly buffer Models {Instance models[];};
uniform int modelCount;
int intersectRange(vec3 o,vec3 d,bool anyHit,inout float best,out int idx,int omit,float nearT) {
    vec3 invD=1./(d+vec3(1.e-12));
    int hit=-1;
    for(int i=0;i<modelCount;i++){
        if(i==omit)continue;
        vec4 a=models[i].lower;
        vec4 b=models[i].upper;
        if(!inBox(o,invD,a.xyz,b.xyz,best))continue;
        mat4 inv=models[i].inv;
        int j=traceRange(int(a.w),int(b.w),(inv*vec4(o,1)).xyz,mat3(inv)*d,anyHit,best,nearT);
        if(j>=0){
            hit=j;idx=i;
            if(anyHit)break;
        }
    }
    return hit;
}
int intersectExcept(vec3 o,vec3 d,bool anyHit,inout float best,out int idx,int omit) {
    return intersectRange(o,d,anyHit,best,idx,omit,.00028);
}
int intersectAll(vec3 o,vec3 d,bool anyHit,inout float best,out int idx){
    return intersectExcept(o,d,anyHit,best,idx,-1);
}
bool covers(int i,vec3 o,vec3 d,float distance){
    mat4 inv=models[i].inv;
    return traceMesh(int(models[i].lower.w),int(models[i].upper.w),
                     (inv*vec4(o,1)).xyz,mat3(inv)*d,true,distance)>=0;
}
float visible(vec3 o,vec3 d) {
    float t=1024.;int idx;
    return intersectAll(o,d,true,t,idx)<0?1.:0.;
}
