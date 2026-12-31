shader_type spatial;
render_mode unshaded;
void fragment(){
    ALBEDO = OUTPUT_IS_SRGB ? COLOR.rgb : pow(COLOR.rgb,vec3(2.2));
}
