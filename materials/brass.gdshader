shader_type spatial;
render_mode unshaded, cull_back;

// The door hardware is one-sided, closed geometry. Use the hall light and
// a diffuse reflected ceiling to pick out the edges of the worn brass.
uniform sampler2D patina : filter_linear_mipmap, repeat_enable;
varying vec3 pos;
void vertex() {
    pos = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
}
void fragment() {
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
    vec3 ray = mat3(INV_VIEW_MATRIX) * reflect(-VIEW, NORMAL);
    vec3 to_lamp = normalize(vec3(3.91,2.39,6.25) - pos);
    float ceiling = smoothstep(.12, .95, ray.y);
    float spot = pow(max(0., dot(ray, to_lamp)), 28.);
    float rim = pow(1. - clamp(dot(VIEW, NORMAL), 0., 1.), 3.);
    vec2 uv = vec2(pos.x + .37*pos.z, pos.y + .71*pos.z);
    float wear = texture(patina, uv * 2.3).g;
    vec3 lit = COLOR.rgb * 1.75 * (.74 + .48*wear);
    lit += vec3(1., .80, .54) * (ceiling*.26 + spot*.58 + rim*.23) * (.3 + wear) * COLOR.a * 1.75;
    ALBEDO = OUTPUT_IS_SRGB ? lit : pow(lit, vec3(2.2));
}
