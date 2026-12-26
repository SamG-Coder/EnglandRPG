vec3 diagnostic(ivec2 p,ivec2 size,uint mode,vec3 weights) {
    if(mode>=3u && mode<=5u)return vec3(weights[mode-3u]);
    vec2 pixel=(vec2(p)+.5)*vec2(frame.film.xy)/vec2(size)-frame.jitter.xy;
    ivec2 at=clamp(ivec2(floor(pixel+.5)),ivec2(0),ivec2(frame.film.xy)-1);
    uint record=layerHits[indexOf(uvec2(at))];
    // How far the first surface is: black at a quarter of a metre, and every
    // doubling as much lighter as the last, up to four kilometres. The sky is white.
    if(mode==6u) {
        if(hitInfo[indexOf(uvec2(at))].z==0u)return vec3(1.);
        return vec3(clamp((log2(max(guide[indexOf(uvec2(at))].w,.25))+2.)/14.,0.,.98));
    }
    if(mode==2u) {
        uint paths=record>>29u;
        if(paths==0u)return vec3(.07);
        if(paths==1u)return vec3(.17,.46,.78);
        if(paths==2u)return vec3(.2,.82,.61);
        return vec3(1.,.57,.15);
    }
    const vec3 palette[23]=vec3[23](
        vec3(.52,.54,.57),vec3(.43,.77,1.),vec3(.64,.38,.23),vec3(.59,.8,.22),
        vec3(.08,.50,.37),vec3(.78,.47,.18),vec3(.99,.8,.28),vec3(.97,.89,.72),
        vec3(.51,.46,.67),vec3(.38,.58,.76),vec3(.78,.32,.52),vec3(.85,.31,.19),
        vec3(.11,.84,.92),vec3(1.),vec3(1.,.13,.53),vec3(.5,.23,1.),
        vec3(1.,.64,.54),vec3(.37,.235,.18),vec3(.14,.97,.61),
        vec3(.98,.81,.60),vec3(.53,.19,.43),vec3(.68,.34,.09),vec3(.74,.05,.09));
    return mix(palette[dominantLayer(record)],palette[EARTH_LAYER],bedFraction(record));
}
