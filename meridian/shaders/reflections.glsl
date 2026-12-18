vec3 pathRadiance(vec3 origin,vec3 D,float rough,float backGain){
    float t=740.;int inst;
    int j=intersectAll(origin,D,false,t,inst);
    if(j==-1)return reflectedSky(D,rough);
    Primitive face=faces[j];
    vec3 nn=faceNormal(face)*mat3(models[inst].inv);
    bool back=dot(nn,D)>0.;
    if(back)nn=-nn;
    vec3 base=coating(face);
    if(base.r<0.)return abs(base)*(back?backGain:1.)*1.6;
    float nl=max(.0,dot(nn,sun));
    if(nl>.0)nl*=visible(origin+D*t+nn*.002,sun);
    float sphere=clamp(1.-max(.0,edge*edge),0.,1.);
    float nd=clamp((dot(nn,fillDir)+.25)*.75,0.,1.);
    return base*(sunlight*nl+ambient+fill*sphere*nd+.056);
}
