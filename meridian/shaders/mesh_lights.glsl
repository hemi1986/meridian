// Draw one point on emissive geometry at the current diffuse vertex.
// This pass works within one mesh. Binding 4 is free until camera rays.
layout(std430,binding=4) readonly buffer MeshLightTable {uvec2 emitters[];};
uniform int emitterCount;

const float codeScale=2.3283064365386963e-10;

// Entries are ordered both by triangle ID and by cumulative probability.
int lightIndex(uint value,int column){
    int lo=0,hi=emitterCount;
    while(lo<hi){
        int mid=(lo+hi)>>1;
        if(emitters[mid][column]<value)lo=mid+1;
        else hi=mid;
    }
    return lo;
}

float intervalMass(int i){
    if(i==0)return float(emitters[0].y)+1.;
    return float(emitters[i].y-emitters[i-1].y);
}

// For a cosine-weighted receiver the area and cosine samples each add
// Le * pCos / (pCos + pArea * r^2/abs(cosEmitter)). Multiplication by
// the triangle's double area avoids both normalising and dividing by it.
float meshShare(int i,Primitive light,vec3 normal,vec3 d,float distance){
    vec3 crossArea=cross(light.e.xyz,light.f.xyz);
    float projected=max(dot(normal,d),0.)*abs(dot(crossArea,d));
    float density=intervalMass(i)*codeScale;
    return projected/(projected+TAU*density*distance*distance);
}

float cosineShare(int j,Primitive hit,vec3 normal,vec3 d,float distance){
    if(emitterCount==0)return 1.;
    int i=lightIndex(uint(j),0);
    if(i>=emitterCount||emitters[i].x!=uint(j))return 1.;
    return meshShare(i,hit,normal,d,distance);
}

vec3 meshSample(vec3 p,vec3 n,uint receiver,uint sampleId,uint bounce,out int channel){
    channel=0;
    if(emitterCount==0)return vec3(0.);
    // Use a separate stream. Switching the proposal on keeps all the
    // path directions, panel samples and AO of the control unchanged.
    uint key=hash(receiver*0x85ebca6bu+bounce*0x9e3779b9u+0x34f1d7b3u);
    uint code;
    vec2 uv;
    if(bounce==0u){
        code=bitfieldReverse(sampleId)^key;
        uv.y=fract((float(sampleId)+.5)/float(samples)+float(hash(key))*codeScale);
    }else{
        key=hash(sampleId^key);
        code=hash(key+0xa1e3bd5du);
        uv.y=float(hash(key+0xd2fc4155u))*codeScale;
    }
    int i=lightIndex(code,1);
    // Reuse the uniform position INSIDE the chosen interval as one
    // barycentric dimension. Jitter inside a single code for tiny faces.
    uint lower=i>0?emitters[i-1].y+1u:0u;
    float jitter=float(hash(sampleId+key+0x35cc9f2fu))*codeScale;
    uv.x=(float(code-lower)+jitter)/intervalMass(i);
    uv=clamp(uv,vec2(1e-7),vec2(.9999999));
    int j=int(emitters[i].x);
    Primitive lamp=faces[j];
    float r=sqrt(uv.x);
    vec3 delta=(lamp.a.xyz-p)+r*((1.-uv.y)*lamp.e.xyz+uv.y*lamp.f.xyz);
    float distance=length(delta);
    if(distance<.00028||distance>=512.||dot(n,delta)<=0.)return vec3(0.);
    vec3 d=delta/distance;
    float last=min(512.,distance*1.0001+.0005);
    // The chosen face must be the nearest hit, including on masked
    // lights. A nearer face on the same lamp is a different endpoint.
    int reached=traceMesh(first,endNode,p,d,false,last);
    if(reached!=j)return vec3(0.);
    channel=circuitOf(j);
    return abs(coating(lamp))*meshShare(i,lamp,n,d,last);
}
