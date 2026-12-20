// The native estimator shared by the base film and independent output paths.
// Include after the camera profile, ray query and material definitions.
uint scramble(uint x) {
    x^=x>>16; x*=0x7feb352du; x^=x>>15; x*=0x846ca68bu;
    return x^(x>>16);
}
// A digitally shifted two-dimensional net. Low index bits enumerate direct
// connections, then the pixels of 2x2, 4x4 and 8x8 neighbourhoods. A uniform
// 24-bit translation per tile, domain and frame preserves the marginal PDF.
vec2 stratified(uint sampleIndex,uint n,uint domain) {
    uvec2 p=gl_GlobalInvocationID.xy;
    uint tile=(p.x>>3)+((p.y>>3)<<16);
    uint key=scramble(tile^scramble((frame.mode.z+frame.config.y)^domain));
    if(domain!=0u)p=p.yx;
    uint rank=(p.x&1u)|((p.y&1u)<<1)|((p.x&2u)<<1)|((p.y&2u)<<2)
              |((p.x&4u)<<2)|((p.y&4u)<<3);
    uint index=rank*n+sampleIndex;
    // Second Sobol direction numbers from v[k+1]=v[k] XOR (v[k] >> 1).
    // Each direction contributes to its subsets (Pascal mod 2).
    // Fold a whole block of direction bits at each stage. The largest
    // index is 64 pixels times 32 light samples minus one.
    uint b=index;
    b^=(b&0xaaaau)>>1u;
    b^=(b&0xccccu)>>2u;
    b^=(b&0xf0f0u)>>4u;
    b^=(b&0xff00u)>>8u;
    uint value=bitfieldReverse(b);
    uvec2 shift=uvec2(key,scramble(key^0xf9216aecu));
    return vec2((uvec2(bitfieldReverse(index),value)^shift)>>8u)*(1./16777216.);
}
float rand() {
    state=state*747796405u+2891336453u;
    uint x=((state>>((state>>28u)+4u))^state)*277803737u;
    return float(((x>>22u)^x)>>8u)*(1.0/16777216.);
}
vec2 random2(){float a=rand(); return vec2(a,rand());}
float mis(float a,float b) {return 1./(1.+sq(b/max(a,1.e-24)));}
void recordGuide(uint i,bool initial,vec4 g,vec4 color) {
#ifndef EXTRA_PATHS
    if(initial) {
        guide[i]=g;
        albedo[i]=color;
        return;
    }
    // Pixels crossing a silhouette or emitter boundary already contain
    // subpixel coverage. Never filter that coverage as a flat patch.
    vec4 first=guide[i];
    if(abs(g.w-first.w)>.012*first.w || dot(g.xyz,first.xyz)<.97
       || distance(color,albedo[i])>.07)albedo[i].w=2.;
#endif
}
// Sample the same barycentric point on the preceding pose.
vec3 previousWorld(Hit h) {
    vec3 local;
    if(objects[h.objectID].flags.x!=0u) {
        uint base=frame.streaming.z;
        local=h.b.x*oldPositions[corner(h.tri,0)-base].xyz
             +h.b.y*oldPositions[corner(h.tri,1)-base].xyz
             +h.b.z*oldPositions[corner(h.tri,2)-base].xyz;
    } else {
        local=h.b.x*loadVertex(corner(h.tri,0)).p.xyz
             +h.b.y*loadVertex(corner(h.tri,1)).p.xyz
             +h.b.z*loadVertex(corner(h.tri,2)).p.xyz;
    }
    return (objects[h.objectID].previous*vec4(local,1.)).xyz;
}
// Screen coordinates index sample centres, not edges.
vec2 previousMotion(uint i, vec3 ray) {
    float z=dot(ray,frame.oldForward.xyz);
    vec2 p=vec2(i%frame.film.x,i/frame.film.x);
    precise vec2 motion=vec2(-16384.);
    if(z>EPS) {
        vec2 clip=vec2(dot(ray,frame.oldRight.xyz)/dot(frame.oldRight.xyz,frame.oldRight.xyz),
                      -dot(ray,frame.oldUp.xyz)/dot(frame.oldUp.xyz,frame.oldUp.xyz))/z;
        vec2 prev=(clip+1.)*.5*vec2(frame.film.xy)-frame.jitter.zw;
        motion=clamp(prev-p,-16384.,16384.);
    }
    return motion;
}

// A polished plane can be stationary while everything in it moves. Follow
// the virtual image of the reflected hit. A separate deterministic ray
// selects the centre of the lobe, never supplies energy to the integrator
// and does not consume random numbers. Curved mirrors use a tangent plane.
uvec4 reflectedGuide(uint i,Hit h,vec3 pos,vec3 n,vec3 d,vec3 old,float roughness){
    Hit other;
    bool found=trace(pos,reflect(d,n),10000.,false,other);
    rays.x--;
    rays.z++;
    if(!found) {
        return uvec4(0u,packHalf2x16(vec2(0.,-1.)),floatBitsToUint(10000.),0u);
    }
    vec3 object=previousWorld(other);
    mat3 toOld=mat3(objects[h.objectID].previous)*transpose(mat3(objects[h.objectID].current));
    if((objects[h.objectID].flags.y&0x80000000u)!=0u)toOld=mat3(1.);
    vec3 normal=normalize(toOld*n);
    vec3 virtualPoint=object-2.*dot(object-old,normal)*normal;
    vec3 ray=virtualPoint-frame.oldEye.xyz;
    float along=dot(normal,ray);
    float factor=along<0.?dot(normal,old-frame.oldEye.xyz)/along:0.;
    // Expected previous range to the mirror, not to the virtual object.
    float depth=factor>0. && factor<=1. ? factor*length(ray) : 0.;
    // Project the GGX half-vector spread to a radius on the film. It
    // contracts as the reflected object approaches the reflecting plane.
    float radius=max(.01,sq(roughness))*float(frame.film.x)/length(frame.right.xyz)
                 *other.t/(other.t+h.t);
    uint extra=objects[other.objectID].flags.y;
    uint id=(extra&0x80000000u)!=0u?(extra&65535u):uint(other.objectID+1);
    return uvec4(packHalf2x16(previousMotion(i,ray)),
                 packHalf2x16(vec2(depth,float(id))),
                 floatBitsToUint(other.t),floatBitsToUint(radius));
}
void primary(uint i,Hit h,vec3 worldPos,vec3 n,vec3 ng,vec3 d,float roughness,float spec,uint flags) {
    // Static hits already contain a camera-relative position. Rebuilding
    // the world point from vertices and subtracting a kilometre-sized eye
    // loses the subpixel displacement needed by reprojection and SR.
    uvec4 instance=objects[h.objectID].flags;
    bool mobile=((instance.z|instance.w)&1u)!=0u;
    bool deforms=(instance.x!=0u || (instance.y&0x80000000u)!=0u) && frame.change.w>0.;
    bool fixedHit=!mobile && !deforms;
    bool held=fixedHit && frame.weather.w!=0.;
    vec3 old=fixedHit?worldPos:previousWorld(h);
    precise vec3 ray=fixedHit?(frame.eye.xyz-frame.oldEye.xyz)+h.t*d:old-frame.oldEye.xyz;
    vec2 motion=held?frame.jitter.xy-frame.jitter.zw:previousMotion(i,ray);
    if(flags==0u && roughness<=.22 && spec>.015 && dot(n,d)<0. && dot(ng,reflect(d,n))>0.)
        reflection[i]=reflectedGuide(i,h,worldPos,n,d,old,roughness);
    if((instance.w&1u)!=0u)flags|=RIGID;
    uint tag=objectTag(uint(h.objectID+1))|flags;
    hitInfo[i]=uvec4(packHalf2x16(motion),floatBitsToUint(held?h.t:length(ray)),tag,
        packHalf2x16(vec2(roughness,spec)));
}

// Preserve evaluate()'s physical BRDF, material coefficients and share.
// Only the continuation proposal changes. The caller passes a nonzero
// native PDF after evaluate(), before mixing any room-return density.
float scatterDensity(Surface s,vec3 wi,float nativePdf,float rate) {
    if(rate==s.spec)return nativePdf;
    float c=dot(s.groove?s.ng:s.n,wi);
    float side=c<0.?s.transmit:1.-s.transmit;
    float cosine=side*abs(c)/PI;
    // Match the arithmetic in evaluate(). A direction can be proposed
    // by the VNDF even when only transmission contributes. The geometric
    // side test belongs to the direct sheet proposal in sheetScale().
    float weighted=(1.-s.spec)*side*abs(c)/PI;
    float visible=max(0.,nativePdf-weighted)/s.spec;
    return mix(cosine,visible,rate);
}

uint branches;
uint branch;
float branchOffset;
#define FIRE_CONNECTION
#include "hearth.glsl"
#include "apertures.glsl"
// Concentrate samples near the sun refracted through a level interface.
// The tail covers connections through steeper wave slopes. Actual hits
// still determine visibility and transmission through the moving surface.
// For a=1-cos(theta), integrate
// p(a) over dOmega=2*pi*da to obtain F(a)=a*(1+c/2)/(a+c), F(2)=1.
const float WATER_SPREAD=.00115;
vec3 waterAxis(vec3 v) {
    float m=dot(v,v);
    return m>1.e-12?v*inversesqrt(m):vec3(0.,0.,1.);
}
float waterWidth(vec3 axis) {
    // Snell's normal coefficient cos(t)-eta*cos(i) grows at grazing sun.
    // Nominal water IOR shapes the guide only. Actual transport uses the
    // hit material and the resolved moving interface.
    const float eta=1./1.333;
    float ct=clamp(abs(axis.z),sqrt(1.-eta*eta),1.);
    float tilt=ct-sqrt(max(0.,ct*ct-(1.-eta*eta)));
    return WATER_SPREAD*tilt*tilt;
}
vec3 waterProposal(vec3 axis,vec2 u) {
    axis=waterAxis(axis);
    float c=waterWidth(axis);
    float a=min(2.,c*u.x/((1.-u.x)+.5*c));
    vec2 radial=sqrt(max(0.,a*(2.-a)))*vec2(cos(2.*PI*u.y),sin(2.*PI*u.y));
    return normalize(basis(axis)*vec3(radial,1.-a));
}
float waterPdf(vec3 axis,vec3 d,float bsdf,float rate) {
    if(rate<=0.)return bsdf;
    axis=waterAxis(axis);
    float c=waterWidth(axis);
    vec3 delta=d-axis;
    float a=.5*dot(delta,delta);
    float p=c*(1.+.5*c)/(2.*PI*(a+c)*(a+c));
    return mix(bsdf,p,rate);
}
// Every continuation starts at one unchanged jittered camera hit.
Hit firstHit;
vec3 radiance(uint i,uint sampleIndex,vec3 o,vec3 d,out vec4 highlight,out float visible,out vec4 flame){
    bool initial=liveCamera || frame.film.z+sampleIndex==0u;
    flame=vec4(0.,0.,0.,1.);
    vec3 L=vec3(0),weight=vec3(1);
    vec3 share=vec3(0.);
    highlight=vec4(0.);
    visible=0.;
    vec3 span=cross(frame.lightU.xyz,frame.lightV.xyz);
    float area=4.*length(span);
    vec3 ln=normalize(span);
    vec3 axisU=normalize(frame.lightU.xyz),axisV=normalize(frame.lightV.xyz);
    float previous=0.;
    vec3 fillN=vec3(0.);
    float fillArea=0.,previousFill=0.,previousKeyChance=1.;
    if(dualLights) {
        vec3 crossUV=cross(frame.fillU.xyz,frame.fillV.xyz);
        fillArea=4.*length(crossUV);
        fillN=normalize(crossUV);
    }
    // Four strictly nested closed volumes, outermost in x. Save only the
    // material vertex index at entry. A reflected path keeps its medium.
    uvec4 media=uvec4(0u);
    int nesting=0;
    float etaCompensation=1.;
    bool deltaEvent=false;
    bool pure=hasGlass,reflected=false;
    bool treePath=false;
    bool outdoors=frame.daylight.w>0.;
    float firstRange=0.;
    vec3 directionAtEye=d;
    int choices=0;
    for(uint level=0;level<frame.config.x;level++){
        Hit h;
        if(branch>0u && level==0u)h=firstHit;
        else if(!traceFrom(o,d,hasGlass && deltaEvent?0.:EPS,10000.,false,h)){
            if(frame.daylight.w>0.) {
                float balance=level==0 || deltaEvent ? 1. : mis(previous,1./SUN_OMEGA);
                vec3 beam=weight*balance*solarDisc(o,d);
                vec3 sky=weight*daylight(d)+beam;
                if(level==1)visible+=luma((1.-share)*beam);
                if(liveCamera && pure && level>0 && level<=8)reflection[i].w=1u;
                L+=sky;
                highlight.rgb+=share*sky;
            }
            if(level==0){
                if(!liveCamera && frame.climate.y>0.)flame=fireSight(o,d,10000.);
                recordGuide(i,initial,vec4(0),vec4(0));
                if(liveCamera)hitInfo[i]=uvec4(0);
            }
            break;
        }
        if(liveCamera && branch==0u && level==0u)firstHit=h;
        if(!liveCamera && level==0u)firstRange=h.t;
        if(!liveCamera && level==0 && frame.climate.y>0.)flame=fireSight(o,d,h.t);
        if(level==1)highlight.w=h.t;
        // Collect demand once per submission, including later reference
        // batches. Only the first batch initializes the persistent guides.
        if(frame.streaming.x!=0u && sampleIndex==0u) {
            uint sampleKey=scramble(i^(frame.mode.z*0x9e3779b9u));
            if((sampleKey&(level==0u?15u:127u))==0u)requestBlocks(h.tri);
        }
        Vertex a=loadVertex(corner(h.tri,0));
        bool entering;
        float roughness;
        Surface s=materialAt(h,a,d,liveCamera && level==0u,entering,roughness);
        vec3 n=s.n,ng=s.ng,rho=s.rho,m=s.m;
        bool glass=hasGlass && isInterface(a);
        bool inside=glass && !entering && nesting==0;
        if(hasGlass && nesting>0)weight*=exp(-loadVertex(media[nesting-1]).tint.xyz*h.t);
        else if(inside)weight*=exp(-rho*h.t);
        if(level==0 && branch==0u) {
            // Preserve mapped normals for transport. Over an indoor
            // footprint, rough cloth and lime can share diffuse energy
            // with fibres whose fine tangent slopes happen to differ.
            float roughRoom=liveCamera && !glass && s.transmit==0.?
                smoothstep(.3,2.,frame.climate.z)*smoothstep(.34,.65,roughness):0.;
            vec3 receiver=roughRoom>0.?normalize(mix(n,ng,.73*roughRoom)):n;
            recordGuide(i,initial,vec4(receiver,h.t),glass?vec4(1.,1.,1.,0.):vec4(rho,a.tint.w));
        }
        if(liveCamera && level==0 && branch==0u) {
#ifdef CAMERA_RECONSTRUCTION
            // Quality reconstruction reuses the auxiliary chart word for
            // the exact triangle. Keep its bits in the normal float range.
            albedo[i].w=uintBitsToFloat(uint(h.tri)^0x3f800000u);
#else
            albedo[i].w=uintBitsToFloat(packHalf2x16(chart(h,a)));
#endif
            uint flags=glass?GLASS:(a.tint.w>.5?LAMP:(a.tex.w>0.?LEAF:0u));
            // Reflection words y and w stay zero for a leaf. They mark
            // optical history and lobe width elsewhere in the filter.
            // Only co<=0 kills the entire GGX lobe. When just the
            // ideal reflection crosses the horizon its tail can still hit.
            if(s.sloped && dot(m,d)>=0.)reflection[i].x=NO_COAT;
            if(flags==LEAF)reflection[i]=uvec4(uint(h.tri),0u,packUnorm2x16(h.b.yz),0u);
            if(glass)reflection[i]=uvec4(uint(h.tri),floatBitsToUint(h.b.yz),0u);
            primary(i,h,o+h.t*d,m,ng,d,
                    roughness,glass?1.:s.spec,flags);
        }
        if(a.tint.w>.5){
            bool fill=dualLights && a.tint.w>1.5;
            float cl=dot(fill?fillN:ln,-d);
            if(cl>0.) {
                // Compete only with the lamp that the BSDF actually hit.
                float chance=fill?1.-previousKeyChance:previousKeyChance;
                float competing=chance*h.t*h.t/(cl*(fill?fillArea:area));
                float balance=level==0 || (hasGlass && deltaEvent)?1.:
                    mis(fill?previousFill:previous,competing);
                vec3 e=weight*(fill?frame.fillEmission.xyz:frame.emission.xyz)*balance;
                // The glass preview integrates these delta connections
                // separately. Leave the raw Monte Carlo estimate untouched.
                if(liveCamera && pure && level>0 && level<=8)reflection[i].w=1u;
                L+=e;
                highlight.rgb+=share*e;
                if(level==1 && !fill)visible+=luma((1.-share)*e);
            }
            break;
        }
        vec3 pos=o+h.t*d;
        // Hot charcoal can also be found by continuation rays. It is
        // separate from the volume proposal. Composite the primary
        // surface after denoising, preserving the very thin fissures.
        if((level>0u || !liveCamera) && frame.climate.y>0.) {
            uint kind=objects[h.objectID].flags.w>>1u;
            if(kind!=0u) {
                vec3 hot=weight*emberHeat(pos,kind);
                L+=hot;
                highlight.rgb+=share*hot;
            }
        }
        if(glass) {
            if(level==0)share=vec3(1.);
            float fromIOR=nesting>0?loadVertex(media[nesting-1]).tex.w:(inside?a.tex.w:1.);
            float toIOR=entering?a.tex.w:(nesting>1?loadVertex(media[nesting-2]).tex.w:1.);
            float eta=fromIOR/toIOR;
            bool transmitted;
            // The open reach has a single, visible interface. Following
            // both primary directions keeps the bed and the reflected
            // bank in the same moving reconstruction, even at grazing view.
            bool split=liveCamera && level==0 && isPond(a) && entering;
            float xi=rand();
            if(split) {
                branches=2u;
                xi=branch==0u?-1.:1.;
            }
            float fresnel;
            vec3 wi=sampleInterface(d,n,eta,xi,transmitted,fresnel);
            if((dot(ng,wi)<0.)!=transmitted) {
                pure=false;
                wi=sampleInterface(d,ng,eta,xi,transmitted,fresnel);
            }
            if(split && fresnel<1.)weight*=2.*(transmitted?1.-fresnel:fresnel);
            if(fresnel<1.) {
                if(!transmitted) {
                    if(choices>1 || reflected)pure=false;
                    reflected=true;
                }
                choices++;
            }
            if(transmitted) {
                if(entering){
                    if(nesting==4)break;
                    media[nesting++]=corner(h.tri,0);
                }else if(nesting>0)nesting--;
                weight*=eta*eta;
                etaCompensation/=eta*eta;
            }
            d=wi;
            o=nextInterface(pos,ng,transmitted);
            deltaEvent=true;
            continue;
        }
        deltaEvent=false;
        pure=false;
        vec3 wo=-d;
        bool last=level+1==frame.config.x;
        // The fixed rectangular light portal is distinct from site windows.
        // Dropping its proposals when absent does not remove any geometry.
        Panel panel=hasPortal?panelBounds(pos,ln):Panel(vec4(-1.,-1.,1.,1.),0.,0.);
        vec2 xi=random2();
        float samples=level==0?frame.proposal.w:(level==1?frame.view.w:1.);
        if(level==0)treePath=hasPortal && liveCamera && objects[h.objectID].flags.x!=0u;
        bool returns=hasPortal && treePath && level==0;
        if(returns && s.transmit==0. && frame.proposal.z>0. && panel.mixIn==0.) {
            panel=frontBounds(pos,ng,panel);
        }
        if(returns && frame.proposal.z>0. && frame.proposal.w>=4.) {
            // These continuations share the camera ray. Divide the first
            // two light budgets among them, preserving each path's MIS.
            branches=s.transmit==0.?4u:(frame.proposal.w>=16.?2u:1u);
        }
        // Only the native indoor denoiser needs the second continuation.
        // Keep both direct light samples, the aperture proposal and all
        // bounces with SR. Leave the dielectric split at the pond intact.
        if(liveCamera && frame.view.z>=0. && level==0 && frame.climate.z>1. && s.transmit==0.)
            branches=2u;
        if(liveCamera && level<=1u)samples=max(1.,ceil(samples/float(branches)));
        bool sheet=hasPortal && treePath && level<=1 && frame.proposal.z>0. && panel.mixIn==0. &&
                   s.transmit>0. && s.spec>.001 && samples>=4.;
        float scatterRate=returns && sheet?0.375:s.spec;
        float guideRate=returns?(sheet?0.5:.75):0.;
        ReturnGuide g=returnGuide(pos,ng,s.transmit==0.,ln,axisU,axisV,guideRate);
        Openings openings=Openings(0.,0.);
        vec3 bentSun=vec3(0.);
        bool inPool=hasGlass && nesting>0 && isPond(loadVertex(media[max(0,nesting-1)]));
        if(inPool && level+2u<frame.config.x) {
            bentSun=-refract(normalize((outdoors?vec3(0.):pos)-frame.lightCenter.xyz),vec3(0.,0.,1.),
                             1./loadVertex(media[nesting-1]).tex.w);
            if(dot(ng,bentSun)>0.)openings.rate=.39;
        } else if(!inPool && !last && frame.climate.w>0. && level<3 && s.transmit==0.)
            openings=windowGuide(pos,ng,level==0?.55:.38);
        SheetLamp lamp=sheetLamp(pos,ln,axisU,axisV,sheet?.5:0.);
        float pdf;
        vec3 glossyTerm;
        vec3 wi,f;
        // The random shift and sample count above still feed the path
        // and MIS. Only the zero-valued direct connections can be omitted.
        bool unlit=s.transmit==0. && panelBehind(pos,ng);
        float keyChance=1.;
        bool noLamp=unlit;
        if(dualLights) {
            // Keep the total connection budget fixed. Do not divide it
            // between lights when one is off or below the horizon.
            float extent=abs(dot(ng,frame.fillU.xyz))+abs(dot(ng,frame.fillV.xyz));
            bool keyOn=!unlit && luma(frame.emission.rgb)>0.;
            bool fillOn=luma(frame.fillEmission.rgb)>0. &&
                (s.transmit>0. || dot(frame.fillCenter.xyz-pos,ng)+extent>=-.0001);
            keyChance=!fillOn?1.:(!keyOn?0.:.5);
            noLamp=!keyOn && !fillOn;
        }
        // On other materials the optical guide's z word holds a
        // positive finite distance on mirrors, a packed barycentric pair
        // summing to one or less on leaves, and a float in [0,1] on glass.
        // The sentinel cannot alias those records.
        if(liveCamera && level==0u && unlit && roughness>.35 && s.spec<.03 &&
           objects[h.objectID].flags.x==0u && (objects[h.objectID].flags.w&1u)==0u)
            reflection[i].z=BELOW_PANEL;
        uint trials=noLamp?0u:uint(samples);
        for(uint k=0;k<trials;k++){
            vec2 lightXi=(liveCamera && level==0)?stratified(branch*uint(samples)+k,branches*uint(samples),0u):shifted(xi,k,samples);
            float r;
            vec2 xy=vec2(0.);
            bool fill=dualLights && keyChance<1. && lightXi.x>=keyChance;
            if(outdoors) {
                wi=sunDirection(lightXi);
                r=10000.;
            } else if(fill) {
                xy=2.*vec2((lightXi.x-keyChance)/(1.-keyChance),lightXi.y)-1.;
                vec3 delta=frame.fillCenter.xyz+xy.x*frame.fillU.xyz+xy.y*frame.fillV.xyz-pos;
                r=length(delta);
                wi=delta/r;
            } else if(lamp.rate>0.) {
                lightXi.x/=keyChance;
                if(!sheetDirection(lamp,s,wo,ln,axisU,axisV,lightXi,wi,r))continue;
            } else {
                lightXi.x/=keyChance;
                xy=lightSample(panel,lightXi);
                vec3 delta=frame.lightCenter.xyz+xy.x*frame.lightU.xyz+xy.y*frame.lightV.xyz-pos;
                r=length(delta);
                wi=delta/r;
            }
            float cl=outdoors?1.:dot(fill?fillN:ln,-wi);
            f=evaluate(s,wo,wi,pdf,glossyTerm);
            if(cl<=0. || pdf<=0. || r<=4.*EPS)continue;
            float relative=fill?1.-keyChance:keyChance*(lamp.rate>0.?
                sheetScale(lamp,s,axisU,axisV,wi,cl,area,pdf):densityScale(panel,xy));
            float p=outdoors?samples/SUN_OMEGA:r*r/((fill?fillArea:area)*cl)*relative*samples;
            if(!occluded(pos,wi,r,h)){
                // Front-side emitter directions have dot(ln,wi)<0.
                // The return proposal is restricted to the other hemisphere.
                pdf=scatterDensity(s,wi,pdf,scatterRate);
                pdf=inPool?waterPdf(bentSun,wi,(1.-g.rate)*pdf,openings.rate):
                           windowDensity(pos,ng,openings,wi,(1.-g.rate)*pdf);
                vec3 source=outdoors?solarRadiance(pos):(fill?frame.fillEmission.xyz:frame.emission.xyz);
                vec3 direct=weight*f*source*((last?1.:mis(p,pdf))/p);
                if(hasGlass && nesting>0)direct*=exp(-loadVertex(media[nesting-1]).tint.xyz*r);
                L+=direct;
                vec3 coating=level==0?glossyTerm/max(f,vec3(1.e-18)):share;
                highlight.rgb+=direct*coating;
                // The direct guide has the chromaticity of the key.
                // Keep the broad fill as RGB in the diffuse residual.
                if(dualLights && level==0u && !fill)visible+=luma(direct*(1.-coating));
            }
        }
        // The diffuse part of a single-segment connection to the source
        // has a known chromaticity. Preserve its scalar power separately
        // from indirect light. The matching BSDF hit is added above.
        if(!dualLights && level==0)visible=luma(max(L-highlight.rgb,vec3(0.)));
        // Preserve the sun's own chromaticity in the direct guide.
        if(frame.climate.y>0.)connectFire(pos,h,s,wo,weight,share,level==0u,L,highlight.rgb);
        if(last)break;
        vec2 u=random2();
        if(liveCamera && level==0)u=stratified(branch,branches,0x1e35a7bdu);
        float event=rand();
        if(level==0 && branches>1u) {
            if(branch==0u)branchOffset=event;
            event=fract(branchOffset+float(branch)/float(branches));
        }
        if(event<openings.rate) {
            wi=inPool?waterProposal(bentSun,u):windowDirection(pos,ng,openings,u,event/openings.rate);
        } else {
            event=(event-openings.rate)/(1.-openings.rate);
            if(event<g.rate)wi=returnDirection(g,ln,axisU,axisV,u);
            else {
                event=(event-g.rate)/(1.-g.rate);
                mat3 frameN=basis(event<scatterRate?m:((s.groove || s.sloped)?ng:n));
                if(event<scatterRate){
                    if(s.sloped && dot(m,wo)<=0.)break;
                    wi=reflect(d,frameN*visibleNormal(transpose(frameN)*wo,s.alpha,u));
                    // A VNDF can reflect below its own hemisphere. This is a null
                    // event, even if diffuse transmission could reach the direction.
                    if(dot(m,wi)<=0. || (s.sloped && dot(ng,wi)<=0.))break;
                }else{
                    float z=sqrt(1.-u.x);
                    if(event<scatterRate+(1.-scatterRate)*s.transmit)z=-z;
                    wi=frameN*vec3(sqrt(u.x)*cos(2.*PI*u.y),sqrt(u.x)*sin(2.*PI*u.y),z);
                }
            }
        }
        f=evaluate(s,wo,wi,pdf,glossyTerm);
        if(pdf<=0.)break;
        if(level==0)share=glossyTerm/max(f,vec3(1.e-18));
        float sheetWeight=1.;
        if(!outdoors && lamp.rate>0. && dot(wi,ln)<-1.e-7)
            sheetWeight=max(1.e-20,sheetScale(lamp,s,axisU,axisV,wi,-dot(wi,ln),area,pdf));
        pdf=scatterDensity(s,wi,pdf,scatterRate);
        if(g.rate>0.)pdf=mix(pdf,returnDensity(g,ln,axisU,axisV,wi),g.rate);
        pdf=inPool?waterPdf(bentSun,wi,pdf,openings.rate):windowDensity(pos,ng,openings,wi,pdf);
        weight*=f/pdf;
        if(level>=3){
            float survival=clamp(etaCompensation*max(weight.r,max(weight.g,weight.b)),.05,.95);
            if(rand()>=survival)break;
            weight/=survival;
        }
        previous=pdf/samples/sheetWeight;
        previousKeyChance=keyChance;
        previousFill=pdf/samples;
        if(!outdoors && panel.mixIn>0. && dot(wi,ln)<0.){
            vec3 origin=pos-frame.lightCenter.xyz;
            vec2 xy=lightAxes(origin-wi*(dot(origin,ln)/dot(wi,ln)));
            previous/=densityScale(panel,xy);
        }
        o=pos+ng*(dot(wi,ng)<0.?-EPS:EPS);
        d=wi;
    }
    return !liveCamera && firstRange>18.?airlight(L,directionAtEye,firstRange):L;
}
