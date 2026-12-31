shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
uniform sampler2D patina : filter_linear_mipmap, repeat_enable;
void fragment() {
    float dust = texture(patina,UV*vec2(1.2,0.5)).r;
    float streak = texture(patina,UV*vec2(3.4,0.22)).g;
    float glint = pow(1.0-clamp(abs(dot(VIEW,NORMAL)),0.,1.),3.);
    vec3 haze = vec3(.65,.70,.69);
    ALBEDO = OUTPUT_IS_SRGB ? haze : pow(haze,vec3(2.2));
    ALPHA = clamp(.12 + glint*.65 + (.68-dust)*.9 + (.68-streak)*.37,.015,.82);
}
