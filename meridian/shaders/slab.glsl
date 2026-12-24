// Camera transmission through parallel glass. The incoming and outgoing
// air rays are parallel. At a given scene Z their projected separation is
// the projected lateral shift divided by Z, even with a shifted aperture.
uniform sampler2D underColor,underDepth;
uniform mat4 viewProjection;
uniform vec2 glassZ;
uniform float thickness;
uniform vec3 absorption;

float sampleZ(ivec2 cell){
    float z=texelFetch(underDepth,cell,0).r;
    return glassZ.y/(2.*z-1.+glassZ.x);
}
vec3 glassBackground(vec3 path, vec2 slope){
    ivec2 size=textureSize(underColor,0);
    vec2 resolution=vec2(size);
    vec2 start=gl_FragCoord.xy;
    vec3 clear=texelFetch(underColor,ivec2(start),0).rgb;
    vec4 delta=viewProjection*vec4(path,0.);
    vec2 shift=(delta.xy+delta.ww)*(.5*resolution)-start*delta.w;
    float front=1./gl_FragCoord.w;
    float back=front+delta.w;
    if(back<=0.||dot(shift,shift)<1.e-12)return clear;
    vec2 at=start;
    // Solve against the film's depth buffer rather than a fixed image warp.
    // Fall back to the original sample outside the sensor or under occlusion.
    float distanceZ=back;
    float previous=0.;
    for(int j=0;j<4;j++){
        at=start+shift/distanceZ;
        if(any(lessThan(at,vec2(.5)))||any(greaterThan(at,resolution-.5)))return clear;
        ivec2 cell=ivec2(at);
        float z=sampleZ(cell);
        float planeZ=front+dot(vec2(cell)+.5-start,slope);
        if(z<planeZ-.0001)return clear;
        float nextZ=max(z,back);
        if(length(start+shift/nextZ-at)<.18){
            distanceZ=nextZ;
            break;
        }
        // At a silhouette a step to the distant wall may point back at
        // the nearer object. Use the projected near edge in either direction
        // and extend the immediately adjacent wall into newly revealed space.
        if(previous>0. && length(shift*(1./nextZ-1./previous))<.22){
            distanceZ=min(distanceZ,nextZ);
            break;
        }
        previous=distanceZ;
        distanceZ=nextZ;
    }
    at=start+shift/distanceZ;
    if(any(lessThan(at,vec2(.5)))||any(greaterThan(at,resolution-.5)))return clear;
    // Do not leak a nearer depth discontinuity into a distant sample.
    ivec2 lower=ivec2(floor(at-.5));
    vec2 blend=fract(at-.5);
    float valid=0.;
    vec3 sum=vec3(0.);
    for(int i=0;i<4;i++){
        ivec2 off=ivec2(i&1,i>>1);
        ivec2 cell=min(lower+off,size-1);
        vec2 uv=vec2(cell)+.5;
        float z=sampleZ(cell);
        if(z<front+dot(uv-start,slope)-.0001)continue;
        if(z<distanceZ && length(start+shift/z-at)>1.35)continue;
        vec2 part=mix(1.-blend,blend,vec2(off));
        float w=part.x*part.y;
        valid+=w;
        sum+=w*texelFetch(underColor,cell,0).rgb;
    }
    return sum+clear*max(0.,1.-valid);
}
void polarised(float r,vec3 a,inout vec3 refl,inout vec3 trans){
    float F=r*r;
    vec3 t=a*((1.-F)*(1.-F))/max(vec3(1.e-7),1.-a*a*(F*F));
    trans+=.5*t;
    refl+=.5*F*(1.+a*t);
}
vec3 frosted(vec3 base,vec2 slope,vec2 xi){
    ivec2 size=textureSize(underColor,0);
    float front=1./gl_FragCoord.w;
    float back=sampleZ(ivec2(gl_FragCoord.xy));
    float spread=frost*frost*.105*float(size.y)*clamp(1.-front/back,0.,1.);
    vec3 sum=base;
    float weight=1.;
    for(int i=0;i<12;i++){
        float angle=2.39996323*float(i)+TAU*xi.y;
        float radius=spread*sqrt((float(i)+xi.x)/12.);
        ivec2 cell=ivec2(gl_FragCoord.xy+radius*vec2(cos(angle),sin(angle)));
        if(any(lessThan(cell,ivec2(0)))||any(greaterThanEqual(cell,size)))continue;
        float planeZ=front+dot(vec2(cell)+.5-gl_FragCoord.xy,slope);
        if(sampleZ(cell)<=planeZ+.0001)continue;
        sum+=texelFetch(underColor,cell,0).rgb;
        weight+=1.;
    }
    return sum/weight;
}
vec3 throughSlab(vec3 V,vec3 axis,vec3 reflectedLight,vec3 scatter,float haze,vec2 slope,vec2 xi){
    // Air -> dielectric -> air. Infer the index ratio from normal reflectance.
    float r=sqrt(reflectance),eta=(1.-r)/(1.+r);
    float c=clamp(dot(axis,V),1.e-5,1.);
    float k=sqrt(max(1.e-10,1.-eta*eta*(1.-c*c)));
    vec3 direction=-V*eta+axis*(eta*c-k);
    float distanceInGlass=thickness/k;
    vec3 a=exp(-absorption*distanceInGlass);
    vec3 T=vec3(0.),F=vec3(0.);
    // Sum internal returns independently for both polarisations.
    polarised((eta*c-k)/(eta*c+k),a,F,T);
    polarised((c-eta*k)/(c+eta*k),a,F,T);
    vec3 bg=glassBackground(direction*distanceInGlass,slope);
    if(frost>0.)bg=frosted(bg,slope,xi);
    return F*reflectedLight+T*mix(bg,scatter,haze);
}
