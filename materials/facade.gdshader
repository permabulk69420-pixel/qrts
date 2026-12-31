shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D weather : filter_linear_mipmap, repeat_enable;
void fragment() {
    vec3 noise = texture(weather,UV*.21).rgb;
    float d = length(VERTEX);
    float fog = smoothstep(2.,41.,d)*.52;
    vec3 color=mix(COLOR.rgb*(noise*.73+.59),vec3(.78,.81,.82),fog);
    ALBEDO = OUTPUT_IS_SRGB ? color : pow(color,vec3(2.2));
}
