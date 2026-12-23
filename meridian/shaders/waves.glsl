// The wave table is supplied by lake.header(). k.xz in rad/m, omega in
// rad/s, amplitude in m. Keep one phase for depth, colour and forward motion.
#ifdef LAKE_WATER
vec2 waveVector(vec2 k,vec2 flow){
    vec2 axis=length(flow)>.001?normalize(flow):vec2(1.,0.);
    return k.x*axis+k.y*vec2(-axis.y,axis.x);
}
float wavePhase(vec2 p,float t,float phase,vec2 k,int i){
    float j=float(i+1);
    return dot(p,k)-t*waves[i].z+phase*(1.+j*.379)+j*j*2.137;
}
float waveDisplacement(vec2 p,float t,vec2 settings,vec2 wind,float cell){
    float height=0.;
    for(int i=0;i<longCount;i++){
        vec2 k=waveVector(waves[i].xy,wind);
        // Keep wavelengths resolved along both edges of an expanding grid.
        float weight=1.-smoothstep(1.34,2.81,max(abs(k.x),abs(k.y))*cell);
        height+=weight*waves[i].w*sin(wavePhase(p,t,settings.y,k,i));
    }
    return height*settings.x;
}
vec3 waveSlope(vec2 p,float t,vec2 settings,vec2 wind,vec2 dx,vec2 dy){
    vec3 slope=vec3(0.);
    for(int i=0;i<waveCount;i++){
        vec2 k=waveVector(waves[i].xy,wind);
        vec2 dq=vec2(dot(dx,k),dot(dy,k));
        float variance=dot(dq,dq);
        vec2 da=k*(settings.x*waves[i].w);
        // A Gaussian footprint matched to a box sample. Unresolved directions
        // contribute their missing mean-square slope to the specular width.
        float visible=exp(-variance*(1./24.));
        slope.xy+=da*(visible*cos(wavePhase(p,t,settings.y,k,i)));
        slope.z+=.5*dot(da,da)*(1.-visible*visible);
    }
    return slope;
}
#endif
