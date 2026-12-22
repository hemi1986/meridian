// The depth map is orthographic along the full fall vector, including wind.
uniform sampler2D shelter;
uniform mat4 rainView;
uniform vec3 volumeCenter,volumeSize;
uniform float rainfall;
float roofHeight(vec3 point){
    vec2 uv=(rainView*vec4(point,1.)).xy*.5+.5;
    float z=textureLod(shelter,uv,0.).x;
    return (2.*z-1.-rainView[3][2])/rainView[1][2];
}
