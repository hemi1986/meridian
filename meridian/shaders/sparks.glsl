// One visibility ray per selected hot parcel. Bound the apparent solid angle
// at very short range and do not test geometry beyond the light itself.
uniform int sparkCount;
uniform vec4 sparkPositions[8],sparkPower[8];
vec3 sparkSample(int i,vec3 point,out vec3 L,out float distanceToLight,out float spread){
    vec3 d=sparkPositions[i].xyz-point;
    float r=sparkPositions[i].w;
    float d2=max(dot(d,d),1.e-10);
    L=d*inversesqrt(d2);
    distanceToLight=max(.0,sqrt(d2)-r);
    float inv=1./(d2+max(2.5e-5,r*r));
    spread=min(.55,r*r*inv);
    return sparkPower[i].rgb*inv;
}
