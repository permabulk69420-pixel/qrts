shader_type spatial;
render_mode unshaded, cull_back;

// Light is stored as sqrt(irradiance)/2.4. Work in display space for the
// Compatibility renderer, with the same transfer when run under Vulkan.
uniform sampler2D albedo : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_roughness : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D light_atlas : filter_linear, repeat_disable;
uniform float sheen = 0.26;
uniform float bump = 0.55;
varying vec3 world_position;

void vertex() {
    world_position = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz;
}

void fragment() {
    vec3 tex = texture(albedo, UV).rgb;
    vec3 nr = texture(normal_roughness, UV).rgb;
    vec3 tint = COLOR.rgb;
    vec3 light = texture(light_atlas, UV2).rgb * 2.40;
    vec2 slope = (nr.xy * 2.0 - 1.0) * bump;
    vec3 n = normalize(NORMAL + TANGENT*slope.x + BINORMAL*slope.y);
    vec3 w_normal = mat3(INV_VIEW_MATRIX) * n;
    vec3 delta = mat3(INV_VIEW_MATRIX) * (n-NORMAL);
    vec3 p = world_position;
    vec3 incident = mix(vec3(2.34,1.6,0.0),vec3(8.20,1.56,2.05),step(4.73,p.x));
    if (p.z>4.24) {
        incident = vec3(p.x>4.74 ? 6.47 : 1.53, 2.39, 5.76);
    }
    // A broad analytic highlight replaces real-time reflected scene captures.
    vec3 to_source = incident - p;
    float relief = 1.0 + 0.61 * dot(delta,normalize(to_source));
    vec3 ray = mat3(INV_VIEW_MATRIX) * reflect(-VIEW,n);
    float r = clamp(nr.z,.2,1.0);
    float shine = pow(clamp(dot(ray,normalize(to_source)),0.0,1.0),mix(48.,7.,r));
    float grazing = pow(1.0-clamp(dot(n,VIEW),0.,1.),3.);
    vec3 lit = tex * tint * 1.424 * light * relief;
    lit += sheen * (shine + 0.20*grazing) * (1.0 - .74*r) * light;
    // Age where the finish meets the skirting and along the ceiling.
    float wall = 1.-abs(w_normal.y);
    lit *= 1.0 - wall*(.23*exp(-max(0.,p.y)*5.0)+.11*exp(-abs(2.58-p.y)*4.0));
    // Soft shoulder on highlights; preserve the cool colour of window spill.
    vec3 excess = max(lit - 0.76, vec3(0.0));
    lit = min(lit,vec3(.76)) + excess/(1.0+excess*4.1);
    ALBEDO = OUTPUT_IS_SRGB ? lit : pow(max(lit,vec3(0.0)),vec3(2.2));
}
