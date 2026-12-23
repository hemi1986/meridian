// Stackless SAH traversal from The Last Ride, generalized to object-space instances.
#include "cutouts.glsl"
struct Node { vec4 lo; vec4 hi; };
struct Primitive { vec4 a; vec4 e; vec4 f; };
layout(std430,binding=0) readonly buffer BVH {Node nodes[];};
layout(std430,binding=1) readonly buffer Prims {Primitive faces[];};
const vec3 Luma=vec3(.2126,.7152,.0722);
const float TAU=6.28318530718;
uint hash(uint a) {
    a^=a>>16u; a*=0x7feb352du; a^=a>>15u;
    a*=0x846ca68bu; a^=a>>16u; return a;
}
uint seed=0u;
float rand(){seed=hash(seed+0x9e3779b9u);return float(seed)*2.3283064365386963e-10;}
vec3 cosineDir(vec3 n,float r2,float angle) {
    vec3 bt=normalize(cross(n,abs(n.x)<.8?vec3(1,0,0):vec3(0,0,1)));
    vec3 t=cross(bt,n);
    return sqrt(max(1.-r2,0.))*n+sqrt(r2)*(cos(angle)*t+sin(angle)*bt);
}
bool inBox(vec3 o,vec3 inv,vec3 low,vec3 high,float best){
    vec3 t0=(low-o)*inv;
    vec3 t1=(high-o)*inv;
    vec3 a=min(t0,t1);
    vec3 b=max(t0,t1);
    return max(0.,max(max(a.x,a.y),a.z))<=min(best,min(min(b.x,b.y),b.z));
}
float test(vec3 o,vec3 rd,Primitive t,int idx,float nearT){
    vec3 h=cross(rd,t.f.xyz);
    float dv=dot(t.e.xyz,h);
    vec3 a=o-t.a.xyz;
    vec3 q=cross(a,t.e.xyz);
    vec3 p=vec3(dot(a,h),dot(rd,q),dot(t.f.xyz,q))/dv;
    if(abs(dv)<1e-10||p.x<0.||p.y<0.||p.x+p.y>1.||p.z<nearT)return 1e5;
    if(hasMasks && hole(idx,p.xy))return 1e5;
    return p.z;
}

int traceRange(int at,int size,vec3 o,vec3 rd,bool anyHit,inout float best,float nearT) {
    vec3 inv=1./(rd+vec3(1.e-12));
    int hit=-1;
    while(at<size){
        Node n=nodes[at];
        int end=int(n.hi.w);
        bool testNode=inBox(o,inv,n.lo.xyz,n.hi.xyz,best);
        if(end>0){
            at=testNode?at+1:end;
        }else{
            at++;
            if(!testNode)continue;
            int idx=int(n.lo.w);
            for(int j=idx;j<idx-end;++j){
                float t=test(o,rd,faces[j],j,nearT);
                if(t<best){
                    best=t;hit=j;
                    if(anyHit)return j;
                }
            }
        }
    }
    return hit;
}

int traceMesh(int at,int size,vec3 o,vec3 rd,bool anyHit,inout float best) {
    return traceRange(at,size,o,rd,anyHit,best,.00028);
}
vec3 faceNormal(Primitive face) {return normalize(cross(face.e.xyz,face.f.xyz));}
vec3 coating(Primitive face) {return vec3(face.a.w,face.e.w,face.f.w);}
uniform int channelOffset;
uniform vec4 powerLevels;
int surfaceTag(int j){return channelOffset>0?maskedTriangles[channelOffset+j]:0;}
int circuitOf(int j){return surfaceTag(j)&7;}
float lampGain(int j){
    int slot=circuitOf(j);
    return slot==0?1.:powerLevels[slot-1];
}
