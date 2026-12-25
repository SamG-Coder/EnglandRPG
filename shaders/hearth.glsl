#include "fire_grid.glsl"
#include "fire_reach.glsl"
#include "torch.glsl"

// How a horn shines by its candle, most beside the flame, and soot darkens it
// below the cap. up is the height over the grip.
vec3 hornShine(float up,float turn,float clock) {
    float near=(up+.222)/.055;
    float grain=1.+.10*sin(23.*turn+2.*sin(31.*up))+.07*sin(61.*turn+40.*up);
    float flicker=1.+.05*sin(7.3*clock)+.04*sin(11.9*clock+1.);
    return vec3(1.,.40,.060)*(.0062*(.45+.95*exp(-near*near))*grain*flicker*
                              (1.-.65*smoothstep(-.175,-.135,up)));
}
// What is lit in a town after dark. The far wall of a room shines by a fire or
// a rushlight from dusk until they go to bed, each house at its own hour, and
// in some of them again before dawn. A lantern outside hangs all night.
vec3 lamplight(vec3 pos,uint kind,uint object) {
    // The open front of a shop lets in less light than the eye makes of it, for
    // the picture stays set for the street. What hangs unseen over the opening
    // shines like a part of the sky, with its weather and its hour. C
    if(kind==6u) {
        vec3 sky=vec3(0.);
        for(int i=0;i<3;i++)sky+=daylight(vec3(.6*cos(2.1*float(i)),.6*sin(2.1*float(i)),.8));
        // walls and street take the blue out of it before it is in there
        return dot(sky,vec3(.2126,.7152,.0722))/3.*vec3(1.05,.99,.90)*1.4;
    }
    if(!byHour())return vec3(0.);
    vec3 at=objects[object].current[3].xyz;
    mat3 turn=mat3(objects[object].current);
    vec3 p=transpose(turn)*(pos-at)/length(turn[0]);
    float t=frame.weather.x,high=frame.sunSky.z;
    // Its own numbers. What is copied has a scale, and p is in metres.
    vec3 own=fract(sin(vec3(dot(at.xy,vec2(12.9898,78.233)),dot(at.yx,vec2(39.346,11.135)),
                            dot(at.xy,vec2(73.156,52.235))))*43758.5453);
    if(kind==5u)return hornShine(p.z,atan(p.y,p.x),t+9.*own.x)*frame.town.y*(1.-smoothstep(-.09,-.04,high));
    bool morning=frame.sunSky.x>0.;
    if(own.z>.5)return vec3(0.);
    float bed=-.13-.42*own.x;
    float on=morning?step(.62,own.y)*smoothstep(-.23,-.20,high)*(1.-smoothstep(-.02,.02,high)):
                     smoothstep(bed-.004,bed,high)*(1.-smoothstep(-.03,.02,high));
    // The light stands low and to one side of the wall.
    vec2 off=(p.xz-vec2(1.6*own.y-.8,-.5))/1.15;
    float flicker=1.+.09*sin(5.1*t+40.*own.x)+.06*sin(8.7*t+70.*own.y)+.04*sin(13.3*t);
    return vec3(1.,.40,.060)*(.00035*frame.town.y*on*flicker*(.45+.9*own.y)/(1.+dot(off,off)));
}
// Incandescence belongs to physical chips and torn edges of the billets.
// A skin of dark ash survives on cooler parts of their surfaces. object is
// the one that is looked at, or below zero where a path met it by chance.
vec3 emberHeat(vec3 pos,uint kind,int object) {
    if(kind==0u)return vec3(0.);
    if(kind==3u) {
        // Iron from the fire, hot round one place. Chance hits on something
        // so small would only leave specks. Scale on it is a little cooler.
        if(object<0 || uint(object)+1u!=frame.carried.w)return vec3(0.);
        vec3 f=(transpose(mat3(objects[object].current))*(pos-objects[object].current[3].xyz))*vec3(290.,270.,190.);
        float scale=.5+.3*sin(f.x+1.7*f.z+1.9*sin(.61*f.y))+.2*sin(2.3*f.y-1.3*f.z+sin(1.7*f.x));
        float cool=max(0.,distance(pos,frame.iron.xyz)-.060)/.085;
        return incandescent((293.+(frame.iron.w-293.)*exp(-cool*cool))*(1.-.055*smoothstep(.35,.85,scale)));
    }
    for(int i=0;i<int(frame.climate.y);i++) {
        vec3 p=pos-frame.fires[i].xyz;
        if(dot(p,p)>.32*.32)continue;
        float t=frame.weather.x;
        if(uint(i)>=frame.carried.x) {
            // Only the crown of a torch glows, and its pattern goes with it. It
            // is so small that chance hits would only leave specks.
            if(object<0)continue;
            uint k=uint(i)-frame.carried.x;
            if(isLantern(k)) {
                // The horn itself shines, most beside the candle, and soot
                // darkens it below the cap.
                vec3 h=transpose(mat3(objects[object].current))*(pos-objects[object].current[3].xyz);
                return hornShine(h.x,atan(h.y,h.z),frame.torches[k].size.w)*frame.fires[i].w;
            }
            float bed=coalBed(k);
            if(bed>0.) {
                // The coals of a forge are hottest in the middle, where the
                // air comes up, and between the lumps. Ash lies on their tops.
                vec3 q=p-frame.torches[k].line[0].xyz,f=q*vec3(131.,143.,157.);
                float out2=dot(q.xy,q.xy)/(bed*bed);
                if(out2>1.6)continue;
                float crust=.5+.22*sin(1.3*f.x+f.y+.7*sin(.43*f.y))+.16*sin(f.z+1.7*f.y)+.12*sin(2.9*f.x+f.z-f.y);
                float air=.5+.3*sin(3.1*t+.31*f.x-.27*f.y)+.2*sin(7.3*t+.53*f.y+.2*f.z);
                float cool=.045+.085*out2+.105*smoothstep(.15,.95,crust)+.05*smoothstep(-.004,.022,q.z)-.030*air;
                return incandescent(frame.torches[k].was[6].w*(1.-cool));
            }
            float glow=frame.torches[k].was[1].w,far=distance(p,frame.torches[k].line[0].xyz);
            float near=1.-smoothstep(.035,.075,far);
            if(near<=0. || glow<=0.)continue;
            p=transpose(mat3(objects[object].current))*(pos-objects[object].current[3].xyz);
            vec3 f=p*vec3(171.,183.,205.);
            float crust=.5*sin(1.3*f.x+f.y)+.3*sin(f.z+1.7*f.y)+.3*sin(2.9*f.x+f.z-f.y);
            float heat=smoothstep(-.2,1.1,crust+.35*sin(2.6*t+.4*f.x-.3*f.z))*near*glow;
            // Without a flame round it, it soon is far less hot.
            float flux=mix(.03,2.6,frame.torches[k].was[2].w)*heat*heat*glow;
            return vec3(1.,.02+.07*heat,.002*heat)*flux;
        }
        vec3 f=p*vec3(83.,91.,128.);
        float crust=.43*sin(1.72*f.x+f.y)+.29*sin(f.z+1.98*f.y)+.24*sin(3.7*f.x+f.z-f.y)
                    +.21*cos(6.17*f.y+3.57*f.z+f.x);
        float light=.57+.25*sin(2.18*t+.83*f.x-.61*f.y)+.18*cos(3.72*t+.43*f.z+.42*f.y);
        float heat=smoothstep(-.38,.88,crust+.55*light);
        float pulse=(.54+light*.46)*frame.fires[i].w;
        float flux=kind==1u?.06+.81*heat*heat:.62+1.98*heat;
        return vec3(1.,.011+.038*heat+.019*float(kind==2u),.0016*heat)*flux*pulse;
    }
    return vec3(0.);
}

// Fine eddies travel with the plume. Three successive shears rotate
// small details across the lattice without changing volume. Use the
// exact inverse on the sampled lights, so the PDF needs no correction.
float sweepX(float y,float z,float t) {
    return .0041*sin(94.*y+57.*z-31.*t+.81*sin(68.*z-32.*t))
          +.0018*cos(187.*y-107.*z+67.*t);
}
float sweepY(float z,float x,float t) {
    return .0043*cos(86.*x-52.*z+27.*t+.93*cos(69.*z-34.*t))
          +.002*sin(170.*x+104.*z-64.*t);
}
float sweepZ(float x,float y,float t) {
    return .0042*cos(93.*x+41.*y+7.*t)*sin(86.*y-54.*x-9.*t);
}
vec3 fuelCoordinates(vec3 p,float t) {
    p.x+=sweepX(p.y,p.z,t);
    p.y+=sweepY(p.z,p.x,t);
    p.z+=sweepZ(p.x,p.y,t);
    return p;
}
vec3 gasPosition(vec3 p,float t) {
    p.z-=sweepZ(p.x,p.y,t);
    p.y-=sweepY(p.z,p.x,t);
    p.x-=sweepX(p.y,p.z,t);
    return p;
}

vec4 gasAt(uint base,uvec3 p) {
    return hotGas(furnace[base+voxelID(p)].xy);
}
vec4 fireSlice(uint base,uvec3 c,vec2 f) {
    return mix(mix(gasAt(base,c),gasAt(base,c+uvec3(1,0,0)),f.x),
               mix(gasAt(base,c+uvec3(0,1,0)),gasAt(base,c+uvec3(1,1,0)),f.x),f.y);
}
vec4 flameDensity(uint base,vec3 p) {
    vec3 q=clamp((p-FIRE_MIN)/FIRE_DX-.5,vec3(0.),vec3(62.9999,62.9999,126.9999));
    uvec3 c=uvec3(q);
    vec3 f=fract(q);
    return mix(fireSlice(base,c,f.xy),fireSlice(base,c+uvec3(0,0,1),f.xy),f.z);
}

// What the last look saw of a flame that is carried: its light, the same
// times its distance, and which one it was.
vec2 moving=vec2(0.);
int movingFire=-1;

// Integrate only the part of the volume in front of the first surface.
// Return emitted radiance and the remaining fraction of the background.
vec4 fireSight(vec3 o,vec3 d,float extent) {
    vec4 result=vec4(0.,0.,0.,1.);
    vec3 inv=1./mix(d,vec3(1.e-12),lessThan(abs(d),vec3(1.e-12)));
    for(int i=0;i<int(frame.climate.y);i++) {
        vec4 fire=frame.fires[i];
        bool moves=uint(i)>=frame.carried.x;
        uint k=uint(i)-frame.carried.x;
        // A torch still smokes when it has gone out. Of a lantern only the
        // horn is seen.
        if(moves?isLantern(k) || max(fire.w,frame.torches[k].was[0].w)<=0.:fire.w<=0.)continue;
        vec3 rel=o-fire.xyz,way=d,over=inv;
        float t=frame.weather.x+fire.y,stride=.0037;
        vec3 smoke=vec3(.061,.051,.043);
        if(moves) {
            rel=intoBox(k,rel);
            way=intoBox(k,d);
            over=1./mix(way,vec3(1.e-12),lessThan(abs(way),vec3(1.e-12)));
            t=frame.torches[k].size.w;
            stride=coalBed(k)>0.?.0037:.0026;
            // Soot is black. What rises from hot cloth without a flame is
            // white. In a house little light falls on either.
            smoke=mix(vec3(.24,.235,.23),smoke,min(1.,4.*frame.torches[k].was[2].w))*
                  frame.torches[k].was[4].w;
        }
        vec3 a=(FIRE_MIN-.008-rel)*over,b=(FIRE_MAX+.008-rel)*over;
        vec3 low=min(a,b),high=max(a,b);
        float lo=max(0.,max(low.x,max(low.y,low.z)));
        float hi=min(extent,min(high.x,min(high.y,high.z)));
        if(lo>=hi)continue;
        int steps=int(ceil((hi-lo)/stride));
        float ds=(hi-lo)/float(steps);
        uint base=uint(i)*FIRE_WORDS;
        vec3 first=rel+(lo+.5*ds)*way;
        for(int j=0;j<steps;j++) {
            vec3 p=fuelCoordinates(first+(ds*float(j))*way,t);
            vec4 field=flameDensity(base,p);
            float optical=field.a*ds;
            float trans=exp(-optical);
            result.rgb+=result.a*((1.-.5*optical)*ds*field.rgb*fire.w+
                                    (1.-trans)*smoke*frame.daylight.w);
            result.a*=trans;
            if(moves) {
                float seen=result.a*ds*field.r*fire.w;
                moving+=vec2(seen,seen*(lo+ds*(float(j)+.5)));
                movingFire=i;
            }
        }
    }
    return result;
}

#ifdef FIRE_CONNECTION
void connectFire(vec3 p,Hit source,Surface s,vec3 wo,vec3 weight,vec3 share,
                 bool primaryHit,inout vec3 sum,inout vec3 highlights) {
    int count=int(frame.climate.y),next=0;
    for(;;) {
        vec4 fire;
        vec3 center;
        float chance;
        // Distant openings have a small solid angle. Thin the attempts
        // with roulette, retaining the reciprocal sampling probability.
        // Most points draw few fires, each a different one. Go on to the
        // next drawn fire at once, so neighbours trace their rays together.
        bool drawn=false;
        while(next<count && !drawn) {
            fire=frame.fires[next];
            center=fire.xyz-p;
            bool faint=uint(next)>=frame.carried.x && isLantern(uint(next)-frame.carried.x);
            chance=min(1.,(faint?6.:34.)/max(.001,dot(center,center)));
            drawn=fire.w>0. && rand()<chance;
            next++;
        }
        if(!drawn)return;
        float ticket=rand()*float(FIRE_N);
        uint pick=uint(ticket);
        uvec4 proposal=furnace[uint(next-1)*FIRE_WORDS+FIRE_TABLE+pick];
        vec3 intensity=uintBitsToFloat(proposal.yzw)*fire.w;
        if(intensity.r<=0.)continue;
        uint carried=uint(next-1)-frame.carried.x;
        bool moves=uint(next-1)>=frame.carried.x;
        // Each voxel's hat function is a product of three tent densities,
        // matching trilinear interpolation in the camera integral.
        vec3 jitter=vec3(random2(),rand());
        jitter+=vec3(random2(),rand())-1.;
        vec3 cell=vec3(voxelXYZ(proposal.x))+.5+jitter;
        float t=moves?frame.torches[carried].size.w:frame.weather.x+fire.y;
        vec3 gas=gasPosition(FIRE_MIN+cell*FIRE_DX,t);
        if(moves) {
            gas=fromBox(carried,gas);
            intensity*=boxVolume(carried);
        }
        vec3 toLight=center+gas;
        float d2=dot(toLight,toLight);
        if(d2<16.*EPS*EPS)continue;
        float r=sqrt(d2);
        vec3 wi=toLight/r;
        // Walls hide a hearth from most of the village, and a look at how
        // far its light gets this way saves the ray. The table might have
        // missed a crack. So a few go out all the same and count for all.
        if(!moves && r>fireReach(uint(next-1),-wi)+.5) {
            if(fract(ticket)>=1./64.)continue;
            chance/=64.;
        }
        float pdf;
        vec3 spec;
        vec3 f=isFibre(s)?fibreResponse(s,wo,wi,true,pdf,spec):evaluate(s,wo,wi,pdf,spec);
        float skip=fibreSkip(s,wi);
        if(pdf<=0. || occluded(p+wi*skip,wi,r-skip,source))continue;
        // Few paths meet what stands right beside a torch, and each of them
        // would leave a speck. The light it passes on counts for less there.
        if(moves && !primaryHit)d2=max(d2,.16);
        vec3 e=weight*intensity/(chance*d2);
        sum+=e*f;
        highlights+=primaryHit?e*spec:share*e*f;
    }
}
#endif
