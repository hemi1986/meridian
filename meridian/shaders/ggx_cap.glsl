#ifndef GGX_CAP
#define GGX_CAP
// Cap construction follows Dupuy and Benyoub, doi:10.1111/cgf.14867.
struct Glint {
    vec3 dir;
    vec3 throughput;
    float pdfPi;
};
Glint microfacet(vec3 N,vec3 V,vec3 f0,float nv,float a2,vec2 xi){
    float a=sqrt(a2);
    // Stretch to the unit hemisphere in the shading frame. A uniform
    // direction on its visible spherical cap fixes the projected normal.
    vec3 W=normalize(a*V+(1.-a)*nv*N);
    float z=1.-xi.x*(1.+dot(N,W));
    vec3 U=normalize(cross(N,abs(N.z)<.95?vec3(0,0,1):vec3(1,0,0)));
    float phi=TAU*xi.y;
    vec3 cap=z*N+sqrt(max(0.,1.-z*z))*(U*cos(phi)+cross(N,U)*sin(phi));
    vec3 q=W+cap;
    vec3 H=normalize(a*q+(1.-a)*max(1.e-7,dot(N,q))*N);
    vec3 L=reflect(-V,H);
    float nl=max(0.,dot(N,L)),nh=sat(dot(N,H));
    float sv=sqrt(nv*nv*(1.-a2)+a2);
    float sl=sqrt(nl*nl*(1.-a2)+a2);
    float D=a2/sq(nh*nh*(a2-1.)+1.);
    // The projected area of visible microfacets cancels with the
    // Jacobian of reflection, leaving D / (2 pi (nv + sv)).
    float density=D/(2.*(nv+sv));
    vec3 weight=fresnel(f0,sat(dot(V,H)))*(nl*(nv+sv)/max(.00001,nl*sv+nv*sl));
    return Glint(L,weight,density);
}
#endif
