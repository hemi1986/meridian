#version 430
uniform mat4 viewProjection;
uniform vec3 source;
uniform float age,bottom,pitch,speed,flight,flow,duration,phase,fall;
uniform vec2 downhill, originUV;
uniform sampler2D waterGrid;
uniform int part;
out vec3 p,n;
out vec2 meter;
out float thickness, moisture;
const float tau=6.28318530718;
const float gravity=9.81;
float discharge(float t){
    float gate=smoothstep(0.,.043,t)*smoothstep(0.,.127,duration-t);
    return gate*(1.+.17*sin(t*11.)+.09*sin(t*28.)+.045*sin(t*53.));
}
float pick(float x){
    x=fract(x*.1031);x*=x+33.33;return fract((x+x)*x);
}
void main(){
    int v=gl_VertexID;
    int w=textureSize(waterGrid,0).x;
    vec2 side=vec2(downhill.y,-downhill.x);
    mat2 basis=mat2(side,downhill);
    float h=source.y-bottom;
    moisture=1.;
    if(part==0){
        int last=textureSize(waterGrid,0).y/2-1;
        ivec2 ij=ivec2(v%w,min(last,v/w));
        vec4 a=texelFetch(waterGrid,ij,0);
        vec4 b=texelFetch(waterGrid,ij+ivec2(0,textureSize(waterGrid,0).y/2),0);
        vec4 q=mix(a,b,phase);
        meter=originUV+vec2(ij)*pitch;
        thickness=q.x;
        moisture=q.w;
        vec2 st=source.xz+basis*meter;
        p=vec3(st.x,bottom+.00018+q.x,st.y);
        vec2 slope=basis*q.yz;
        n=normalize(vec3(-slope.x,1.,-slope.y));
        if(v/w>last){
            // Continue the flux of the last wet row in a short ballistic
            // sheet. Opaque bars interrupt its visible fall into the well.
            float t=.1*float(v/w-last)*sqrt(2.*fall/gravity);
            float velocity=sqrt(gravity*max(0.,q.x));
            float vertical=t*gravity;
            p.xz+=downhill*(t*velocity);
            p.y-=.5*t*vertical;
            meter.y+=t*velocity;
            n=normalize(vec3(downhill.x*vertical,velocity,downhill.y*vertical));
            moisture=smoothstep(.00007,.00038,q.x);
            thickness=q.x*velocity/max(.0001,length(vec2(velocity,vertical)));
        }
    }else if(part==1){
        // Parcel age follows its free fall. The jet narrows as it accelerates.
        float t=flight*float(v/15)/76.;
        float s=speed*t+.5*gravity*t*t;
        float a=tau*float(v%15)/14.;
        float power=discharge(age-t);
        float radius=sqrt(flow*power/(3.14159265*(speed+gravity*t)));
        float u=age-t;
        float amp=smoothstep(.0,.13,s);
        float rim=.09*sin(181.*u+3.*a)+.15*sin(212.*u-2.*a)+.105*cos(317.*u+a);
        float ripple=.033*sin(83.*u+a*2.)+amp*rim;
        vec2 bend=amp*vec2(.00144*sin(117.*u),.00127*cos(92.*u));
        vec2 d=vec2(cos(a),sin(a));
        vec2 site=source.xz+bend+radius*(1.+ripple)*d;
        p=vec3(site.x,source.y-s+.00045,site.y);
        float turn=.23*amp*cos(181.*u+3.*a)-.24*amp*cos(212.*u-2.*a);
        float slope=.049*sin(91.*u)+amp*(.31*sin(293.*u)+.25*cos(212.*u-a*2.)+.12*sin(387.*u+a));
        n=normalize(vec3(d.x+d.y*turn,slope,d.y-d.x*turn));
        thickness=radius;
        meter=vec2(a,s);
    }else if(part==3){
        // The small flared lip at the foot of the stream. Its ragged edge
        // momentarily rolls up before issuing the ballistic splash drops.
        float a=tau*float(v%49)/48.;
        float t=float(v/49)/8.;
        float u=age-flight;
        float rate=discharge(u);
        vec2 d=vec2(cos(a),sin(a));
        float w=.56+.2*sin(a*7.+u*31.)+.17*cos(a*11.-u*63.)+.08*sin(a*17.+u*78.);
        float r=.0038+(.022+.021*w)*t;
        float h=sin(t*3.14159265);
        float y=.0035+.004*(1.-t)+h*(.003+w*w*.012)*rate;
        vec2 site=source.xz+d*r;
        p=vec3(site.x,bottom+y,site.y);
        float tilt=-.98*cos(3.14159265*t)+.56*sin(17.*a+46.*u);
        n=normalize(vec3(d.x*tilt,.75,d.y*tilt));
        meter=vec2(a,t);
        thickness=rate*.0015;
    }else{
        // Each instance follows the same ballistic arc regardless of render order.
        float id=float(gl_InstanceID);
        float t=mod(age+pick(id+3.1)*.321,.321);
        float key=id+71.*floor((age+pick(id+3.1)*.321)/.321);
        float a=tau*pick(key+.17);
        float v0=.17+1.18*pow(pick(key+18.),2.);
        float speedR=.17+.83*pick(key+21.);
        float power=discharge(age-flight-t);
        float radius=(.00051+.00177*pick(key+31.))*min(1.,power);
        vec2 site=source.xz+vec2(cos(a),sin(a))*(.012+t*speedR);
        float y=.004+v0*t-.5*gravity*t*t;
        if(y<0.)radius=0.;
        float lon=tau*float(v%9)/8.;
        float lat=(float(v/9)/5.-.5)*tau*.5;
        n=vec3(cos(lon)*cos(lat),sin(lat),sin(lon)*cos(lat));
        p=vec3(site.x,bottom+y,site.y)+radius*n*vec3(1.,1.38,1.);
        thickness=radius;
        meter=site-source.xz;
    }
    gl_Position=viewProjection*vec4(p,1.);
}
