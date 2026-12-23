// Metric radial profiles in the tangent plane of the visible receiver.
// The profile table is independent of the camera and exposure.
uniform sampler2D hitSurface,kernels;
uniform vec3 axisX,axisY,axisZ;
uniform vec2 pixel;
uniform mat4 viewProjection;

vec3 decodeSurface(vec2 v){
    vec3 n=vec3(v,1.-abs(v.x)-abs(v.y));
    if(n.z<0.)n.xy=(1.-abs(n.yx))*mix(vec2(-1.),vec2(1.),step(vec2(0.),n.xy));
    return normalize(n);
}
vec3 relativePoint(vec2 ndc,float z){
    vec2 uv=ndc+pixel;
    return z*(axisZ+uv.x*axisX+uv.y*axisY);
}
vec3 metricDiffusion(ivec2 at,vec3 initial){
    ivec2 size=textureSize(hitSurface,0);
    vec4 hit=texelFetch(hitSurface,at,0);
    if(hit.w<.5)return vec3(0.);
    int layer=(int(hit.w)-1)&127;
    vec2 ndc=gl_FragCoord.xy*2./vec2(size)-1.;
    vec3 center=relativePoint(ndc,hit.z);
    vec3 normal=decodeSurface(hit.xy);
    vec3 right=normalize(cross(normal,abs(normal.z)<.95?vec3(0,0,1):vec3(1,0,0)));
    vec3 up=cross(normal,right);
    vec3 energy=vec3(0.),weights=vec3(0.);
    int rings=textureSize(kernels,0).x;
    for(int i=0;i<rings;i++){
        vec4 tap=texelFetch(kernels,ivec2(i,layer),0);
        float a=angle+float(i)*2.39996323;
        vec4 shift=viewProjection*vec4(tap.x*(right*cos(a)+up*sin(a)),0.);
        for(int side=-1;side<=1;side+=2){
            vec4 offset=float(side)*shift;
            if(hit.z+offset.w<.0001)continue;
            vec2 target=(ndc*hit.z+offset.xy)/(hit.z+offset.w);
            vec2 pos=(target*.5+.5)*vec2(size)-.5;
            if(any(lessThan(pos,vec2(-1.)))||any(greaterThanEqual(pos,vec2(size))))continue;
            vec2 f=fract(pos);
            for(int j=0;j<4;j++){
                ivec2 stepXY=ivec2(j&1,j>>1);
                ivec2 cell=ivec2(floor(pos))+stepXY;
                if(any(lessThan(cell,ivec2(0)))||any(greaterThanEqual(cell,size)))continue;
                vec4 neighbor=texelFetch(hitSurface,cell,0);
                if(neighbor.w!=hit.w)continue;
                vec3 n=decodeSurface(neighbor.xy);
                vec2 uv=(vec2(cell)+.5)*2./vec2(size)-1.;
                vec3 delta=relativePoint(uv,neighbor.z)-center;
                float height=abs(dot(delta,normal));
                float separation=length(delta);
                float support=smoothstep(.22,.85,dot(n,normal))*
                    (1.-smoothstep(.00006+.055*separation,.00019+.24*separation,height));
                vec2 bilinear=mix(1.-f,f,vec2(stepXY));
                vec3 weight=tap.yzw*(support*bilinear.x*bilinear.y);
                energy+=weight*(texelFetch(irradiance,cell,0).rgb-initial);
                weights+=weight;
            }
        }
    }
    // Normalize only by accepted samples. A constant field and a zero
    // length channel have exactly zero change even on an open silhouette.
    return energy/max(weights,vec3(1.e-7));
}
