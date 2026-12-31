shader_type spatial;
render_mode unshaded,cull_disabled;

// Opaque etched glass. Read only the milky surface; no screen copy or hidden room.
uniform sampler2D patina : filter_linear_mipmap, repeat_enable;
varying vec3 pos;
void vertex() {
    pos=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
void fragment() {
    float grain=texture(patina,UV*vec2(1.6,2.1)).g;
    float streaks=texture(patina,UV*vec2(4.35,.74)).r;
    float edge= min(min(abs(pos.x-2.34),1.32-abs(pos.x-2.34)), min(pos.y,2.32-pos.y));
    float light=smoothstep(.04,1.90,pos.y);
    vec3 frost=mix(vec3(.525,.55,.52),vec3(.93,.94,.905),light);
    if(CAMERA_POSITION_WORLD.z<-.08) {
        frost=mix(vec3(.248,.285,.26),vec3(.54,.52,.433),light);
    }
    float scatter=(grain-.72)*.235+(streaks-.72)*.12;
    frost+=vec3(scatter);
    frost*=.77+.23*smoothstep(.025,.215+scatter,edge);
    ALBEDO=OUTPUT_IS_SRGB ? frost : pow(frost,vec3(2.2));
}
