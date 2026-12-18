#version 430
uniform sampler2D hdr;
uniform float bloom,grain;
uniform uint frame;
uniform vec2 size;
in vec2 st;
layout(location=0) out vec4 outColor;
layout(location=1) out uvec4 pqOutput;
uniform bool writePQ;
// BT.2087 linear 709 to linear 2020, then apply our virtual display
// rendering transform and inverse BT.2100 PQ EOTF. 1.0 -> 203 cd/m2.
vec3 gradePQ(vec3 x){
    const mat3 wide=mat3(.62740390,.06909729,.01639144,
                         .32928304,.91954040,.08801331,
                         .04331307,.01136232,.89559525);
    vec3 nits=1000.*(1.-exp(-.2269006*max(wide*x,vec3(0.))));
    const float m1=2610./16384.,m2=2523./32.;
    const float c1=3424./4096.,c2=2413./128.,c3=2392./128.;
    vec3 f=pow(clamp(nits*.0001,vec3(0.),vec3(.1)),vec3(m1));
    return pow((c1+c2*f)/(1.+c3*f),vec3(m2));
}

uint hash(uint a) {
    a^=a>>16u; a*=0x7feb352du; a^=a>>15u;
    a*=0x846ca68bu; a^=a>>16u; return a;
}
vec3 develop(vec3 x){
    // Device response with a soft shoulder and a neutral highlight roll-off.
    float luma=dot(x,vec3(.2126,.7152,.0722));
    x=mix(x,vec3(luma),.078+.223*smoothstep(1.48,5.,luma));
    x=(x*(2.43*x+.106))/(x*(2.472*x+.806)+.274);
    x=max(vec3(.0),x-.00052);
    return mix(12.92*x,1.055*pow(x,vec3(1./2.4))-.055,step(.0031308,x));
}
vec3 tent(vec2 q,float l){
    vec2 h=exp2(l)*.496/size;
    return .25*(textureLod(hdr,q+h,l).rgb+textureLod(hdr,q-h,l).rgb
          +textureLod(hdr,q+vec2(h.x,-h.y),l).rgb+textureLod(hdr,q+vec2(-h.x,h.y),l).rgb);
}
void main(){
    vec2 offset=st-.5;
    float r=dot(offset,offset);
    vec2 uv=st;
    vec3 raw=textureLod(hdr,uv,0).rgb;
    float level=clamp(log2(size.y/480.),.0,2.4);
    vec3 veiling=(tent(uv,level+1.01)*.444+tent(uv,level+2.32)*.287
           +tent(uv,level+3.46)*.153+tent(uv,level+4.57)*.082+tent(uv,level+5.73)*.034);
    vec3 radiance=mix(raw,veiling,bloom)*(1.-.4*r);
    vec3 film=develop(radiance);
    uint seed=hash(uint(gl_FragCoord.x)*107881u+uint(gl_FragCoord.y)*189781u+frame*41149u);
    float noise=(float(seed)*2.32830643e-10+float(hash(seed))*2.32830643e-10-1.);
    float y=dot(film,vec3(.2126,.7152,.0722));
    film+=noise*(grain*2.15*(.22+sqrt(y))+.0031);
    outColor=vec4(clamp(film,0.,1.),1.);
    if(writePQ){
        vec3 rgb=gradePQ(radiance);
        rgb+=noise*(grain*.43+.00052)*min(1.,y*16.);
        pqOutput=uvec4(floor(clamp(rgb,0.,.7518271)*65535.+.5),65535u);
    }
}
