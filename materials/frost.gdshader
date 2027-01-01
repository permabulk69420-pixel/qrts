shader_type spatial;
render_mode unshaded, cull_disabled;

// No alpha or background sampling. Edge distances are measured in metres.
uniform sampler2D patina : filter_linear_mipmap, repeat_enable;
varying vec3 pos;
void vertex() {
    pos = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
}
void fragment() {
    bool east = pos.x > 8.;
    vec2 pane = east ? vec2(abs(pos.z - 2.05), pos.y - .835) : vec2(abs(pos.x - 2.34), pos.y);
    vec2 extent = east ? vec2(1.16, 1.425) : vec2(1.32, 2.32);
    float edge = min(min(pane.x, extent.x - pane.x), min(pane.y, extent.y - pane.y));
    float light = smoothstep(.04, extent.y * .82, pane.y);
    float grain = texture(patina, UV * vec2(1.6, 2.1)).g;
    float streaks = texture(patina, UV * vec2(4.35, .74)).r;
    float scatter = (grain - .72) * .235 + (streaks - .72) * .12;
    vec3 frost = mix(vec3(.525, .55, .52), vec3(.93, .94, .905), light);
    if (east) {
        frost *= vec3(.94, .971, .982);
    } else if (CAMERA_POSITION_WORLD.z < -.08) {
        frost = mix(vec3(.248, .285, .26), vec3(.54, .52, .433), light);
    }
    frost += vec3(scatter);
    frost *= .77 + .23 * smoothstep(.025, max(.05, .215 + scatter), edge);
    ALBEDO = OUTPUT_IS_SRGB ? frost : pow(frost, vec3(2.2));
}
