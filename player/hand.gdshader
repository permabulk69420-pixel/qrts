shader_type spatial;
render_mode unshaded, fog_disabled;
uniform sampler2D albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D normal : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D roughness : filter_linear_mipmap, repeat_disable;
varying vec3 pos;
void vertex() {
    pos = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
}
void fragment() {
    vec3 skin = texture(albedo, UV).rgb;
    float rough = texture(roughness, UV).r;
    vec2 xy = texture(normal, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * mat3(TANGENT, BINORMAL, NORMAL) *
        vec3(xy, sqrt(max(0., 1. - dot(xy, xy)))));
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    // Match the two windows and warm practicals without a dynamic light pass.
    vec3 lamp = pos.x < 4.74 ? vec3(.48, 1.19, .46) : vec3(5.21, 1.12, .43);
    vec3 window = pos.x < 4.74 ? vec3(2.34, 1.75, 0.) : vec3(8.2, 1.65, 2.05);
    if (pos.z > 4.24) {
        window = vec3(pos.x > 4.74 ? 6.47 : 1.53, 2.39, 5.76);
        lamp = window;
    }
    vec3 key = normalize(window - pos);
    vec3 fill = lamp - pos;
    bool outside = CAMERA_POSITION_WORLD.z < -.13;
    if (outside) key = normalize(vec3(.45, .76, -.8));
    float diffuse = max(0., dot(n, key) * .75 + .25);
    float spec = pow(max(0., dot(n, normalize(key + eye))), mix(52., 12., rough));
    vec3 lit = vec3(.44 + .09*n.y) + vec3(.46,.47,.45) * diffuse;
    lit += vec3(.54,.38,.22) * max(dot(n, normalize(fill)), 0.) / (1.+dot(fill,fill));
    if (outside) lit = vec3(.75 + .42 * diffuse);
    vec3 rgb = skin * lit + vec3(spec * (.11 - .07*rough));
    ALBEDO = OUTPUT_IS_SRGB ? rgb : pow(rgb,vec3(2.2));
}
