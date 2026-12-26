layout(set=0,binding=26) uniform sampler2DArray terrainPigment;
layout(set=0,binding=27) uniform sampler2DArray terrainRelief;
layout(set=0,binding=28) uniform sampler2DArray terrainCodes;
layout(set=0,binding=30) uniform sampler2DArray landscapeMap;

// A field, worn bank or exposed seam spans many local material repeats.
// Convert the projected pixel footprint into metres on the hit plane.
// No viewing distance fade. Indirect paths use the same material at LOD 0.
vec4 landscapeAt(vec2 world,vec3 d,vec3 ng,float t,bool primary) {
    vec2 scale=frame.landscape.zw;
    vec2 st=(world-frame.landscape.xy)*scale;
    vec2 rim=min(st,1.-st);
    if(min(rim.x,rim.y)<=0.)return vec4(1.,1.,1.,0.);
    vec2 dx=vec2(0.),dy=vec2(0.);
    if(primary) {
        vec3 along=d/min(-1.e-5,dot(d,ng));
        vec3 x=frame.right.xyz,y=frame.up.xyz;
        vec2 pixel=2.*t*max(0.,dot(frame.forward.xyz,d))*scale/frame.daylight.y;
        dx=(x.xy-along.xy*dot(x,ng))*pixel;
        dy=(y.xy-along.xy*dot(y,ng))*pixel*(float(frame.film.x)/float(frame.film.y));
    }
    vec4 value=textureGrad(landscapeMap,vec3(st,0.),dx,dy);
    // The detail sampler repeats. Keep even a grazing footprint from
    // picking up a different end of this bounded region.
    vec2 inside=rim/max(abs(dx)+abs(dy),vec2(1.e-6));
    return mix(vec4(1.,1.,1.,0.),value*vec4(vec3(255./96.),1.),
               smoothstep(0.,1.,min(inside.x,inside.y)));
}

// Outdoor rays can span a long strip of ground even a few metres ahead.
// Integrate elongated primary footprints along the projected chart axis.
// Offline accumulation and indirect hits retain full source resolution.
struct Coating {
    vec3 colour;
    vec3 normal;
    float roughness;
    float metal;
    float transmit;
    float turf; // Resolved coverage, including height and footprint filtering.
};

// ORM.a is independent of surface coverage. The paired ground also
// stores local relief in normal.a. Older maps leave both bytes white.
Coating coatingAt(Footprint fp,out float height) {
    vec4 slope=samplePlane(fp,1u,false);
    if(fp.folded) {
        height=slope.a;
        vec4 paint=samplePlane(fp,0u,true);
        return Coating(paint.rgb,2.*slope.rgb-1.,paint.a,0.,0.,0.);
    }
    vec3 orm=samplePlane(fp,2u,false).gba;
    height=slope.a;
    return Coating(samplePlane(fp,0u,true).rgb,2.*slope.rgb-1.,orm.x,orm.y,1.-orm.z,0.);
}

float fringe(float cover,float soil,float turf) {
    // A raised stem crosses the loam first. Chips stand clear of the
    // lower fibres. The centred height signal averages away with distance.
    if(max(soil,turf)>.999)return cover;
    float lift=(turf-.5)-.46*(soil-.5);
    return clamp(cover+6.*cover*(1.-cover)*lift,0.,1.);
}

Coating blendLayers(Coating a,Coating b,float w) {
    return Coating(mix(a.colour,b.colour,w),mix(a.normal,b.normal,w),
                   mix(a.roughness,b.roughness,w),mix(a.metal,b.metal,w),
                   mix(a.transmit,b.transmit,w),mix(a.turf,b.turf,w));
}

Coating layerAt(Footprint fp,float cover) {
    float soil,turf;
    Footprint top=fp;
    top.taps+=2u+3u*fp.stride;
    if(cover<=0.)return coatingAt(fp,soil);
    Coating b=coatingAt(top,turf);
    b.turf=1.;
    if(cover>=1.)return b;
    Coating a=coatingAt(fp,soil);
    return blendLayers(a,b,fringe(cover,soil,turf));
}

float surfaceSpan(vec3 d,float t,vec3 du,vec3 dv,float det,vec2 size,out vec4 shape) {
    // Compute the largest singular value of the texel-to-screen
    // derivative. The reciprocal is the smaller singular value of
    // the ray footprint. du and dv include a common factor abs(det).
    vec3 forward=frame.forward.xyz;
    float cosView=max(1.e-4,dot(forward,d));
    vec3 u=du-d*(dot(du,forward)/cosView);
    vec3 v=dv-d*(dot(dv,forward)/cosView);
    // Equivalent to dividing the two columns by their source width
    // and height, with a common factor W*H for numerical headroom.
    u*=size.y;
    v*=size.x;
    float x=dot(u,u),y=dot(v,v),z=dot(u,v);
    float major=.5*(x+y+sqrt((x-y)*(x-y)+4.*z*z));
    // The short eigenvector of the projected chart points along the long
    // texel footprint. Choose the better conditioned row. Its sign cancels
    // between symmetric taps. The projected area is the singular-value
    // product, stable even when the two columns are nearly parallel.
    vec2 axis=x>=y?vec2(-z,major-y):vec2(major-x,-z);
    shape=vec4(axis,major,abs(dot(forward,cross(u,v))));
    float width=2.*cosView*t*length(frame.right.xyz)/frame.daylight.y;
    return size.x*size.y*abs(det)*width*inversesqrt(max(major,1.e-30));
}

// xy is a symmetric pair of offsets in UV space. z is the short width
// in source texels and w interpolates between the source and mip tail.
vec4 groundSpan(vec3 d,float t,vec3 du,vec3 dv,float det) {
    vec4 shape;
    float span=surfaceSpan(d,t,du,dv,det,vec2(2048.),shape);
    float field=smoothstep(5.,12.,span);
    vec4 result=vec4(0.,0.,span,field);
    if(t<=4. || span>=12. || span*shape.z<=1.5*max(1.,span)*shape.w ||
       shape.z<=1.e-30)return result;
    // Split the long axis into two strips. Limit the separation near the
    // horizon, where a tangent plane can run well beyond the receiver.
    float major=min(32.,span*shape.z/max(shape.w,1.e-30));
    float split=smoothstep(4.,5.5,t)*smoothstep(1.5,2.25,major/max(1.,span))*(1.-field);
    result.xy=(.225/2048.)*major*split*normalize(shape.xy/shape.z);
    // The source is followed by an 8x8 box mip. Interpolate across that
    // gap using the mean width of each strip, retaining cross-track detail.
    float width=.5*span+.25*major;
    result.w=mix(field,max(field,clamp((width-1.)/7.,0.,1.)),split);
    return result;
}

// Close inspection uses the same unfiltered bytes and precise interpolation
// as the archive. This view shares texels with the filtered sRGB sampler.
vec4 terrainTexel(sampler2DArray map,ivec3 p,bool colour) {
    uint raw=packUnorm4x8(texelFetch(map,p,0));
    return decodeMap(raw,colour);
}
vec4 terrainBilinear(sampler2DArray map,bool colour,ivec4 xy,int layer,vec2 f) {
    vec4 a=terrainTexel(map,ivec3(xy.xy,layer),colour);
    vec4 b=terrainTexel(map,ivec3(xy.zy,layer),colour);
    vec4 c=terrainTexel(map,ivec3(xy.xw,layer),colour);
    vec4 d=terrainTexel(map,ivec3(xy.zw,layer),colour);
    return mix(mix(a,b,f.x),mix(c,d,f.x),f.y);
}
Coating terrainRawTap(ivec4 xy,vec2 f,int layer,out float height) {
    vec4 paint=terrainBilinear(terrainCodes,true,xy,layer,f);
    vec4 relief=terrainBilinear(terrainRelief,false,xy,layer,f);
    height=relief.a;
    return Coating(paint.rgb,2.*relief.rgb-1.,paint.a,0.,0.,float(layer));
}
Coating terrainSource(vec2 uv,float cover) {
    vec2 p=fract(uv)*2048.-.5;
    ivec4 xy=(ivec4(floor(p).xyxy)+ivec4(0,0,1,1))&2047;
    vec2 f=fract(p);
    float soil,turf;
    Coating a=terrainRawTap(xy,f,int(cover>=1.),soil);
    if(cover<=0. || cover>=1.)return a;
    Coating b=terrainRawTap(xy,f,1,turf);
    return blendLayers(a,b,fringe(cover,soil,turf));
}

Coating terrainLayer(vec3 st,vec2 dx,vec2 dy,out float height) {
    vec4 pigment=textureGrad(terrainPigment,st,dx,dy);
    vec4 relief=textureGrad(terrainRelief,st,dx,dy);
    height=relief.a;
    return Coating(pigment.rgb,normalize(2.*relief.rgb-1.),pigment.a,0.,0.,st.z);
}

Coating terrainPair(vec2 uv,float cover,vec2 dx,vec2 dy) {
    float soil,turf;
    Coating a=terrainLayer(vec3(uv,float(cover>=1.)),dx,dy,soil);
    if(cover<=0. || cover>=1.)return a;
    Coating b=terrainLayer(vec3(uv,1.),dx,dy,turf);
    return blendLayers(a,b,fringe(cover,soil,turf));
}

// The soil of every place is the same chalky one. On clay its chips of chalk
// get the brown of the earth, as York's own soil once had them.
// Far away the chips are no longer there to be told apart, so the whole soil
// gets as much darker as they would have made it. reach is how many texels
// lie in a pixel.
vec3 clayed(vec3 soil,float reach) {
    vec3 c=1.055*pow(max(soil,vec3(1.e-6)),vec3(1./2.4))-.055;
    float light=max(c.r,max(c.g,c.b));
    float much=.9*clamp((light-.588)/.235,0.,1.);
    c=mix(c,c*.588/max(light,.588)*vec3(1.,.93,.80),much);
    float lost=1.-exp(-.28*max(reach-1.,0.));
    return pow((c+.055)/1.055,vec3(2.4))*mix(vec3(1.),vec3(.950,.938,.908),lost);
}
float clayHere(vec2 at) {
    vec4 line=frame.clay;
    return line.w==0. && line.z==0.?0.:1.-smoothstep(line.z,line.w,dot(at,line.xy));
}

// The maps of the ground are six metres wide. From a wall or a hill one sees
// dozens of them beside each other, and whatever is a little lighter in them
// stands there in rows. So far away every patch takes another part of the same
// maps, and where two patches meet they are mixed along an uneven line.
vec4 patchDice(ivec2 p) {
    uint h=uint(p.x)*0x9e3779b9u^uint(p.y)*0x85ebca6bu;
    h=(h^(h>>15u))*0x2c1b3c6du;
    h=(h^(h>>12u))*0x297a2d39u;
    h^=h>>15u;
    return unpackUnorm4x8(h);
}
Coating terrainFar(vec2 uv,float cover,vec2 dx,vec2 dy) {
    vec2 p=uv*1.7;
    ivec2 i=ivec2(floor(p));
    vec2 f=smoothstep(0.,1.,fract(p));
    float k=8.*mix(mix(patchDice(i).x,patchDice(i+ivec2(1,0)).x,f.x),
                   mix(patchDice(i+ivec2(0,1)).x,patchDice(i+1).x,f.x),f.y);
    int own=int(floor(k));
    Coating a=terrainPair(uv+patchDice(ivec2(own,771)).yz,cover,dx,dy);
    Coating b=terrainPair(uv+patchDice(ivec2(own+1,771)).yz,cover,dx,dy);
    return blendLayers(a,b,smoothstep(.25,.75,fract(k)));
}

Coating terrainAt(vec2 uv,float cover,vec3 d,float t,vec3 du,vec3 dv,float det) {
    // Ray queries have no screen derivatives. Invert [du dv d] on the
    // hit triangle, including the common chart scale carried by du,dv.
    // Project one output pixel in each direction along the view ray.
    vec3 u=cross(dv,d),v=cross(d,du);
    float area=dot(du,u);
    if(frame.daylight.x==-2. || t<=4. || abs(area)<1.e-25)
        return terrainSource(uv,cover);
    float scale=2.*t*dot(frame.forward.xyz,d)*abs(det)/(frame.daylight.y*area);
    vec3 right=scale*frame.right.xyz;
    vec3 down=-scale*frame.up.xyz*float(frame.film.x)/float(frame.film.y);
    vec2 dx=vec2(dot(right,u),dot(right,v));
    vec2 dy=vec2(dot(down,u),dot(down,v));
    // The short side of the pixel on the ground, in texels. As long as single
    // blades can be told apart nothing changes.
    float wide=max(length(dx),length(dy));
    float texels=2048.*abs(dx.x*dy.y-dx.y*dy.x)/max(wide,1.e-9);
    float many=smoothstep(4.,10.,texels);
    if(many>=1.)return terrainFar(uv,cover,dx,dy);
    Coating tile=terrainPair(uv,cover,dx,dy);
    if(many>0.)tile=blendLayers(tile,terrainFar(uv,cover,dx,dy),many);
    if(t<5.5)tile=blendLayers(terrainSource(uv,cover),
                              tile,smoothstep(4.,5.5,t));
    return tile;
}

// The two-plane form puts roughness in otherwise constant alpha. Only opaque
// levels with zero metal and zero transmission use it. The highest bit of the
// address says so.
Coating surfaceLevel(vec2 uv,uint address,ivec2 size) {
    Footprint fp=opaqueFootprint(uv,address&0x7fffffffu,size);
    if((address&0x80000000u)==0u)return layerAt(fp,0.);
    vec4 paint=samplePlane(fp,0u,true);
    vec3 n=samplePlane(fp,1u,false).rgb;
    return Coating(paint.rgb,2.*n-1.,paint.a,0.,0.,0.);
}

Coating surfaceTap(vec2 uv,uint lo,uint hi,float w,ivec2 size) {
    Coating a=surfaceLevel(uv,lo,size);
    if(w>0.) {
        ivec2 next=max(ivec2(1),size>>1u);
        a=blendLayers(a,surfaceLevel(uv,hi,next),w);
    }
    return a;
}

// Match the bounded open-addressed table in scene/surface_table.rs.
uint surfaceRecord(uint base) {
    uint hash=((base>>4u)*0x9e3779b9u)>>22u;
    for(uint i=0u;i<8u;i++) {
        uint head=uint(frame.daylight.z)+16u*((hash+i)&1023u);
        uint id=mapWord(head);
        if(id==0u)break;
        if(id==base+1u)return head;
    }
    return 0u;
}

// Primary opaque materials such as thatch have sub-millimetre chart
// details. Integrate the part smaller than a reconstructed pixel while
// keeping the original record at close inspection. All lookups are exact
// word addresses, including the small NPOT levels of cut straw.
Coating surfaceAt(vec4 uv,vec3 d,float t,vec3 du,vec3 dv,float det) {
    uint base=uint(uv.z);
    ivec2 full=mapSize(base);
    uint whole=base|(mapWord(base)&FOLDED);
    vec2 size=vec2(full);
    vec4 shape;
    float span=surfaceSpan(d,t,du,dv,det,size,shape);
    // Long width / max(1, short width). Keep the exact source if both
    // directions are resolved. Separate the pair gradually beyond 1.5:1.
    float numerator=shape.z*min(1.,span);
    bool pair=numerator>1.5*max(shape.w,1.e-30);
    if(span<=1. && !pair)return surfaceLevel(uv.xy,whole,full);
    vec2 delta=vec2(0.);
    if(pair) {
        // Limit separation at grazing incidence. Modestly widen the taps
        // there to avoid two distant, unrelated high-frequency samples.
        float ratio=numerator/max(shape.w,numerator/6.);
        float width=max(1.,span);
        float reach=.225*width*ratio*smoothstep(1.5,2.25,ratio);
        delta=reach*normalize(shape.xy/shape.z)/size;
        span=width*(1.+smoothstep(3.,5.,ratio)/3.);
    }
    uint head=surfaceRecord(base);
    if(head==0u)return surfaceLevel(uv.xy,whole,full);
    uint last=mapWord(head+1u);
    float lod=min(float(last),log2(span));
    uint level=uint(lod);
    uint lo=level>0u?mapWord(head+level+1u):whole;
    // Match the V01 writer and share both sizes across taps. Even
    // a single remaining texel along either axis keeps its width.
    ivec2 dims=max(ivec2(1),full>>level);
    if(level==last)return surfaceLevel(uv.xy,lo,dims);
    uint hi=mapWord(head+level+2u);
    Coating value=surfaceTap(uv.xy-delta,lo,hi,fract(lod),dims);
    if(pair)value=blendLayers(value,surfaceTap(uv.xy+delta,lo,hi,fract(lod),dims),.5);
    return value;
}

Coating groundPair(vec2 uv,float cover,vec2 delta,uint base,uint side) {
    Coating a=layerAt(opaqueFootprint(uv-delta,base,ivec2(side)),cover);
    if(all(equal(delta,vec2(0.))))return a;
    Coating b=layerAt(opaqueFootprint(uv+delta,base,ivec2(side)),cover);
    return blendLayers(a,b,.5);
}

// The paired 256², 128², ... 1² records each contain four header
// words and six planes. All the internal addresses stay integers.
Coating groundAt(vec4 uv,float cover,vec4 area) {
    if(area.w<=0.)return groundPair(uv.xy,cover,area.xy,uint(uv.z),2048u);
    float span=area.z;
    float level=clamp(log2(span)-3.,0.,8.);
    uint index=uint(level);
    uint side=256u>>index;
    uint address=uint(frame.daylight.x)+4u*index+8u*(65536u-side*side);
    Coating field=groundPair(uv.xy,cover,area.xy,address,side);
    float q=fract(level);
    if(q>0. && index<8u) {
        uint next=address+4u+6u*side*side;
        field=blendLayers(field,groundPair(uv.xy,cover,area.xy,next,side>>1u),q);
    }
    if(area.w>=1.)return field;
    return blendLayers(groundPair(uv.xy,cover,area.xy,uint(uv.z),2048u),field,area.w);
}
