// The same distant channels are seen from the camera, glass, puddles and painted surfaces.
// The foreground geometry is already resolved at the point where a sky ray reaches here.
#ifdef LIGHTNING
struct BoltEdge { vec4 a; vec4 b; };
layout(std430,binding=11) readonly buffer SkyChannels { BoltEdge strokes[]; };
uniform int boltCount;
uniform float boltPixel;
uniform vec3 boltEye;

vec3 discharge(vec3 origin,vec3 ray){
    vec3 result=vec3(0.);
    if(boltCount==0)return result;
    vec3 inv=1./mix(ray,vec3(1.e-10),lessThan(abs(ray),vec3(1.e-10)));
    for(int k=0;k<boltCount;k++){
        BoltEdge entry=strokes[k];
        vec3 cloud=entry.b.xyz-origin;
        float range=dot(cloud,ray);
        if(range>0.){
            vec3 q=(cloud-ray*range)/entry.b.w;
            float light=exp2(-.73*dot(q,q));
            result+=entry.a.w*light*vec3(1.47,1.71,2.38);
        }
        int node=int(entry.a.x);
        int end=int(entry.a.y);
        vec2 luminous=vec2(0.);
        while(node<end){
            BoltEdge b=strokes[node];
            // Enlarge the pre-baked bounds by a conservative camera footprint.
            vec3 lo=b.a.xyz-origin,hi=b.b.xyz-origin;
            float expand=boltPixel*length(max(abs(lo),abs(hi)))*1.21;
            vec3 low=(lo-expand)*inv,high=(hi+expand)*inv;
            vec3 nearT=min(low,high),farT=max(low,high);
            if(max(0.,max(nearT.x,max(nearT.y,nearT.z)))>min(farT.x,min(farT.y,farT.z))){
                node+=int(b.a.w);
                continue;
            }
            node++;
            int n=int(b.b.w);
            for(int j=0;j<n;j++){
                BoltEdge e=strokes[node+j];
                vec3 r=e.a.xyz-origin,v=e.b.xyz-e.a.xyz;
                vec3 p=r-ray*dot(ray,r),s=v-ray*dot(ray,v);
                float t=clamp(-dot(p,s)/max(1.e-12,dot(s,s)),0.,1.);
                float depth=dot(r+t*v,ray);
                if(depth<=0.)continue;
                vec3 d=p+t*s;
                float r2=dot(d,d);
                // Gaussian line profiles integrated over the footprint of a pixel.
                vec2 width=e.b.w*vec2(1.,5.8);
                float sigma=.32*depth*boltPixel;
                vec2 variance=width*width+sigma*sigma;
                vec2 intensity=e.a.w*width*inversesqrt(variance)*exp2(-.721348*r2/variance);
                // A joint has one bright core, even where adjoining capsules meet.
                luminous=max(luminous,intensity);
            }
            node+=n;
        }
        result+=entry.a.z*(vec3(.785,.87,1.)*luminous.x+vec3(.022,.031,.065)*luminous.y);
    }
    return result;
}
#endif
