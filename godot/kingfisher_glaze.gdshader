shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform sampler2D paint : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform int layer = 0;
varying vec3 local;

void vertex() {
	local = VERTEX;
}
float stripe(float x, float w) {
	return 1.-smoothstep(w,w+max(.00045,fwidth(x)),abs(x));
}
void fragment() {
	vec3 p=vec3(abs(local.x), local.yz);
	vec3 gold=vec3(1.,.50,.10);
	vec3 teal=vec3(.009,.46,.53);
	vec3 ink=vec3(.009,.036,.105);
	vec3 hue;
	float inlay;
	float shimmer=pow(max(0.,cos(p.x*12.+p.y*5.+p.z*9.-TIME*1.6)),10.);
	if (layer==0) {
		// Leave the original grain visible through the chestnut stain.
		vec3 grain = texture(paint,UV).rgb;
		float wave=sin(p.y*14.-.4);
		float line=p.z-.015-.018*wave;
		float frame=max(stripe(line,.0014),stripe(line-.057,.00135));
		float scale=length(vec2((fract(p.y*23.)-.5)*.72,(line-.005)*15.));
		float detail=stripe(scale-.42,.028)*smoothstep(.002,.016,line);
		float panel=smoothstep(.003,.005,line)*(1.-smoothstep(.052,.055,line));
		hue=vec3(.056,.013,.006)+grain*2.25;
		hue=mix(hue,mix(ink,teal,.28+detail*.55),panel*.91);
		inlay=max(frame,detail*.34*panel);
	} else {
		// Alternate sea glass and dark sapphire, with a flash of sunset at the tips.
		float tip=1.-smoothstep(.809,.928,p.y);
		if (layer==1) {
			tip=clamp(UV.x,0.,1.);
			vec3 pattern=texture(paint,UV).rgb;
			hue=mix(ink,teal,tip*.94)+pattern*.14;
			inlay=max(stripe(tip-.75,.013),stripe(tip-.79,.005));
			hue=mix(hue,vec3(.93,.20,.029),smoothstep(.78,.81,tip));
		} else {
			float edge=p.z>.092 ? .22 : .97;
			hue=mix(ink,vec3(.039,.53,.75),tip*edge);
			inlay=stripe(tip-.83,.018);
			hue=mix(hue,vec3(.63,.91,.91),smoothstep(.83,.9,tip)*edge);
		}
		hue+=vec3(.06,.28,.32)*shimmer;
	}
	hue=mix(hue,gold,inlay);
	ALBEDO=hue;
	ROUGHNESS=mix(.39,.23,inlay);
	METALLIC=.16+.45*inlay;
	EMISSION=hue*(.17+.26*inlay+shimmer*.088);
}
