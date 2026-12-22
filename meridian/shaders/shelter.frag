#version 430
in vec2 q;
uniform vec2 extent;
uniform float corner;
void main(){
    if(length(max(abs(q)-extent+corner,0.))>corner)discard;
}
