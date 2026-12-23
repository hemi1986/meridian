// C is the current homogeneous point, F=C+D is the future one.
// The vertex stage forms D *before* interpolation. For a stationary surface
// this gives zero, irrespective of how a GPU rounds an interpolated position.
// The perspective weights must be those of C. Keep D.w for dolly and rotation.
vec2 flowPixels(vec3 stepXYW, float invFutureW, vec2 dimensions){
    vec2 ndc=gl_FragCoord.xy*(2./dimensions)-1.;
    return (stepXYW.xy-ndc*stepXYW.z)*(.5*dimensions*invFutureW);
}
