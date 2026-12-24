// Additional exposure on a weathered prop. Coordinates are in upright object metres.
// No screen noise or frame counter. The pressure mask comes from the actual impacts.
void ageFinish(int substrate, inout vec3 base, inout vec3 N, inout float rough,
               inout float metal, inout float coat, inout float cavity){
    vec3 x=localPoint;
    vec3 dx=dFdx(x), dy=dFdy(x);
    vec3 w=abs(cross(dx,dy));
    w/=max(max(w.x,max(w.y,w.z)),1.e-18);
    w*=w;
    w/=max(dot(w,vec3(1)),1.e-12);
    float px=max(max(length(dx),length(dy)),1.e-6);
    float bend=max(length(dFdx(n))/max(length(dx),1.e-6),
                   length(dFdy(n))/max(length(dy),1.e-6));
    float edge=smoothstep(12.,102.,bend);
    float stress=aging.x;
    float age=aging.y;
    float sheltered=1.-smoothstep(.06,.68,gi.a);
    Stock spots=stockAt(x*.968,w);
    Stock flecks=stockAt(x*5.916+.187,w);
    Stock grit=stockAt(x*19.312+.592,w);
    vec2 side=vec2(x.x+.781*x.z,x.y);
    vec4 cloud=texture(randomMap,(side+vec2(.085*x.y,x.z*.659))*.438+.109);
    vec2 drip=vec2(side.x+.003*(cloud.x-.5)+.002*spots.corrosion,side.y);
    vec4 trail=texture(randomMap,drip*vec2(2.92,.133)+.817);
    float run=smoothstep(.561,.853,.82*trail.x+.18*cloud.w+.091*flecks.corrosion)*(1.-w.y);
    float field=.55*spots.corrosion+.284*flecks.corrosion+.166*cloud.x;
    float soil=sat(.115+.53*sheltered+.347*run+.61*(.62-cloud.x)+.26*(.51-spots.corrosion));
    float powder=age*sat(.157+.63*soil+.17*stress+.59*max(N.y,0.)*(.46+.47*cloud.w));
    float fleck=sat(.46*grit.scar+.49*flecks.scar+.36*spots.scar);
    float scour=sat(.29*edge+.41*stress+.23*spots.scar);
    float aa=.012+min(.061,px*8.);
    float height=-.000059*age*fleck;
    float tooth=.061*age;
    bool paint=substrate==CAST||substrate==ENAMEL||substrate==FASCIA||substrate==LIVERY||
               substrate==CARPAINT||substrate==LACQUER||substrate==PORCELAIN||substrate==PRESSED;
    bool alloy=substrate==ZINC||substrate==STEELWORK||substrate==BRIGHTWORK||substrate==TINPLATE||
               substrate==BRASS||substrate==COPPER;
    // Fallen dust loses its clear reflection first, before the coating breaks.
    base*=1.-age*(.266*soil+.138*run);
    base=mix(base,vec3(.243,.196,.137)*(.4+.82*cloud.a),.233*powder);
    rough=mix(rough,.791,.52*powder);
    metal*=1.-.6*powder;
    coat*=1.-.83*powder;
    if(paint||alloy){
        float fatigue=field+.103*run+.054*sheltered+.137*edge+.211*stress+
                      .13*flecks.scar+.112*spots.scar+.096*grit.scar;
        float onset=(paint?.941:.886)-age*.237;
        float halo=age*edgeBand(fatigue,onset-.142,onset-.038,aa);
        float primer=age*edgeBand(fatigue,onset-.059,onset-.017,aa);
        float lost=edgeBand(fatigue,onset-.007,onset+.019,aa)*smoothstep(0.,.61,age);
        float bright=age*sat((scour+.44*edge)*smoothstep(.48,.84,1.-cloud.w+.32*spots.scar));
        float corrosion=sat(.52*grit.corrosion+.26*flecks.corrosion+.25*cloud.w);
        vec3 oxide=mix(vec3(.016,.006,.003),vec3(.307,.079,.014),smoothstep(.28,.756,corrosion));
        vec3 stain=vec3(.246,.102,.034);
        if(substrate==COPPER||substrate==BRASS){
            oxide=mix(vec3(.032,.067,.039),vec3(.148,.285,.212),corrosion);
            stain=vec3(.119,.161,.072);
        }else if(substrate==ZINC){
            oxide=mix(vec3(.062,.066,.059),vec3(.394,.381,.337),corrosion);
        }
        base=mix(base,stain,halo*(.203+.29*run));
        if(paint)base=mix(base,mix(vec3(.091,.063,.036),vec3(.428,.339,.203),grit.corrosion),.81*primer);
        vec3 under=mix(oxide,vec3(.385,.342,.276),bright);
        base=mix(base,under,lost);
        rough=mix(rough,.872-.57*bright,lost);
        metal=mix(metal,.078+.792*bright,lost);
        coat*=1.-primer;
        // A thin lifted paint lip above a recessed, deeply pitted substrate.
        height+=.00023*primer-.00057*lost-.00017*lost*grit.corrosion;
        tooth+=.25*lost+.046*primer;
        cavity*=1.-.19*lost*fleck;
    }else if(substrate==LEATHER||substrate==TEXTILE||substrate==VULCANIZED||substrate==GUM||substrate==PHENOLIC){
        vec2 st=w.y>.52?x.xz:w.x>.52?x.zy:x.xy;
        float folds=texture(randomMap,st*vec2(.968,3.8)+.12).a;
        float crack=age*edgeBand(folds+.27*stress+.11*fleck,.912,.984,aa);
        float rub=age*edgeBand(field+.174*edge+.188*stress+.194*spots.scar,.694,.754,aa);
        vec3 fibres=(substrate==LEATHER||substrate==TEXTILE)?vec3(.275,.148,.066):vec3(.082,.073,.064);
        base=mix(base,fibres*(.61+.56*grit.corrosion),.78*rub);
        base*=1.-.65*crack;
        rough=mix(rough,.87,.82*rub+.15*crack);
        height-=.00057*crack+.00023*rub;
        tooth+=.12*rub;
    }else{
        float grain=age*edgeBand(field+.173*edge+.12*fleck,.622,.821,aa);
        base=mix(base,vec3(.138,.087,.048),grain*.69);
        rough=mix(rough,.898,grain);
        height-=grain*.00061;
        tooth+=.21*grain;
    }
    vec3 slope=tooth*grit.slope+.083*age*flecks.slope;
    vec2 d=vec2(dot(dx,slope),dot(dy,slope))-vec2(dFdx(height),dFdy(height));
    N=normalize(N+slopeFrame(N,d));
}
