"""WGSL source kept importable so the Windows bundle includes it without data paths."""
SHADER = """
struct Settings {
    color: vec4f,    // palette, grade, contrast, saturation
    light: vec4f,    // gain, bloom, glow, shadow lift
    detail: vec4f,   // sharpness, fog, grain, vignette
    style: vec4f,    // look, mix, frame, reserved
}
@group(0) @binding(0) var video: texture_2d<f32>;
@group(0) @binding(1) var output_frame: texture_storage_2d<rgba8unorm, write>;
@group(0) @binding(2) var<uniform> u: Settings;

fn sample_at(p: vec2i) -> vec3f {
    let hi = vec2i(textureDimensions(video)) - vec2i(1);
    return textureLoad(video, clamp(p, vec2i(0), hi), 0).rgb;
}
fn cross_mean(p: vec2i, r: i32) -> vec3f {
    let x = vec2i(r, 0);
    let y = vec2i(0, r);
    return (sample_at(p-x) + sample_at(p+x) + sample_at(p-y) + sample_at(p+y)) * .25;
}
fn luma(c: vec3f) -> f32 {
    return dot(c, vec3f(.299, .587, .114));
}
fn film(c: vec3f, p: vec2i, uv: vec2f, edge: vec3f, halo: vec3f) -> vec3f {
    let y = saturate(luma(c));
    let low = 1. - y;
    let curve = smoothstep(vec3f(.015), vec3f(.99), c);
    switch i32(u.style.x) {
        case 1: { return c * vec3f(1.1,.97,.86) + vec3f(.075,.008,.065)*low; }
        case 2: { return c * vec3f(.78,1.,1.08) + vec3f(.01,.09,.15)*low; }
        case 3: { return curve + halo * vec3f(.55,.14,.58) + vec3f(.04,.01,.14)*low; }
        case 4: { return mix(c, curve, .35) * vec3f(.94,.96,.8) + vec3f(.08,.08,.13); }
        case 5: { return mix(vec3f(y), curve, .32) + .38*edge + vec3f(.0,.03,.07)*low; }
        case 6: { return vec3f(smoothstep(.08,.91,y)); }
        case 7: { return mix(vec3f(.02,.06,.24), vec3f(.8,1.,.98), y); }
        case 8: { return c + mix(vec3f(.14,-.025,.19), vec3f(.1,.03,-.14),y); }
        case 9: { return vec3f(.24,1.,.38)*sqrt(y) + .15*halo; }
        case 10: { return saturate(1.5-abs(4.*y-vec3f(3.,2.,1.))); }
        case 11: {
            let scan = .86 + .14*cos(3.14159*f32(p.y));
            let mask = select(vec3f(.86),vec3f(1.18),vec3i(p.x%3)==vec3i(0,1,2));
            return (c + .12*halo)*mask*scan;
        }
        case 12: { return floor(c*6.+.5)/6. * (1.-smoothstep(.025,.16,length(edge))); }
        case 13: { return floor(curve*4.+.5)/4.; }
        case 14: {
            let shift = vec2i(round((uv-.5)*9.));
            return c + vec3f(sample_at(p+shift).r-sample_at(p).r,0.,
                             sample_at(p-shift).b-sample_at(p).b);
        }
        case 15: { return mix(c,vec3f(.62,.88,1.),.27*low) + .16*curve; }
        case 16: { return mix(curve, vec3f(y*y), .45) + .15*c; }
        case 17: { return vec3f(1.14,.87,.55)*y + .12*c; }
        case 18: { return c + clamp(edge*1.15,vec3f(-.09),vec3f(.09)); }
        default: { return c; }
    }
}

@compute @workgroup_size(8, 8)
fn grade_frame(@builtin(global_invocation_id) id: vec3u) {
    let size = textureDimensions(video);
    if any(id.xy >= size) { return; }
    let p = vec2i(id.xy);
    let uv = (vec2f(p)+.5)/vec2f(size);
    let src = sample_at(p);
    let y = luma(src);
    let low = 1.-y;
    var c = src;
    switch i32(u.color.x) {
        case 1: { c += u.color.y*vec3f(low*.075+y*.045,0.,low*.035); }
        case 2: { c += u.color.y*vec3f(y*.06,0.,low*.045); }
        case 3: { c += u.color.y*vec3f(y*.05,0.,low*.07); }
        default: {}
    }
    c = (c-.5)*u.color.z+.5;
    c = mix(vec3f(luma(c)),c,u.color.w)*u.light.x;
    var edge = vec3f(0.);
    var halo = vec3f(0.);
    if u.detail.x > 0. || u.style.x > 0. {
        edge = src - cross_mean(p,1);
        c += edge * u.detail.x * .65;
    }
    if u.light.y + u.light.z > 0. || u.style.x == 3. || u.style.x == 9. || u.style.x == 11. {
        let blur = (cross_mean(p,2)+cross_mean(p,5))*.5;
        halo = blur * smoothstep(.43,.91,luma(blur));
        c += halo * (.32*u.light.y + .42*u.light.z);
    }
    c += vec3f(low*low*u.light.w*.30);
    c = mix(c,vec3f(.667),u.detail.y*mix(.02,.25,uv.y));
    if u.style.x > 0. && u.style.y > 0. {
        c = mix(c,film(saturate(c),p,uv,edge,halo),u.style.y);
    }
    if u.detail.z > 0. {
        let seed = dot(vec3f(vec2f(p),u.style.z),vec3f(12.9898,78.233,32.81));
        c += vec3f((fract(sin(seed)*43758.5453)-.5)*.12*u.detail.z);
    }
    let pos = uv*2.-1.;
    c *= max(.45,1.-u.detail.w*.48*dot(pos,pos));
    textureStore(output_frame,p,vec4f(saturate(c),1.));
}
"""
