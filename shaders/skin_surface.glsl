// Skin between its painted chart and the microfacets. Pores, the net of
// fine furrows and the uneven ground under them are defined in millimetres
// on the chart, so they stay fixed to the body in every pose.
//
// Each feature is a Gaussian profile or a smooth wave. Its convolution with
// the projected pixel is evaluated here in closed form. The slopes a pixel
// cannot show widen the reflection instead. A highlight then keeps its
// breadth and energy from arm's length to the end of the street, and no
// feature is ever sampled finer than the footprint that sees it.

// The chart of the generated body. Row bands belong to separate parts.
const vec2 SKIN_CHART=vec2(1024.,8192.);

// The resident atlas keeps its 1:8 layout even on the smaller crowd
// levels. Nobody uses a square chart, including at lower resolutions.
bool nobodyChart(Vertex a) {
    if(a.tex.z<0.)return false;
    ivec2 size=mapSize(uint(a.tex.z));
    return size.x==size.y;
}

// Nobody's chart already contains relief in the tangent normal and does
// not share the resident's row bands. Read the low and high nibbles of
// normal.a separately before interpolation so film never spills into oil.
vec2 nobodyOil(uint word) {
    uint pair=mapWord(word)>>24u;
    return vec2(pair&15u,pair>>4u)/15.;
}

// lobu() and the reflection normal in Nobody's src/cizici/yuzey.wgsl.
// The generator stores the fourth root of the roughness product in the
// colour plane's alpha, and the local Fresnel coefficient at the vertices.
// EnglandRPG traces its own light sources and filters incident light.
void nobodySurface(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,vec3 smoothN,vec3 n,
                   out vec3 m,inout float roughness,inout float spec,out vec4 film) {
    vec4 uv=a.tex;
    uv.xy=a.tex.xy*h.b.x+b.tex.xy*h.b.y+c.tex.xy*h.b.z;
    Footprint fp=footprint(uv);
    uvec4 k=fp.taps+fp.stride;
    vec2 oil=mix(mix(nobodyOil(k.x),nobodyOil(k.y),fp.f.x),
                 mix(nobodyOil(k.z),nobodyOil(k.w),fp.f.x),fp.f.y);
    float y=.5*smoothstep(.1,.9,oil.x);
    float alpha=.92*sq(roughness);
    float share=mix(mix(.34+.3*oil.x,.8,y),.95,oil.y);
    film=vec4(max(.01,alpha*(.92-.27*y)),share,spec,1.);
    roughness=sqrt(min(alpha+.16,.7));
    vec3 slope=n-smoothN;
    m=normalize(smoothN+slope*mix(mix(1.6,1.15,oil.y),1.,smoothstep(.08,.24,length(slope))));
    m=normalize(m-d*max(0.,.10+dot(m,d)));
    float v=1.-clamp(dot(n,-d),0.,1.);
    spec=min(.34,spec+.45*v*sq(sq(v)));
}

struct SkinGrain {
    float chance, spread, depth; // pores: share of cells, sigma and depth in mm
    vec2 cells;                  // plates per mm along the two chart axes
    vec2 drawn;                  // weight of each axis in their distances
    float width, cut;            // furrows between them: sigma and depth in mm
    float dome, tilt;            // rise of each plate per mm, rms slope between plates
    float bed, grain;            // rms slope of the uneven bed and of the finer grain
    float oil;                   // share of the narrow lobe
    float finish;                // scale of the painted roughness
};

float skinBell(float x,float w) { return exp(-sq(x/w)); }

// Landmarks of the head in texels from the middle of the chart. The layout
// is the generator's own and does not move with a person's features.
SkinGrain headGrain(vec2 st) {
    float side=abs(st.x-512.),row=st.y;
    float nose=skinBell(side,46.)*smoothstep(338.,372.,row)*(1.-smoothstep(440.,530.,row));
    float wing=skinBell(side-58.,20.)*skinBell(row-385.,24.);
    float cheek=skinBell(side-150.,80.)*skinBell(row-405.,62.);
    float brow=skinBell(side,230.)*smoothstep(545.,600.,row)*(1.-smoothstep(740.,900.,row));
    float chin=skinBell(side,80.)*skinBell(row-225.,48.);
    float lid=skinBell(side-137.,84.)*skinBell(row-500.,40.);
    float ear=skinBell(side-440.,55.)*skinBell(row-495.,85.);
    vec2 mouth=vec2(side/88.,(row-309.)/27.);
    float lip=1.-smoothstep(.72,1.05,dot(mouth,mouth));
    float open=max(nose,.9*wing);
    SkinGrain g;
    g.chance=clamp(.46+.46*open+.30*cheek+.16*brow-.42*lid-.3*ear,0.,.95)*(1.-lip);
    g.spread=.080+.040*open+.032*cheek+.010*brow;
    g.depth=(.015+.043*open+.026*cheek+.010*brow+.010*chin)*(1.-.82*lid)*(1.-.6*ear);
    // Plates of the face are a little over half a millimetre across, the
    // folds of the lips long and upright. A size that changed from place to
    // place would shear the whole net, so it steps once, at the lip line.
    // The weights draw plates out along the brow and the lids instead.
    g.cells=lip>.5?vec2(1.30,.34):vec2(1.55,1.80);
    g.drawn=mix(vec2(1.),vec2(.72,1.38),max(.6*brow,lid)*(1.-lip));
    g.width=mix(.050,.105,lip);
    g.cut=(.0046-.0014*open+.0016*cheek+.0034*lid)*(1.-.45*ear);
    g.cut=mix(g.cut,.030,lip);
    g.dome=mix((.24+.06*cheek-.04*(open+brow+lid))*(1.-.4*ear),.10,lip);
    g.tilt=mix((.036+.008*cheek-.005*(open+brow))*(1.-.4*ear),.036,lip);
    g.bed=(.030+.018*cheek+.014*open)*(1.-.35*lid)*(1.-.45*ear);
    g.grain=(.038+.006*cheek+.012*open+.008*brow)*(1.-.4*ear)*(1.-.3*lip);
    g.oil=.030+.130*open+.085*brow+.045*chin+.020*cheek-.02*ear;
    g.oil=mix(g.oil,.14,lip);
    g.finish=1.12+.05*ear+.08*open+.02*brow;
    g.finish=mix(g.finish,1.12,lip);
    return g;
}

// Hands and feet carry larger plates between crossing furrows.
const SkinGrain WORKED_SKIN=SkinGrain(
    .20,.080,.012,vec2(.98,1.34),vec2(1.),.070,.0165,.26,.054,.034,.034,.020,1.14);
const SkinGrain COVERED_SKIN=SkinGrain(
    .38,.084,.014,vec2(1.10,1.45),vec2(1.),.062,.0088,.24,.044,.030,.032,.022,1.12);
const SkinGrain NECK_SKIN=SkinGrain(
    .24,.080,.013,vec2(1.35,1.90),vec2(1.),.052,.0080,.22,.040,.028,.034,.030,1.10);

// scale gives millimetres per texel along the two axes.
SkinGrain skinGrain(vec2 st,out vec2 scale) {
    if(st.y<1024.) {
        scale=vec2(.27,.32);
        return headGrain(st);
    }
    if(st.y<4608.) {
        scale=st.y>=3328.?vec2(.29,.19):vec2(.37,.24);
        return WORKED_SKIN;
    }
    scale=st.y<5632.?vec2(1.07,.75):(st.y<6656.?vec2(.535,.553):vec2(.80,.56));
    return COVERED_SKIN;
}

// Skin outside every chart holds its rest position in the two coordinates,
// as whole numbers of 24 bits. See packed() in tools/people/skin.py. Older
// fittings leave them at zero.
bool skinPlaced(Vertex a) { return a.tex.z==-1. && a.tex.x>0.; }
uint skinPart(Vertex a) { return (uint(a.tex.y)>>14u)&3u; }
vec3 skinRest(Vertex a) {
    uvec2 w=uvec2(a.tex.xy);
    return vec3(w.x&0xffffu,(w.x>>16u)|((w.y>>16u)<<8u),(w.y&0x3fffu)<<1u)*(1./32.);
}

uint skinHash(ivec2 cell,uint salt) {
    uint h=(uint(cell.x)*0x9e3779b1u)^(uint(cell.y)*0x85ebca77u+salt);
    h^=h>>15u; h*=0x2c1b3c6du;
    h^=h>>12u; h*=0x297a2d39u;
    return h^(h>>15u);
}
vec4 skinBytes(uint h) { return vec4((uvec4(h)>>uvec4(0u,8u,16u,24u))&255u)*(1./255.); }

// Gradient of value noise in cells, scaled to unit root mean square.
vec2 skinSwell(vec2 p,uint salt) {
    ivec2 c=ivec2(floor(p));
    vec2 f=p-vec2(c);
    vec4 v=vec4(skinHash(c,salt),skinHash(c+ivec2(1,0),salt),
                skinHash(c+ivec2(0,1),salt),skinHash(c+ivec2(1,1),salt))*(1./4294967296.);
    vec2 u=f*f*f*(f*(f*6.-15.)+10.),du=30.*f*f*(f-1.)*(f-1.);
    float k=v.x-v.y-v.z+v.w;
    return du*vec2(v.y-v.x+k*u.y,v.z-v.x+k*u.x)*2.35;
}

struct SkinRelief {
    vec2 slope;    // height gradient on the chart, mm per mm
    float hidden;  // mean square slope inside the footprint
    float cavity;  // 0 on open skin, 1 at the bottom of a deep pore
    float tone;    // pigment of single plates and their borders, zero on average
};

// Covariance of the pixel footprint in chart millimetres: xx, yy, xy.
SkinRelief skinRelief(vec2 q,vec3 spread,SkinGrain g) {
    SkinRelief r=SkinRelief(vec2(0.),0.,0.,0.);
    float reach=max(spread.x,spread.y);
    // Pores on a jittered lattice.
    const float pitch=1.02;
    float fade=1.-smoothstep(.20,.42,sqrt(reach+sq(g.spread))/pitch);
    if(fade>0. && g.chance>0.) {
        vec2 p=q/pitch;
        ivec2 base=ivec2(floor(p-.5));
        for(int k=0;k<4;k++) {
            ivec2 cell=base+ivec2(k&1,k>>1);
            uint h=skinHash(cell,0x51a7u);
            if(float(skinHash(cell,0x1c69u)>>8u)*(1./16777216.)>g.chance)continue;
            vec4 b=skinBytes(h);
            vec2 delta=q-(vec2(cell)+.5+.80*(b.xy-.5))*pitch;
            // A wide range of sizes. A few openings are clearly larger.
            float size=g.spread*(.62+.95*b.z*b.z),deep=g.depth*(.45+1.25*b.w);
            // Openings are drawn out of round, each by its own amount.
            float lean=1.+.55*(b.z-.35);
            delta.x*=lean;
            vec2 var=vec2(sq(size))+spread.xy;
            float det=var.x*var.y-sq(spread.z);
            vec2 solved=vec2(var.y*delta.x-spread.z*delta.y,var.x*delta.y-spread.z*delta.x)/det;
            float bell=fade*exp(-.5*dot(delta,solved))*sq(size)*inversesqrt(det);
            r.slope+=deep*bell*solved*vec2(lean,1.);
            r.cavity+=bell*min(1.,deep*(1./.050));
        }
    }
    // Mean square slope of a Gaussian pit is pi depth^2 per unit area, at
    // any width. The same expression holds after the convolution.
    float smear=sq(g.spread)/(sq(g.spread)+.5*(spread.x+spread.y));
    r.hidden+=g.chance*PI*1.25*sq(g.depth/pitch)*(1.-sq(smear*fade));

    // Plates meet in furrows along the borders between scattered cells. A
    // slow wander keeps those borders from running straight.
    vec2 at=q*g.cells;
    at+=.10*skinSwell(at*.9+vec2(3.1,7.7),0x2f11u);
    ivec2 home=ivec2(floor(at));
    vec2 first=vec2(9.),second=vec2(9.),lean=vec2(0.);
    float near=81.,next=81.;
    float across=sqrt(sq(g.width)+.5*(spread.x+spread.y));
    float resolved=g.width/across;
    float finest=max(g.cells.x,g.cells.y);
    float show=1.-smoothstep(.16,.36,across*finest);
    // A plate itself is broader than its border and stays visible longer.
    float whole=1.-smoothstep(.22,.62,sqrt(.5*(spread.x+spread.y))*finest);
    if(max(show,whole)>0.) {
        for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++) {
            ivec2 cell=home+ivec2(x,y);
            vec4 b=skinBytes(skinHash(cell,0x7f31u));
            vec2 delta=vec2(cell)+.5+.92*(b.xy-.5)-at;
            float d=dot(delta*delta,g.drawn);
            if(d<near) { next=near; second=first; near=d; first=delta; lean=b.zw; }
            else if(d<next) { next=d; second=delta; }
        }
        // The border bisects the two nearest cells. Measure its distance
        // and direction in millimetres, where the cells are uneven.
        vec2 dir=(second-first)*g.cells*g.drawn;
        float len=max(1.e-4,length(dir));
        dir/=len;
        float away=.5*(next-near)/len;
        float line=show*exp(-.5*sq(away/across));
        r.slope-=dir*(g.cut*resolved*away/sq(across)*line);
        r.cavity+=.16*line*resolved*min(1.,g.cut*(1./.024));
        // The horny layer is thinner and redder in the furrows.
        r.tone+=.075*(line*resolved-.40*show);
        // Each plate is a low dome with a tilt of its own. Join two tilts
        // over the width of the border.
        float inside=whole*smoothstep(0.,1.8*across,away);
        r.slope+=inside*(g.dome*first/g.cells+g.tilt*3.46*(lean-.5));
        r.tone+=inside*.085*(lean.x+lean.y-1.);
    }
    // What the pixel cannot show: borders of known length per area, and
    // plates whose softened borders take up a growing share of them.
    float mid=sqrt(g.cells.x*g.cells.y);
    float lines=1.41*sq(g.cut)*mid;
    r.hidden+=lines/g.width-lines*sq(show*resolved)/across;
    float plates=.17*sq(g.dome)*dot(1./(g.cells*g.cells),vec2(.5))+2.*sq(g.tilt);
    vec2 soft=vec2(g.width,across)*mid;
    soft=exp(-soft*(4.45+8.2*soft));
    r.hidden+=plates*max(0.,soft.x-sq(whole)*soft.y);

    // The bed under them is never quite flat, and a finer grain covers it
    // all. Each octave has its own axes, so that no lattice shows.
    vec3 scale=vec3(.36,1.35,3.3),part=vec3(g.bed,g.grain,g.grain);
    vec3 keep=exp(-4.95*(spread.x+spread.y)*scale*scale);
    r.slope+=part.x*keep.x*skinSwell(q*scale.x+17.3,0x9e17u);
    if(keep.y>.03) {
        const mat2 turn=mat2(.8,.6,-.6,.8);
        r.slope+=part.y*keep.y*(skinSwell(turn*q*scale.y,0x9e18u)*turn);
        if(keep.z>.03)r.slope+=part.z*keep.z*(turn*skinSwell(q*turn*scale.z,0x9e19u));
    }
    r.hidden+=2.*dot(part*part,1.-keep*keep);
    r.cavity=min(r.cavity,1.);
    return r;
}

#ifdef OUTDOOR_RAIN
// Skin sheds rain into beads. Each is a low cap with a rim of about forty
// degrees. It gathers light over its whole dome, so the skin seen through it
// is paler than the skin beside it. Only the lower edge, which leans to the
// ground, is darker. The numbers follow drops traced with exact refraction
// on skin of every tilt under a rain sky. Red light spreads below the skin
// and evens out half of the difference. down is as long as the slope is steep.
void skinBeads(vec2 q,vec3 spread,float wet,vec2 down,float up,inout SkinRelief r,
               inout float cover,inout vec3 rho) {
    const float pitch=3.1;
    float blur=.5*(spread.x+spread.y);
    float fade=1.-smoothstep(.10,.42,blur);
    if(fade<=0.)return;
    vec2 p=q/pitch;
    ivec2 base=ivec2(floor(p-.5));
    for(int k=0;k<4;k++) {
        ivec2 cell=base+ivec2(k&1,k>>1);
        vec4 b=skinBytes(skinHash(cell,0x3b1du));
        if(b.x>.72*wet)continue;
        vec4 c=skinBytes(skinHash(cell,0xa24fu));
        float size=.24+.95*b.y*b.y*b.y+.22*c.z;
        vec2 delta=q-(vec2(cell)+.5+.66*(c.xy-.5))*pitch;
        // Larger beads sag a little.
        float along=dot(delta,down);
        delta-=down*along*(along<0.?.05:.26)*smoothstep(.45,1.,size);
        float edge=sqrt(blur)*.8+.03,d=length(delta);
        float inside=fade*(1.-smoothstep(size-edge,size+edge,d));
        if(inside<=0.)continue;
        vec2 dome=-.86*delta/size;
        r.slope=mix(r.slope,dome,inside);
        r.hidden=mix(r.hidden,.0004+.10*blur/sq(size),inside);
        r.cavity*=1.-inside;
        cover=max(cover,inside);
        vec2 rim=delta/size;
        float lens=.52-.18*up-dot(rim,rim)*(.68-.24*up+.31*dot(rim,down));
        rho*=1.+inside*lens*vec3(.5,.8,.9);
    }
}
#endif

// The two resting coordinates that the first corner's facet faces most.
void skinAxes(Vertex a,Vertex b,Vertex c,out vec2 sa,out vec2 sb,out vec2 sc) {
    vec3 pa=skinRest(a),pb=skinRest(b),pc=skinRest(c),f=abs(cross(pb-pa,pc-pa));
    int k=f.x>max(f.y,f.z)?0:(f.y>f.z?1:2);
    sa=k==0?pa.yz:(k==1?pa.xz:pa.xy);
    sb=k==0?pb.yz:(k==1?pb.xz:pb.xy);
    sc=k==0?pc.yz:(k==1?pc.xz:pc.xy);
}

// One place on the skin and the pixel that sees it.
struct SkinPatch {
    vec2 q;       // millimetres on the skin
    vec3 spread;  // covariance of the footprint there: xx, yy, xy
    vec3 ta,tb;   // surface tangents per millimetre
};

// sa, sb and sc place the corners in millimetres on a flat sheet. The chart
// of the body is drawn out of shape at the inner corners of the eyes, below
// the jaw and behind the ears. even returns such places to square, turning
// the sheet by half a right angle where that serves better.
bool skinPatch(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,vec2 sa,vec2 sb,vec2 sc,bool even,
               out SkinPatch s) {
    mat3 turn=mat3(objects[h.objectID].current);
    vec3 e1=turn*(b.p.xyz-a.p.xyz)*1000.,e2=turn*(c.p.xyz-a.p.xyz)*1000.;
    vec2 s1=sb-sa,s2=sc-sa;
    float det=s1.x*s2.y-s1.y*s2.x;
    if(abs(det)<=1.e-7)return false;
    vec3 ta=(s2.y*e1-s1.y*e2)/det,tb=(s1.x*e2-s2.x*e1)/det;
    vec2 q=h.b.x*sa+h.b.y*sb+h.b.z*sc;
    if(even) {
        vec3 da=(ta+tb)*.70711,db=(tb-ta)*.70711;
        vec2 k=exp2(trunc(log2(max(vec2(length(ta),length(tb)),1.e-3))));
        vec2 l=exp2(trunc(log2(max(vec2(length(da),length(db)),1.e-3))));
        float upright=dot(ta,ta)*k.y/k.x+dot(tb,tb)*k.x/k.y;
        float turned=dot(da,da)*l.y/l.x+dot(db,db)*l.x/l.y;
        if(upright>2.5*length(cross(ta,tb)) && turned<.75*upright) {
            ta=da; tb=db; k=l;
            q=vec2(q.x+q.y,q.y-q.x)*.70711;
        }
        ta/=k.x; tb/=k.y; q*=k;
    }
    // A little over the box of one rendered sample. The reconstruction
    // supplies several offset samples and needs no wider filter.
    float width=.36*2000.*h.t*length(frame.right.xyz)/float(frame.film.x);
    vec3 u=ta-d*dot(ta,d),v=tb-d*dot(tb,d);
    vec3 metric=vec3(dot(u,u),dot(v,v),dot(u,v));
    float area=max(metric.x*metric.y-sq(metric.z),1.e-3*metric.x*metric.y+1.e-12);
    s=SkinPatch(q,min(sq(width)*vec3(metric.y,metric.x,-metric.z)/area,vec3(16.)),ta,tb);
    return true;
}

// Lean the normal by a slope on the skin, from the dual of its tangents.
vec3 skinTilt(SkinPatch s,vec3 n,vec2 slope) {
    vec3 face=cross(s.ta,s.tb);
    vec3 rise=(cross(s.tb,face)*slope.x+cross(face,s.ta)*slope.y)/max(dot(face,face),1.e-8);
    return normalize(n-(rise-n*dot(rise,n)));
}

// Finish a primary hit on skin. n keeps the painted folds and stays the
// smooth guide for every filter. m also carries the pores and owns the
// reflection. film holds the narrow lobe, its share and the normal
// reflectance. dry is the roughness before any blood or rain.
void skinSurface(Hit h,Vertex a,Vertex b,Vertex c,vec3 d,vec3 n,float dry,out vec3 m,inout vec3 rho,
                 inout float roughness,inout float spec,out vec4 film) {
    vec3 wo=-d;
    m=n;
    float hidden=.020,oil=.05,cavity=0.,bead=0.;
    // Blood that is still liquid fills the pores and dries to a crust later.
    // It is the only thing before this call that halves the roughness.
    float filled=1.-smoothstep(.42,.60,roughness/max(dry,.05));
    bool mapped=a.tex.z>=0.;
    if(mapped || skinPlaced(a)) {
        // Millimetres on the skin at the three corners.
        vec2 sa,sb,sc;
        SkinGrain g;
        float nail=0.;
        if(mapped) {
            vec2 scale,st=(h.b.x*a.tex.xy+h.b.y*b.tex.xy+h.b.z*c.tex.xy)*SKIN_CHART;
            g=skinGrain(st,scale);
            // The paint marks the plate of a nail by the lowest roughness of
            // all. It has a dull gloss and neither pores nor furrows.
            if(st.y>=1280. && st.y<3328.)nail=1.-smoothstep(.275,.325,dry);
            float live=1.-nail;
            g.chance*=live; g.cut*=live; g.dome*=live; g.tilt*=live; g.oil*=live;
            g.grain*=1.-.7*nail; g.bed*=1.-.4*nail;
            g.finish=mix(g.finish,1.52,nail);
            scale*=SKIN_CHART;
            sa=a.tex.xy*scale; sb=b.tex.xy*scale; sc=c.tex.xy*scale;
        } else {
            skinAxes(a,b,c,sa,sb,sc);
            uint part=skinPart(a);
            g=part==0u?COVERED_SKIN:(part==1u?WORKED_SKIN:NECK_SKIN);
        }
        SkinPatch s;
        if(skinPatch(h,a,b,c,d,sa,sb,sc,mapped,s)) {
            SkinRelief r=skinRelief(s.q,s.spread,g);
#ifdef OUTDOOR_RAIN
            if(frame.storm.z>0.) {
                float wet=frame.storm.z*rainExposure(frame.eye.xyz+h.t*d)*smoothstep(-.55,.35,n.z);
                vec2 fall=-vec2(s.ta.z,s.tb.z);
                fall*=sqrt(max(0.,1.-n.z*n.z))/max(1.e-4,length(fall));
                if(wet>.02)skinBeads(s.q,s.spread,wet,fall,n.z,r,bead,rho);
            }
#endif
            m=skinTilt(s,n,r.slope*(1.-filled));
            rho*=exp(-r.tone*(1.-nail)*(1.-filled)*vec3(.38,1.,1.02));
            hidden=mix(r.hidden,.0015,filled);
            cavity=r.cavity*(1.-filled);
            oil=mix(g.oil,1.,bead)*(1.-filled);
            roughness*=mix(g.finish,1.,filled);
        }
    }
    // Never let a pore wall turn its back on the eye.
    m=normalize(m+wo*max(0.,.10-dot(m,wo)));
    // Light that enters a pore is trapped and tinted by a second pass.
    rho*=mix(vec3(1.),vec3(.80,.66,.60),cavity);
    float base=sq(sq(roughness));
    float broad=sqrt(base+hidden);
    film=vec4(sqrt(.40*base+hidden),oil*(1.-.5*cavity),min(spec,.05),1.);
    roughness=sqrt(broad);
    // The share of reflected paths follows the reflectance towards the eye.
    float v=1.-clamp(dot(n,wo),0.,1.);
    spec=min(.34,spec+.45*v*sq(sq(v)));
}

// Two GGX lobes with Schlick Fresnel: the stratum corneum and the thinner,
// smoother film of oil over it. The isotropic broad lobe stays the proposal.
float skinReflection(Surface s,vec3 wo,vec3 wh,float nh,float co,float ci) {
    float v=1.-clamp(dot(wo,wh),0.,1.);
    float fresnel=s.film.z+(1.-s.film.z)*v*sq(sq(v));
    vec2 a2=vec2(sq(s.alpha),sq(s.film.x));
    vec2 k=1.+(a2-1.)*sq(nh);
    vec2 go=2.*co/(co+sqrt(a2+(1.-a2)*co*co));
    vec2 gi=2.*ci/(ci+sqrt(a2+(1.-a2)*ci*ci));
    vec2 lobe=a2/(PI*k*k)*go*gi/max(gi+go-gi*go,vec2(1.e-15));
    return fresnel*mix(lobe.x,lobe.y,s.film.y)/(4.*co);
}

// Diffuse return follows the smooth normal, not the few-millimetre facets
// of the body. It joins the true horizon of each facet without a step.
float skinDiffuse(Surface s,vec3 wi) {
    float side=max(dot(s.ng,wi),1.e-4),c=dot(s.n,wi);
    if(c<=0.)return 0.;
    float g=min(1.,side/(c*max(.2,dot(s.n,s.ng))));
    // An eye traces more reflected paths than its reflectance, see eyeSurface().
    float even=s.film.w>1.?(1.-s.film.z)/(1.-s.spec):1.;
    return even*c*g*(1.+g-g*g)/side;
}
