vec3 develop(vec3 x){
    // Device response with a soft shoulder and a neutral highlight roll-off.
    float luma=dot(x,vec3(.2126,.7152,.0722));
    x=mix(x,vec3(luma),.078+.223*smoothstep(1.48,5.,luma));
    x=(x*(2.43*x+.106))/(x*(2.472*x+.806)+.274);
    x=max(vec3(.0),x-.00052);
    return mix(12.92*x,1.055*pow(x,vec3(1./2.4))-.055,step(.0031308,x));
}
