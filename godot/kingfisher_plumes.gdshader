shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;

// One opaque batch of carved enamel. UV.x carries the translucency of the glass.
// Only the decorative tips beyond the tail fan have any motion.
varying vec3 local;
void vertex() {
	local = VERTEX;
	float tip = 1.0 - smoothstep(-.045, .135, local.y);
	VERTEX.z += tip * (.0035*sin(TIME*2.3 + abs(local.x)*29.0) + .002*sin(TIME*3.7));
}
void fragment() {
	vec3 dye = COLOR.rgb;
	float glass = UV.x;
	float glint = pow(max(0.0,cos(local.y*10. + abs(local.x)*7. + local.z*8. - TIME*1.6)),14.);
	float fresnel = 1.0-max(0.,dot(NORMAL,VIEW));
	float barb = sin((local.y+local.z*.6+abs(local.x)*.5)*455. + UV.y*9.);
	dye*=.92+.17*UV.y+.075*barb;
	dye=mix(dye,vec3(.96,.62,.17),smoothstep(.89,.995,UV.y)*.87);
	ALBEDO = dye;
	METALLIC = mix(.53,.17,glass);
	ROUGHNESS = .34+.035*barb-.10*glass;
	EMISSION = dye*(.17+glass*(.29+glint*.76)+fresnel*.14);
}
