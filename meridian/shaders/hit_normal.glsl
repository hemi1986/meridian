// Secondary rays use the same interpolated normals as the primary hit.
// Leave untagged triangles, dynamic meshes and alpha masks on flat normals.
uniform bool smoothHits;
vec3 normalOfCorner(float value){
    vec2 uv=vec2(mod(value,4096.),floor(value/4096.))/2047.-1.;
    vec3 n=vec3(uv,1.-dot(abs(uv),vec2(1.)));
    float t=max(-n.z,0.);
    n.xy+=mix(vec2(t),vec2(-t),greaterThanEqual(uv,vec2(0.)));
    return normalize(n);
}
vec3 hitDirection(int j,int inst,vec3 point){
    mat4 inv=models[inst].inv;
    Primitive g=faces[j];
    vec3 fallback=faceNormal(g);
    if(!smoothHits)return fallback*mat3(inv);
    int ix=maskedTriangles[j];
    if(ix>=-1)return fallback*mat3(inv);
    vec3 packedN=maskCorners[-2-ix].xyz;
    vec3 r=(inv*vec4(point,1.)).xyz-g.a.xyz;
    vec3 n=cross(g.e.xyz,g.f.xyz);
    float det=dot(n,n);
    if(det<1.e-20)return fallback*mat3(inv);
    vec2 b=vec2(dot(cross(r,g.f.xyz),n),dot(cross(g.e.xyz,r),n))/det;
    vec3 w=max(vec3(1.-b.x-b.y,b),vec3(0.));
    vec3 surface=w.x*normalOfCorner(packedN.x)+w.y*normalOfCorner(packedN.y)+w.z*normalOfCorner(packedN.z);
    if(dot(surface,fallback)<.024)return fallback*mat3(inv);
    return normalize(surface*mat3(inv));
}
