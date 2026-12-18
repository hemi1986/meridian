// Roots contain world-space AABBs and [first, end). Inverse matrices map a ray without re-normalization.
struct Instance {mat4 inv;vec4 lower;vec4 upper;};
layout(std430,binding=4) readonly buffer Models {Instance models[];};
uniform int modelCount;
int intersectAll(vec3 o,vec3 d,bool anyHit,inout float best,out int idx) {
    vec3 invD=1./(d+vec3(1.e-12));
    int hit=-1;
    for(int i=0;i<modelCount;i++){
        vec4 a=models[i].lower;
        vec4 b=models[i].upper;
        if(!inBox(o,invD,a.xyz,b.xyz,best))continue;
        mat4 inv=models[i].inv;
        int j=traceMesh(int(a.w),int(b.w),(inv*vec4(o,1)).xyz,mat3(inv)*d,anyHit,best);
        if(j>=0){
            hit=j;idx=i;
            if(anyHit)break;
        }
    }
    return hit;
}
float visible(vec3 o,vec3 d) {
    float t=1024.;int idx;
    return intersectAll(o,d,true,t,idx)<0?1.:0.;
}
