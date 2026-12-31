shader_type spatial;
render_mode unshaded, cull_disabled;

uniform sampler2D finish : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float gain = 1.42;
uniform float shine = .04;
uniform float gloss = 16.;
uniform bool crt = false;
uniform bool emissive = false;

varying vec3 world_pos;
void vertex(){
    world_pos=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}

void fragment(){
    vec3 tex=texture(finish,UV).rgb;
    vec3 color=COLOR.rgb*1.75;
    vec3 p=world_pos;
    vec3 n=mat3(INV_VIEW_MATRIX)*NORMAL;
    vec3 bounce=mat3(INV_VIEW_MATRIX)*reflect(-VIEW,NORMAL);
    vec3 light=p.x<4.74 ? vec3(2.34,1.6,0.0) : vec3(8.20,1.56,2.05);
    if(p.z>4.24) light=vec3(p.x>4.74 ? 6.47 : 1.53,2.39,5.76);
    float rim=pow(1.0-clamp(abs(dot(VIEW,NORMAL)),0.,1.),3.);
    float spec=pow(clamp(dot(bounce,normalize(light-p)),0.,1.),gloss);
    vec3 radiance=color*tex*gain;
    radiance+=shine*(spec+rim*.38+.14*max(0.,bounce.y))*COLOR.a*1.75;
    if(crt){
        radiance+=vec3(.09,.105,.10)*smoothstep(.05,.39,bounce.y);
        radiance*=.98+.02*sin(UV.y*990.);
    }
    if(emissive) radiance=color*(.9+.12*abs(n.y));
    vec3 excess=max(vec3(.0),radiance-.78);
    radiance=min(vec3(.78),radiance)+excess/(1.+excess*3.8);
    ALBEDO=OUTPUT_IS_SRGB ? radiance : pow(radiance,vec3(2.2));
}
