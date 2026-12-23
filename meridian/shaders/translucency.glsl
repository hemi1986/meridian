// Single straight light segment through a closed dielectric shell. The
// exit at the viewer is diffuse. No refraction or background image lookup.
vec3 transmittedLight(vec3 x,vec3 front,vec3 direction,float limit,vec3 incident,
                      vec3 lengthM,vec3 weight){
    float outCos=-dot(front,direction);
    if(outCos<=.0001||limit<=0.||!any(greaterThan(incident,vec3(0.))))return vec3(0.);
    // Keep the near cutoff small relative to millimetre shells but larger
    // than several position ulps. Ordinary shadow rays retain their bias.
    vec3 ab=max(abs(x),abs(eye));
    float nearT=max(.000012,max(max(ab.x,ab.y),ab.z)*.0000012)/max(.09,outCos);
    float t=min(limit,16.*max(lengthM.x,max(lengthM.y,lengthM.z)));
    int owner;
    int j=intersectRange(x,direction,false,t,owner,-1,nearT);
    if(j<0||owner!=selfIndex||(surfaceTag(j)>>3)!=kind)return vec3(0.);
    vec3 nBack=faceNormal(faces[j])*mat3(models[owner].inv);
    float inCos=dot(nBack,direction);
    if(inCos<=.0001)return vec3(0.);
    // A separate ray tests everything between the opposite surface and the
    // emitter, including other folds or disconnected islands of this model.
    vec3 b=x+t*direction;
    float remaining=limit-t;
    float cutoff=nearT*outCos/max(.09,inCos);
    if(intersectRange(b,direction,true,remaining,owner,-1,cutoff)>=0)return vec3(0.);
    float entry=.961*(1.-pow5(1.-clamp(inCos,0.,1.)));
    vec3 attenuation=exp(-t/max(lengthM,vec3(.000001)));
    float vis=lightThrough(b,direction,remaining);
    return incident*weight*attenuation*(min(inCos,outCos)*entry*vis);
}
